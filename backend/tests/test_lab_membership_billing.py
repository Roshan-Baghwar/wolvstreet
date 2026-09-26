import hashlib
import hmac
import json
import os
from datetime import datetime, timedelta
from decimal import Decimal
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine, select

os.environ["DATABASE_URL"] = "sqlite://"
os.environ["JWT_SECRET_KEY"] = "testsecret"
os.environ["RAZORPAY_WEBHOOK_SECRET"] = "test-webhook-secret"

from app.core.deps import get_session
from app.core.security import create_access_token, hash_password
from app.main import app
from app.models import (
    AcademyEnrollmentTerm,
    BillingOrder,
    ConsentArtifact,
    ConsentTemplateVersion,
    Enrollment,
    LegalConsent,
    MembershipPeriod,
    Payment,
    Product,
    Student,
    Subscription,
)
from app.models.enums import (
    AcademyTermSource,
    BillingCycle,
    BillingOrderPurpose,
    BillingOrderStatus,
    ConsentDocumentType,
    ConsentArtifactSecurityStatus,
    ConsentStatus,
    ConsentTemplateStatus,
    EnrollmentStatus,
    PaymentSource,
    PaymentStatus,
    ProductType,
    SubscriptionStatus,
)
from app.services.consent import get_missing_consents
from app.services.lab_membership import (
    add_calendar_month,
    create_initial_order,
    create_renewal_order,
    reconcile_memberships,
    settle_billing_order,
)
from app.core.time import utc_now_naive
from app.services.academy_lifecycle import add_calendar_months
from tests.identity_helpers import admin_account


engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)


def override_get_session():
    with Session(engine) as session:
        yield session


@pytest.fixture(autouse=True)
def database():
    SQLModel.metadata.drop_all(engine)
    SQLModel.metadata.create_all(engine)
    app.dependency_overrides[get_session] = override_get_session
    yield
    app.dependency_overrides.clear()


@pytest.fixture
def client():
    return TestClient(app)


@pytest.fixture
def admin():
    with Session(engine) as session:
        row = admin_account(email="billing-admin@example.com", hashed_password=hash_password("password"), full_name="Billing Admin")
        session.add(row); session.commit(); session.refresh(row)
        return row


@pytest.fixture
def headers(admin):
    return {"Authorization": f"Bearer {create_access_token(str(admin.id))}"}


def setup_lab(*, consent_status=ConsentStatus.VERIFIED):
    with Session(engine) as session:
        student = Student(full_name="Lab Member", email=f"lab-{uuid4().hex}@example.com", phone="9999999999")
        academy = Product(name="Academy", type=ProductType.ACADEMY, price=Decimal("50000"), billing_cycle=BillingCycle.ONE_TIME, duration_months=3)
        lab = Product(name="WOLVS Lab", type=ProductType.LAB, price=Decimal("4999.00"), billing_cycle=BillingCycle.MONTHLY)
        session.add(student); session.add(academy); session.add(lab); session.commit()
        academy_enrollment = Enrollment(student_id=student.id, product_id=academy.id, status=EnrollmentStatus.ACTIVE, fee_amount=academy.price)
        lab_enrollment = Enrollment(student_id=student.id, product_id=lab.id, status=EnrollmentStatus.PENDING, fee_amount=lab.price)
        session.add(academy_enrollment); session.add(lab_enrollment); session.commit()
        now = utc_now_naive()
        session.add(AcademyEnrollmentTerm(enrollment_id=academy_enrollment.id, source=AcademyTermSource.ACTIVATION,
            scheduled_start=now, scheduled_end=add_calendar_months(now, 3), activated_at=now))
        session.commit()
        for index, document_type in enumerate((ConsentDocumentType.LAB_MEMBERSHIP_AGREEMENT, ConsentDocumentType.LAB_RISK_ACKNOWLEDGEMENT), 1):
            template = ConsentTemplateVersion(document_type=document_type, title=document_type.value, version=f"1.{index}", status=ConsentTemplateStatus.PUBLISHED)
            session.add(template); session.commit(); session.refresh(template)
            consent = LegalConsent(enrollment_id=lab_enrollment.id, document_type=document_type, template_version_id=template.id, status=consent_status)
            session.add(consent); session.flush()
            session.add(ConsentArtifact(consent_id=consent.id, storage_key=f"tests/{consent.id}.pdf", original_name="synthetic.pdf", size_bytes=1, sha256="0" * 64, security_status=ConsentArtifactSecurityStatus.CLEAN, security_checked_at=now))
            session.commit()
        return lab_enrollment.id


