"""Opt-in concurrency/invariant verification for an isolated lab4b* PostgreSQL database."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from decimal import Decimal
from threading import Barrier
from uuid import uuid4

from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from fastapi import HTTPException
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, SQLModel, select

from app.core.config import get_settings
from app.models import (
    UserAccount, BillingOrder, ConsentArtifact, ConsentTemplateVersion, Enrollment, LegalConsent,
    MembershipPeriod, Payment, Product, Student, Subscription,
)
from app.models.enums import (
    BillingCycle, BillingOrderPurpose, BillingOrderStatus, ConsentArtifactSecurityStatus, ConsentDocumentType,
    ConsentStatus, ConsentTemplateStatus, EnrollmentStatus, PaymentSource,
    ProductType, SubscriptionStatus,
)
from app.services.lab_membership import (
    create_initial_order, create_renewal_order, reconcile_memberships,
    schedule_cancellation, settle_billing_order,
)


def main() -> None:
    url = make_url(get_settings().DATABASE_URL)
    if url.get_backend_name() != "postgresql" or not (url.database or "").startswith("lab4b"):
        raise RuntimeError("Refusing verification: use an isolated PostgreSQL database named lab4b*.")
    engine = create_engine(url, pool_pre_ping=True)
    try:
        with engine.connect() as connection:
            assert not compare_metadata(MigrationContext.configure(connection), SQLModel.metadata)
            enum_rows = connection.execute(text(
                "SELECT typname, array_agg(enumlabel ORDER BY enumsortorder) FROM pg_enum "
                "JOIN pg_type ON pg_type.oid=enumtypid WHERE typname IN "
                "('consentdocumenttype','billingorderpurpose','billingorderstatus','subscriptionstatus') GROUP BY typname"
            )).all()
            enums = {name: labels for name, labels in enum_rows}
            assert enums["billingorderpurpose"] == ["LAB_INITIAL_MEMBERSHIP", "LAB_MEMBERSHIP_RENEWAL", "ACADEMY_COURSE_FEE"]
            assert enums["billingorderstatus"] == ["PENDING", "PAID", "CANCELLED", "EXPIRED"]
            assert enums["consentdocumenttype"][-2:] == ["LAB_MEMBERSHIP_AGREEMENT", "LAB_RISK_ACKNOWLEDGEMENT"]
            assert enums["subscriptionstatus"] == ["ACTIVE", "PAST_DUE", "CANCELLED", "EXPIRED"]
            expected = {
                "ck_billingorder_purpose_amount", "ck_billingorder_currency_inr", "ck_billingorder_academy_shape",
                "ck_billingorder_service_period", "ck_membershipperiod_positive_range",
                "fk_billingorder_enrollment", "fk_billingorder_subscription",
                "fk_membershipperiod_billing_order", "fk_membershipperiod_subscription",
                "fk_payment_billing_order", "uq_membershipperiod_billing_order",
                "uq_membershipperiod_subscription_bounds",
            }
            actual = set(connection.execute(text("SELECT conname FROM pg_constraint")).scalars())
            assert expected <= actual, expected - actual

        with Session(engine) as session:
            admin = UserAccount(email=f"pg-lab4b-{uuid4().hex}@example.com", hashed_password="test", full_name="Lab 4B")
            academy = Product(name="PG Academy", type=ProductType.ACADEMY, price=Decimal("50000"), billing_cycle=BillingCycle.ONE_TIME, duration_months=3)
            lab = Product(name="PG Lab", type=ProductType.LAB, price=Decimal("4999"), billing_cycle=BillingCycle.MONTHLY)
            students = [Student(full_name=f"PG Lab {i}", email=f"pg-lab4b-{uuid4().hex}@example.com", phone="1") for i in range(3)]
            session.add(admin); session.add(academy); session.add(lab); session.add_all(students); session.commit()
            enrollment_ids = []
            for student in students:
                session.add(Enrollment(student_id=student.id, product_id=academy.id, status=EnrollmentStatus.COMPLETED, fee_amount=academy.price))
                lab_enrollment = Enrollment(student_id=student.id, product_id=lab.id, status=EnrollmentStatus.PENDING, fee_amount=lab.price)
                session.add(lab_enrollment); session.commit(); enrollment_ids.append(lab_enrollment.id)
                for document_type in (ConsentDocumentType.LAB_MEMBERSHIP_AGREEMENT, ConsentDocumentType.LAB_RISK_ACKNOWLEDGEMENT):
                    template = ConsentTemplateVersion(document_type=document_type, title=document_type.value, version=uuid4().hex, status=ConsentTemplateStatus.PUBLISHED)
                    session.add(template); session.commit()
                    consent = LegalConsent(enrollment_id=lab_enrollment.id, document_type=document_type, template_version_id=template.id, status=ConsentStatus.VERIFIED)
                    session.add(consent); session.flush()
                    session.add(ConsentArtifact(consent_id=consent.id, storage_key=f"verifier/{consent.id}.pdf", original_name="synthetic.pdf", size_bytes=1, sha256="0" * 64, security_status=ConsentArtifactSecurityStatus.CLEAN, security_checked_at=datetime(2026, 9, 1))); session.commit()
                    template.status = ConsentTemplateStatus.RETIRED; session.add(template); session.commit()
            admin_id = admin.id

        initial_barrier = Barrier(2)
        def create_once(_):
            with Session(engine) as session:
                initial_barrier.wait(timeout=10)
                try:
                    order = create_initial_order(session, enrollment_ids[0], admin_id); session.commit()
                    return order.id
                except IntegrityError:
                    session.rollback()
                    with Session(engine) as retry:
                        return retry.exec(select(BillingOrder.id).where(BillingOrder.enrollment_id == enrollment_ids[0], BillingOrder.status == BillingOrderStatus.PENDING)).one()
        with ThreadPoolExecutor(max_workers=2) as pool:
            ids = list(pool.map(create_once, range(2)))
        assert ids[0] == ids[1]

        with Session(engine) as session:
            manual_order = create_initial_order(session, enrollment_ids[1], admin_id); session.commit(); manual_order_id = manual_order.id
        settle_barrier = Barrier(2)
        def manual_once(index):
            with Session(engine) as session:
                settle_barrier.wait(timeout=10)
                try:
                    order = session.exec(select(BillingOrder).where(BillingOrder.id == manual_order_id).with_for_update()).one()
                    existing = session.exec(select(Payment).where(Payment.billing_order_id == order.id)).first()
                    if existing: return 409
                    payment = Payment(enrollment_id=order.enrollment_id, billing_order_id=order.id, amount=order.amount, source=PaymentSource.MANUAL, gateway_ref=f"PG-{index}", recorded_by_admin_id=admin_id)
                    session.add(payment); session.flush(); settle_billing_order(session, order.id, payment); session.commit(); return 200
                except (HTTPException, IntegrityError):
                    session.rollback(); return 409
        with ThreadPoolExecutor(max_workers=2) as pool:
            assert sorted(pool.map(manual_once, range(2))) == [200, 409]
        with Session(engine) as session:
            assert len(list(session.exec(select(MembershipPeriod).join(BillingOrder).where(BillingOrder.id == manual_order_id)))) == 1

        with Session(engine) as session:
            webhook_order = create_initial_order(session, enrollment_ids[2], admin_id); session.flush()
            gateway_payment = Payment(enrollment_id=webhook_order.enrollment_id, billing_order_id=webhook_order.id, amount=webhook_order.amount, source=PaymentSource.GATEWAY_LINK, gateway_order_id="plink_pg")
            session.add(gateway_payment); session.commit(); webhook_order_id = webhook_order.id; gateway_payment_id = gateway_payment.id
        webhook_barrier = Barrier(2)
        def webhook_once(_):
            with Session(engine) as session:
                webhook_barrier.wait(timeout=10)
                payment = session.exec(select(Payment).where(Payment.id == gateway_payment_id).with_for_update()).one()
                order, period, duplicate = settle_billing_order(session, webhook_order_id, payment, duplicate_ok=True)
                session.commit(); return duplicate, period.id if period else None
        with ThreadPoolExecutor(max_workers=2) as pool:
            outcomes = list(pool.map(webhook_once, range(2)))
        assert sorted(duplicate for duplicate, _period in outcomes) == [False, True]
        with Session(engine) as session:
            assert len(list(session.exec(select(MembershipPeriod).where(MembershipPeriod.billing_order_id == webhook_order_id)))) == 1
            subscription = session.exec(select(Subscription).where(Subscription.enrollment_id == enrollment_ids[2])).one()

        renewal_barrier = Barrier(2)
        def renew_once(_):
            with Session(engine) as session:
                renewal_barrier.wait(timeout=10)
                try:
                    order = create_renewal_order(session, enrollment_ids[2], admin_id); session.commit(); return order.id
                except IntegrityError:
                    session.rollback()
                    with Session(engine) as retry:
                        return retry.exec(select(BillingOrder.id).where(BillingOrder.subscription_id == subscription.id, BillingOrder.status == BillingOrderStatus.PENDING)).one()
        with ThreadPoolExecutor(max_workers=2) as pool:
            renewal_ids = list(pool.map(renew_once, range(2)))
        assert renewal_ids[0] == renewal_ids[1]

        with Session(engine) as session:
            subscription = session.exec(select(Subscription).where(Subscription.enrollment_id == enrollment_ids[1])).one()
            schedule_cancellation(session, subscription.id); session.commit()
            period = session.exec(select(MembershipPeriod).where(MembershipPeriod.subscription_id == subscription.id)).one()
            checked, changes, _ = reconcile_memberships(session, now=period.ends_at, apply=True)
            assert checked >= 1 and any(change.next_status == SubscriptionStatus.CANCELLED for change in changes)
            assert session.get(Subscription, subscription.id).status == SubscriptionStatus.CANCELLED

        print("PostgreSQL Lab 4B verified: drift/enums/constraints, initial-order, manual-settlement, webhook and renewal concurrency, one-period advancement, cancellation and half-open expiry.")
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
