"""Opt-in Academy billing concurrency verification for an isolated academy6b* PostgreSQL database."""

from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime
from decimal import Decimal
from threading import Barrier
from uuid import uuid4

from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlmodel import Session, SQLModel, select

from app.core.config import get_settings
from app.models import UserAccount, BillingOrder, Cohort, ConsentArtifact, ConsentTemplateVersion, Enrollment, LegalConsent, MembershipPeriod, Payment, Product, Student
from app.models.enums import BillingCycle, ConsentArtifactSecurityStatus, ConsentDocumentType, ConsentStatus, ConsentTemplateStatus, PaymentSource, ProductType
from app.services.academy_billing import create_academy_order, settle_academy_order


def main() -> None:
    url = make_url(get_settings().DATABASE_URL)
    if url.get_backend_name() != "postgresql" or not (url.database or "").startswith("academy6b"):
        raise RuntimeError("Refusing verification: use an isolated PostgreSQL database named academy6b*.")
    engine = create_engine(url, pool_size=6, max_overflow=2, pool_pre_ping=True)
    with engine.connect() as connection:
        assert not compare_metadata(MigrationContext.configure(connection), SQLModel.metadata)
    with Session(engine) as session:
        admin = UserAccount(email=f"academy6b-{uuid4().hex}@example.invalid", hashed_password="x", full_name="Verifier")
        student = Student(full_name="Academy verifier", email=f"{uuid4().hex}@example.invalid", phone="1")
        product = Product(name="Academy", type=ProductType.ACADEMY, price=Decimal("50000"), billing_cycle=BillingCycle.ONE_TIME, duration_months=3)
        cohort = Cohort(name="Verifier", city="Ranchi", start_date=date(2026, 9, 1), end_date=date(2026, 12, 1))
        session.add_all([admin, student, product, cohort]); session.commit()
        enrollment = Enrollment(student_id=student.id, product_id=product.id, cohort_id=cohort.id, fee_amount=product.price)
        session.add(enrollment); session.commit()
        for kind in (ConsentDocumentType.ENROLLMENT_AGREEMENT, ConsentDocumentType.RISK_DISCLOSURE, ConsentDocumentType.PROGRAMME_POLICIES):
            template = ConsentTemplateVersion(document_type=kind, title=kind.value, version=uuid4().hex, status=ConsentTemplateStatus.PUBLISHED)
            session.add(template); session.commit()
            consent = LegalConsent(enrollment_id=enrollment.id, document_type=kind, template_version_id=template.id, status=ConsentStatus.VERIFIED)
            session.add(consent); session.flush()
            session.add(ConsentArtifact(consent_id=consent.id, storage_key=f"verifier/{consent.id}.pdf", original_name="synthetic.pdf", size_bytes=1, sha256="0" * 64, security_status=ConsentArtifactSecurityStatus.CLEAN, security_checked_at=datetime(2026, 9, 1))); session.commit()
        enrollment_id, admin_id = enrollment.id, admin.id

    gate = Barrier(2)
    def create_once(_index):
        with Session(engine) as session:
            gate.wait(); order = create_academy_order(session, enrollment_id, admin_id); session.commit(); return order.id
    with ThreadPoolExecutor(max_workers=2) as pool:
        order_ids = list(pool.map(create_once, range(2)))
    assert len(set(order_ids)) == 1

    with Session(engine) as session:
        order = session.get(BillingOrder, order_ids[0])
        payment = Payment(enrollment_id=enrollment_id, billing_order_id=order.id, amount=order.amount, currency=order.currency, source=PaymentSource.MANUAL, gateway_ref="PG-UTR")
        session.add(payment); session.commit(); payment_id = payment.id
    gate = Barrier(2)
    def settle_once(_index):
        with Session(engine) as session:
            gate.wait(); result = settle_academy_order(session, order_ids[0], session.get(Payment, payment_id), duplicate_ok=True); session.commit(); return result[2]
    with ThreadPoolExecutor(max_workers=2) as pool:
        duplicates = list(pool.map(settle_once, range(2)))
    assert sorted(duplicates) == [False, True]
    with Session(engine) as session:
        assert len(list(session.exec(select(BillingOrder).where(BillingOrder.enrollment_id == enrollment_id)))) == 1
        assert len(list(session.exec(select(Payment).where(Payment.enrollment_id == enrollment_id)))) == 1
        assert len(list(session.exec(select(MembershipPeriod)))) == 0
    engine.dispose()
    print("PostgreSQL Academy 6B verified: schema drift, concurrent order creation and settlement, one payment/order, and no Lab period.")


if __name__ == "__main__":
    main()