def make_initial_order(enrollment_id, admin_id):
    with Session(engine) as session:
        order = create_initial_order(session, enrollment_id, admin_id)
        session.commit(); session.refresh(order)
        return order.id


def webhook_body(payment, order, *, amount=499900, currency="INR"):
    return json.dumps({
        "event": "payment_link.paid",
        "payload": {
            "payment_link": {"entity": {"id": payment.gateway_order_id, "amount": amount, "currency": currency, "notes": {"payment_id": str(payment.id), "billing_order_id": str(order.id)}}},
            "payment": {"entity": {"id": "pay_lab_membership", "amount": amount, "currency": currency}},
        },
    }, separators=(",", ":")).encode()


def signed_headers(body):
    return {"X-Razorpay-Signature": hmac.new(b"test-webhook-secret", body, hashlib.sha256).hexdigest(), "Content-Type": "application/json"}


def test_calendar_month_clamps_and_period_is_half_open():
    assert add_calendar_month(datetime(2027, 1, 31, 9)) == datetime(2027, 2, 28, 9)
    assert add_calendar_month(datetime(2028, 1, 31, 9)) == datetime(2028, 2, 29, 9)
    assert add_calendar_month(datetime(2027, 3, 31, 9)) == datetime(2027, 4, 30, 9)


def test_lab_consent_requires_both_verified_versioned_documents():
    enrollment_id = setup_lab(consent_status=ConsentStatus.PENDING_VERIFICATION)
    with Session(engine) as session:
        assert get_missing_consents(session, enrollment_id) == set((ConsentDocumentType.LAB_MEMBERSHIP_AGREEMENT, ConsentDocumentType.LAB_RISK_ACKNOWLEDGEMENT))
        rows = list(session.exec(select(LegalConsent).where(LegalConsent.enrollment_id == enrollment_id)))
        rows[0].status = ConsentStatus.VERIFIED
        rows[1].status = ConsentStatus.REJECTED
        session.add_all(rows); session.commit()
        assert get_missing_consents(session, enrollment_id) == {ConsentDocumentType.LAB_RISK_ACKNOWLEDGEMENT}
        rows[1].status = ConsentStatus.VERIFIED
        session.add(rows[1]); session.commit()
        assert get_missing_consents(session, enrollment_id) == set()


def test_retired_verified_template_remains_valid_without_reconsent():
    enrollment_id = setup_lab()
    with Session(engine) as session:
        template = session.exec(select(ConsentTemplateVersion).where(ConsentTemplateVersion.document_type == ConsentDocumentType.LAB_MEMBERSHIP_AGREEMENT)).first()
        template.status = ConsentTemplateStatus.RETIRED; session.add(template)
        session.add(ConsentTemplateVersion(document_type=template.document_type, title="New", version="2", status=ConsentTemplateStatus.PUBLISHED))
        session.commit()
        assert get_missing_consents(session, enrollment_id) == set()


def test_cross_product_consent_upload_is_rejected(client, headers):
    lab_enrollment_id = setup_lab()
    with Session(engine) as session:
        lab_enrollment = session.get(Enrollment, lab_enrollment_id)
        academy_id = session.exec(select(Enrollment.id).where(Enrollment.student_id == lab_enrollment.student_id, Enrollment.id != lab_enrollment.id)).first()
        lab_template = session.exec(select(ConsentTemplateVersion).where(ConsentTemplateVersion.document_type == ConsentDocumentType.LAB_MEMBERSHIP_AGREEMENT)).first()
    pdf = ("document.pdf", b"%PDF-1.4\n%%EOF", "application/pdf")
    response = client.post(f"/api/v1/enrollments/{academy_id}/consents/upload", headers=headers, data={"document_type": "lab_membership_agreement", "template_version_id": str(lab_template.id)}, files={"document": pdf})
    assert response.status_code == 409
    response = client.post(f"/api/v1/enrollments/{lab_enrollment_id}/consents/upload", headers=headers, data={"document_type": "enrollment_agreement", "template_version_id": str(uuid4())}, files={"document": pdf})
    assert response.status_code == 409


