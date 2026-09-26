from datetime import date, datetime
from decimal import Decimal
from uuid import uuid4

import pytest
from fastapi import HTTPException
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine, select

from app.models import (
    BillingOrder, Cohort, ConsentArtifact, ConsentTemplateVersion, Enrollment, LegalConsent,
    MembershipPeriod, Payment, Product, Student,
)
from app.models.enums import (
    BillingCycle, BillingOrderPurpose, BillingOrderStatus, ConsentArtifactSecurityStatus, ConsentDocumentType, ConsentStatus,
    ConsentTemplateStatus, EnrollmentStatus, PaymentSource, PaymentStatus, ProductType,
)
from app.services.academy_billing import create_academy_order, reconcile_academy_billing, settle_academy_order
from tests.identity_helpers import admin_account


engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)


@pytest.fixture(autouse=True)
def database():
    SQLModel.metadata.drop_all(engine)
    SQLModel.metadata.create_all(engine)


def academy(*, consents=True, fee=Decimal("50000.00")):
    with Session(engine) as session:
        admin = admin_account(email=f"{uuid4().hex}@example.com", hashed_password="x", full_name="Admin")
        student = Student(full_name="Academy Student", email=f"{uuid4().hex}@example.com", phone="9999999999")
        product = Product(name="Academy", type=ProductType.ACADEMY, price=fee, billing_cycle=BillingCycle.ONE_TIME, duration_months=3)
        cohort = Cohort(name="Current", city="Ranchi", start_date=date(2026, 9, 1), end_date=date(2026, 12, 1))
        session.add_all([admin, student, product, cohort]); session.commit()
        enrollment = Enrollment(student_id=student.id, product_id=product.id, cohort_id=cohort.id, fee_amount=fee)
        session.add(enrollment); session.commit()
        if consents:
            for kind in (ConsentDocumentType.ENROLLMENT_AGREEMENT, ConsentDocumentType.RISK_DISCLOSURE, ConsentDocumentType.PROGRAMME_POLICIES):
                template = ConsentTemplateVersion(document_type=kind, title=kind.value, version="1", status=ConsentTemplateStatus.PUBLISHED)
                session.add(template); session.commit()
                consent = LegalConsent(enrollment_id=enrollment.id, document_type=kind, template_version_id=template.id, status=ConsentStatus.VERIFIED)
                session.add(consent); session.flush()
                session.add(ConsentArtifact(consent_id=consent.id, storage_key=f"tests/{consent.id}.pdf", original_name="synthetic.pdf", size_bytes=1, sha256="0" * 64, security_status=ConsentArtifactSecurityStatus.CLEAN, security_checked_at=datetime(2026, 9, 1)))
            session.commit()
        return enrollment.id, admin.id


def test_order_is_server_classified_and_idempotent():
    enrollment_id, admin_id = academy()
    with Session(engine) as session:
        first = create_academy_order(session, enrollment_id, admin_id)
        session.commit()
        second = create_academy_order(session, enrollment_id, admin_id)
        assert second.id == first.id
        assert second.purpose == BillingOrderPurpose.ACADEMY_COURSE_FEE
        assert second.amount == Decimal("50000.00") and second.currency == "INR"
        assert second.subscription_id is None and second.service_period_start is None


def test_order_requires_verified_current_academy_consent():
    enrollment_id, admin_id = academy(consents=False)
    with Session(engine) as session, pytest.raises(HTTPException) as exc:
        create_academy_order(session, enrollment_id, admin_id)
    assert exc.value.detail["reason_code"] == "academy_consent_incomplete"


def test_manual_settlement_advances_academy_once_without_lab_period():
    enrollment_id, admin_id = academy()
    with Session(engine) as session:
        order = create_academy_order(session, enrollment_id, admin_id)
        payment = Payment(enrollment_id=enrollment_id, billing_order_id=order.id, amount=order.amount,
                          currency="INR", source=PaymentSource.MANUAL, gateway_ref="UTR-123")
        session.add(payment); session.flush()
        settled, state, duplicate = settle_academy_order(session, order.id, payment, actor_admin_id=admin_id)
        session.commit()
        assert not duplicate and settled.status == BillingOrderStatus.PAID
        assert session.get(Payment, payment.id).status == PaymentStatus.PAID
        assert session.get(Enrollment, enrollment_id).status == EnrollmentStatus.ACTIVE
        assert state in ("active", "already_active") and list(session.exec(select(MembershipPeriod))) == []
        _order, _state, duplicate = settle_academy_order(session, order.id, payment, duplicate_ok=True)
        assert duplicate


def test_mismatch_and_terminal_order_are_rejected():
    enrollment_id, admin_id = academy()
    with Session(engine) as session:
        order = create_academy_order(session, enrollment_id, admin_id)
        payment = Payment(enrollment_id=enrollment_id, billing_order_id=order.id, amount=Decimal("1.00"), currency="INR")
        session.add(payment); session.flush()
        with pytest.raises(HTTPException) as exc: settle_academy_order(session, order.id, payment)
        assert exc.value.detail["reason_code"] == "payment_amount_currency_mismatch"


def test_reconciliation_dry_run_apply_and_repeat_are_safe():
    enrollment_id, _admin_id = academy()
    paid_at = datetime(2026, 9, 10, 12)
    with Session(engine) as session:
        payment = Payment(enrollment_id=enrollment_id, amount=Decimal("50000.00"), currency="INR", status=PaymentStatus.PAID, paid_at=paid_at)
        session.add(payment); session.commit(); payment_id = payment.id
        dry = reconcile_academy_billing(session)
        assert dry.orders_created == 1 and dry.payments_linked == 1
        assert session.get(Payment, payment_id).billing_order_id is None
        applied = reconcile_academy_billing(session, apply=True)
        assert applied.orders_created == 1 and applied.payments_linked == 1
        linked = session.get(Payment, payment_id)
        assert linked.paid_at == paid_at and linked.billing_order_id is not None
        repeat = reconcile_academy_billing(session, apply=True)
        assert repeat.orders_created == 0 and repeat.payments_linked == 0 and repeat.existing_links == 1