def test_initial_order_requires_consent_and_is_idempotent(client, headers, admin):
    enrollment_id = setup_lab(consent_status=ConsentStatus.PENDING_VERIFICATION)
    path = f"/api/v1/enrollments/{enrollment_id}/lab-billing-orders/initial"
    response = client.post(path, headers=headers)
    assert response.status_code == 409
    with Session(engine) as session:
        rows = list(session.exec(select(LegalConsent).where(LegalConsent.enrollment_id == enrollment_id)))
        for row in rows: row.status = ConsentStatus.VERIFIED; session.add(row)
        session.commit()
    first = client.post(path, headers=headers)
    second = client.post(path, headers=headers)
    assert first.status_code == second.status_code == 201
    assert first.json()["id"] == second.json()["id"]
    assert first.json()["purpose"] == "lab_initial_membership"
    assert Decimal(first.json()["amount"]) == Decimal("4999") and first.json()["currency"] == "INR"


def test_manual_settlement_activates_exactly_one_period(client, headers, admin):
    enrollment_id = setup_lab()
    order_id = make_initial_order(enrollment_id, admin.id)
    bad = client.post(f"/api/v1/lab-billing-orders/{order_id}/manual-settlement", headers=headers, json={"amount": "4998.99", "external_reference": "UTR-1"})
    assert bad.status_code == 422
    response = client.post(f"/api/v1/lab-billing-orders/{order_id}/manual-settlement", headers=headers, json={"amount": "4999.00", "external_reference": "UTR-VERIFIED-1"})
    assert response.status_code == 200
    assert response.json()["status"] == "paid" and response.json()["payment"]["recorded_by_admin_id"] == str(admin.id)
    assert client.post(f"/api/v1/lab-billing-orders/{order_id}/manual-settlement", headers=headers, json={"amount": "4999.00", "external_reference": "UTR-VERIFIED-1"}).status_code == 409
    with Session(engine) as session:
        order = session.get(BillingOrder, order_id)
        periods = list(session.exec(select(MembershipPeriod).where(MembershipPeriod.billing_order_id == order.id)))
        payment = session.exec(select(Payment).where(Payment.billing_order_id == order.id)).one()
        enrollment = session.get(Enrollment, enrollment_id)
        assert len(periods) == 1 and payment.status == PaymentStatus.PAID and enrollment.status == EnrollmentStatus.ACTIVE
        assert periods[0].ends_at == add_calendar_month(periods[0].starts_at)


def test_early_renewal_extends_from_paid_end_and_only_one_future_period(admin):
    enrollment_id = setup_lab()
    with Session(engine) as session:
        order = create_initial_order(session, enrollment_id, admin.id); session.flush()
        payment = Payment(enrollment_id=enrollment_id, billing_order_id=order.id, amount=order.amount, source=PaymentSource.MANUAL)
        session.add(payment); session.flush()
        initial_time = datetime(2028, 1, 31, 12)
        settle_billing_order(session, order.id, payment, settled_at=initial_time); session.commit()
        renewal = create_renewal_order(session, enrollment_id, admin.id, now=datetime(2028, 2, 1)); session.flush()
        assert renewal.service_period_start == datetime(2028, 2, 29, 12)
        assert renewal.service_period_end == datetime(2028, 3, 29, 12)
        renewal_payment = Payment(enrollment_id=enrollment_id, billing_order_id=renewal.id, amount=renewal.amount, source=PaymentSource.MANUAL)
        session.add(renewal_payment); session.flush()
        settle_billing_order(session, renewal.id, renewal_payment, settled_at=datetime(2028, 2, 2)); session.commit()
        with pytest.raises(Exception) as exc:
            create_renewal_order(session, enrollment_id, admin.id, now=datetime(2028, 2, 3))
        assert getattr(exc.value, "status_code", None) == 409
        assert len(list(session.exec(select(MembershipPeriod)))) == 2


def test_expired_renewal_starts_at_settlement_without_backdating(admin):
    enrollment_id = setup_lab()
    with Session(engine) as session:
        first = create_initial_order(session, enrollment_id, admin.id); session.flush()
        payment = Payment(enrollment_id=enrollment_id, billing_order_id=first.id, amount=first.amount, source=PaymentSource.MANUAL)
        session.add(payment); session.flush()
        settle_billing_order(session, first.id, payment, settled_at=datetime(2027, 1, 1)); session.commit()
        renewal = create_renewal_order(session, enrollment_id, admin.id, now=datetime(2027, 3, 5)); session.flush()
        assert renewal.service_period_start is None
        renewal_payment = Payment(enrollment_id=enrollment_id, billing_order_id=renewal.id, amount=renewal.amount, source=PaymentSource.MANUAL)
        session.add(renewal_payment); session.flush()
        settle_time = datetime(2027, 3, 10, 15, 30)
        _order, period, _ = settle_billing_order(session, renewal.id, renewal_payment, settled_at=settle_time)
        session.commit()
        assert period.starts_at == settle_time and period.ends_at == datetime(2027, 4, 10, 15, 30)


def test_payment_link_uses_trusted_order_metadata_and_is_reused(client, headers, admin, monkeypatch):
    enrollment_id = setup_lab(); order_id = make_initial_order(enrollment_id, admin.id)
    captured = {}
    def create_link(**kwargs):
        captured.update(kwargs); return {"id": "plink_lab_order", "short_url": "https://rzp.example/link", "status": "created"}
    monkeypatch.setattr("app.api.routes.lab_memberships.create_payment_link", create_link)
    monkeypatch.setattr("app.api.routes.lab_memberships.fetch_payment_link", lambda _id: {"id": "plink_lab_order", "short_url": "https://rzp.example/link", "status": "created"})
    first = client.post(f"/api/v1/lab-billing-orders/{order_id}/payment-link", headers=headers)
    second = client.post(f"/api/v1/lab-billing-orders/{order_id}/payment-link", headers=headers)
    assert first.status_code == second.status_code == 201
    assert first.json()["existing"] is False and second.json()["existing"] is True
    assert captured["amount"] == Decimal("4999.00")
    assert captured["reference_billing_order_id"] == str(order_id)


def test_gateway_failure_leaves_recoverable_pending_order(client, headers, admin, monkeypatch):
    enrollment_id = setup_lab(); order_id = make_initial_order(enrollment_id, admin.id)
    from app.core.razorpay_client import GatewayConfigurationError
    monkeypatch.setattr("app.api.routes.lab_memberships.create_payment_link", lambda **_kwargs: (_ for _ in ()).throw(GatewayConfigurationError("missing")))
    assert client.post(f"/api/v1/lab-billing-orders/{order_id}/payment-link", headers=headers).status_code == 502
    with Session(engine) as session:
        assert session.get(BillingOrder, order_id).status == BillingOrderStatus.PENDING
        payment = session.exec(select(Payment).where(Payment.billing_order_id == order_id)).one()
        assert payment.status == PaymentStatus.FAILED and payment.gateway_ref == "configuration_failed"


def test_valid_webhook_is_idempotent_and_advances_once(client, headers, admin, monkeypatch):
    enrollment_id = setup_lab(); order_id = make_initial_order(enrollment_id, admin.id)
    monkeypatch.setattr("app.api.routes.lab_memberships.create_payment_link", lambda **_kwargs: {"id": "plink_lab_webhook", "short_url": "https://rzp.example/webhook", "status": "created"})
    assert client.post(f"/api/v1/lab-billing-orders/{order_id}/payment-link", headers=headers).status_code == 201
    with Session(engine) as session:
        order = session.get(BillingOrder, order_id)
        payment = session.exec(select(Payment).where(Payment.billing_order_id == order_id)).one()
        body = webhook_body(payment, order)
    first = client.post("/api/v1/webhooks/razorpay", content=body, headers=signed_headers(body))
    second = client.post("/api/v1/webhooks/razorpay", content=body, headers=signed_headers(body))
    assert first.status_code == second.status_code == 200
    assert first.json()["status"] == "processed" and second.json()["status"] == "already_processed"
    with Session(engine) as session:
        assert len(list(session.exec(select(MembershipPeriod).where(MembershipPeriod.billing_order_id == order_id)))) == 1


def test_webhook_rejects_signature_amount_currency_and_order_reference(client, headers, admin, monkeypatch):
    enrollment_id = setup_lab(); order_id = make_initial_order(enrollment_id, admin.id)
    monkeypatch.setattr("app.api.routes.lab_memberships.create_payment_link", lambda **_kwargs: {"id": "plink_lab_mismatch", "short_url": "https://rzp.example/mismatch", "status": "created"})
    client.post(f"/api/v1/lab-billing-orders/{order_id}/payment-link", headers=headers)
    with Session(engine) as session:
        order = session.get(BillingOrder, order_id); payment = session.exec(select(Payment).where(Payment.billing_order_id == order_id)).one()
        wrong_amount = webhook_body(payment, order, amount=499800)
        wrong_currency = webhook_body(payment, order, currency="USD")
        wrong_order = webhook_body(payment, order).replace(str(order.id).encode(), str(uuid4()).encode())
    assert client.post("/api/v1/webhooks/razorpay", content=wrong_amount, headers=signed_headers(wrong_amount)).status_code == 400
    assert client.post("/api/v1/webhooks/razorpay", content=wrong_currency, headers=signed_headers(wrong_currency)).status_code == 400
    assert client.post("/api/v1/webhooks/razorpay", content=wrong_order, headers=signed_headers(wrong_order)).status_code == 409
    assert client.post("/api/v1/webhooks/razorpay", content=wrong_amount, headers={"X-Razorpay-Signature": "bad"}).status_code == 400


def test_cancellation_retains_access_cancels_pending_renewal_and_can_be_undone(client, headers, admin):
    enrollment_id = setup_lab(); order_id = make_initial_order(enrollment_id, admin.id)
    client.post(f"/api/v1/lab-billing-orders/{order_id}/manual-settlement", headers=headers, json={"amount": "4999", "external_reference": "UTR-CANCEL"})
    renewal = client.post(f"/api/v1/enrollments/{enrollment_id}/lab-billing-orders/renewal", headers=headers).json()
    with Session(engine) as session: subscription = session.exec(select(Subscription).where(Subscription.enrollment_id == enrollment_id)).one()
    cancelled = client.post(f"/api/v1/lab-subscriptions/{subscription.id}/cancel-at-period-end", headers=headers)
    assert cancelled.status_code == 200 and cancelled.json()["cancel_at_period_end"] is True and cancelled.json()["access_active"] is True
    with Session(engine) as session: assert session.get(BillingOrder, UUID(renewal["id"])).status == BillingOrderStatus.CANCELLED
    repeated = client.post(f"/api/v1/lab-subscriptions/{subscription.id}/cancel-at-period-end", headers=headers)
    assert repeated.status_code == 200
    undone = client.post(f"/api/v1/lab-subscriptions/{subscription.id}/undo-cancellation", headers=headers)
    assert undone.status_code == 200 and undone.json()["cancel_at_period_end"] is False


def test_reconciliation_is_dry_run_idempotent_and_enforces_half_open_boundary(admin):
    enrollment_id = setup_lab()
    with Session(engine) as session:
        order = create_initial_order(session, enrollment_id, admin.id); session.flush()
        payment = Payment(enrollment_id=enrollment_id, billing_order_id=order.id, amount=order.amount, source=PaymentSource.MANUAL)
        session.add(payment); session.flush()
        settle_billing_order(session, order.id, payment, settled_at=datetime(2027, 1, 1)); session.commit()
        subscription = session.exec(select(Subscription).where(Subscription.enrollment_id == enrollment_id)).one()
        checked, changes, _ = reconcile_memberships(session, now=datetime(2027, 2, 1), apply=False)
        assert checked == 1 and changes[0].next_status == SubscriptionStatus.EXPIRED
        assert subscription.status == SubscriptionStatus.ACTIVE
        reconcile_memberships(session, now=datetime(2027, 2, 1), apply=True)
        session.refresh(subscription)
        assert subscription.status == SubscriptionStatus.EXPIRED and session.get(Enrollment, enrollment_id).status == EnrollmentStatus.PENDING
        _checked, changes, _ = reconcile_memberships(session, now=datetime(2027, 2, 1), apply=True)
        assert changes == []


def test_membership_detail_and_order_list_are_authoritative(client, headers, admin):
    enrollment_id = setup_lab(); order_id = make_initial_order(enrollment_id, admin.id)
    detail = client.get(f"/api/v1/enrollments/{enrollment_id}/lab-membership", headers=headers)
    assert detail.status_code == 200 and detail.json()["state"] == "initial_payment_pending"
    assert detail.json()["access_active"] is False and len(detail.json()["orders"]) == 1
    listing = client.get(f"/api/v1/admin/billing-orders?enrollment_id={enrollment_id}&purpose=lab_initial_membership", headers=headers)
    assert listing.status_code == 200 and listing.json()["total"] == 1 and listing.json()["items"][0]["id"] == str(order_id)


def test_openapi_exposes_lab_billing_without_trusted_financial_patch(client):
    paths = client.get("/openapi.json").json()["paths"]
    assert "/api/v1/enrollments/{enrollment_id}/lab-membership" in paths
    assert "/api/v1/lab-billing-orders/{order_id}/manual-settlement" in paths
    assert all("patch" not in operations for path, operations in paths.items() if "lab-billing-orders" in path)
