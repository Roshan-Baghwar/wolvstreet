import hashlib
import hmac
import json
from datetime import date
from decimal import Decimal
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine, select

from app.core.deps import get_session
from app.core.security import create_access_token, hash_password
from app.main import app
from app.models import (
    BillingOrder,
    Enrollment,
    LegalConsent,
    Payment,
    Product,
    Student,
    Subscription,
)
from app.models.enums import (
    BillingCycle,
    BillingOrderPurpose,
    ConsentDocumentType,
    ConsentStatus,
    EnrollmentStatus,
    PaymentSource,
    PaymentStatus,
    ProductType,
    SubscriptionStatus,
)
from tests.identity_helpers import admin_account


engine = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)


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
def context():
    with Session(engine) as session:
        admin = admin_account(
            email="lockdown-admin@example.com",
            hashed_password=hash_password("test-password"),
            full_name="Lockdown Admin",
        )
        student = Student(
            full_name="Policy Student",
            email="policy-student@example.com",
            phone="9999999999",
        )
        academy = Product(
            name="Academy",
            type=ProductType.ACADEMY,
            price=Decimal("50000.00"),
            billing_cycle=BillingCycle.ONE_TIME,
            duration_months=3,
        )
        floor = Product(
            name="WOLVS Floor",
            type=ProductType.WOLVS_FLOOR,
            price=Decimal("50000.00"),
            billing_cycle=BillingCycle.MONTHLY,
        )
        session.add_all([admin, student, academy, floor])
        session.commit()
        return {
            "headers": {"Authorization": f"Bearer {create_access_token(str(admin.id))}"},
            "admin_id": admin.id,
            "student_id": student.id,
            "academy_id": academy.id,
            "floor_id": floor.id,
        }


def reason(response):
    assert response.status_code == 409, response.text
    return response.json()["detail"]["reason_code"]


def signed_webhook(payment: Payment, *, order_id=None):
    body = json.dumps({
        "event": "payment_link.paid",
        "payload": {
            "payment_link": {"entity": {
                "id": payment.gateway_order_id,
                "amount": int(payment.amount * 100),
                "currency": payment.currency,
                "notes": {
                    "payment_id": str(payment.id),
                    **({"billing_order_id": str(order_id)} if order_id else {}),
                },
            }},
            "payment": {"entity": {
                "id": "pay_product_lockdown",
                "amount": int(payment.amount * 100),
                "currency": payment.currency,
            }},
        },
    }, separators=(",", ":")).encode()
    signature = hmac.new(b"test-webhook-secret", body, hashlib.sha256).hexdigest()
    return body, {"Content-Type": "application/json", "X-Razorpay-Signature": signature}


def test_floor_public_lead_remains_allowed_but_enrollment_is_rejected(client, context):
    lead = client.post("/api/v1/leads", json={
        "full_name": "Floor Prospect",
        "email": "floor-prospect@example.com",
        "phone": "9999999998",
        "interested_in": "wolvs_floor",
        "message": "Expression of interest only",
    })
    assert lead.status_code == 201
    assert lead.json()["interested_in"] == "wolvs_floor"

    enrollment = client.post("/api/v1/enrollments", headers=context["headers"], json={
        "student_id": str(context["student_id"]),
        "product_id": str(context["floor_id"]),
        "cohort_id": None,
    })
    assert reason(enrollment) == "floor_enrollment_not_available"
    with Session(engine) as session:
        assert session.exec(select(Enrollment).where(Enrollment.product_id == context["floor_id"])).first() is None


def test_historical_floor_lifecycle_is_readable_and_every_generic_write_is_closed(client, context):
    with Session(engine) as session:
        enrollment = Enrollment(
            student_id=context["student_id"], product_id=context["floor_id"],
            status=EnrollmentStatus.ACTIVE, fee_amount=Decimal("50000.00"),
        )
        session.add(enrollment); session.commit()
        payment = Payment(
            enrollment_id=enrollment.id, amount=Decimal("50000.00"),
            status=PaymentStatus.PENDING, source=PaymentSource.GATEWAY_LINK,
            gateway_order_id="plink_historical_floor",
        )
        subscription = Subscription(
            enrollment_id=enrollment.id, status=SubscriptionStatus.ACTIVE,
            next_billing_date=date(2026, 10, 1),
        )
        session.add_all([payment, subscription]); session.commit()
        enrollment_id, payment_id, subscription_id = enrollment.id, payment.id, subscription.id

    assert client.get(f"/api/v1/enrollments/{enrollment_id}", headers=context["headers"]).status_code == 200
    assert client.get(f"/api/v1/enrollments/{enrollment_id}/payments", headers=context["headers"]).json()[0]["id"] == str(payment_id)
    assert client.get(f"/api/v1/enrollments/{enrollment_id}/subscription", headers=context["headers"]).json()["id"] == str(subscription_id)

    requests = (
        client.patch(f"/api/v1/enrollments/{enrollment_id}/status", headers=context["headers"], json={"status": "completed"}),
        client.post(f"/api/v1/enrollments/{enrollment_id}/payments", headers=context["headers"], json={"amount": "50000.00"}),
        client.patch(f"/api/v1/payments/{payment_id}/status", headers=context["headers"], json={"status": "paid"}),
        client.post(f"/api/v1/enrollments/{enrollment_id}/payments/link", headers=context["headers"]),
        client.post(f"/api/v1/enrollments/{enrollment_id}/subscription", headers=context["headers"]),
        client.patch(f"/api/v1/subscriptions/{subscription_id}/status", headers=context["headers"], json={"status": "cancelled"}),
        client.post(f"/api/v1/subscriptions/{subscription_id}/generate-link", headers=context["headers"]),
    )
    assert [reason(item) for item in requests] == [
        "floor_enrollment_not_available",
        "floor_billing_not_available",
        "floor_billing_not_available",
        "floor_billing_not_available",
        "floor_subscription_not_available",
        "floor_subscription_not_available",
        "floor_subscription_not_available",
    ]

    with Session(engine) as session:
        payment = session.get(Payment, payment_id)
        body, headers = signed_webhook(payment)
    webhook = client.post("/api/v1/webhooks/razorpay", content=body, headers=headers)
    assert reason(webhook) == "floor_billing_not_available"
    with Session(engine) as session:
        assert session.get(Enrollment, enrollment_id).status == EnrollmentStatus.ACTIVE
        assert session.get(Payment, payment_id).status == PaymentStatus.PENDING
        assert session.get(Subscription, subscription_id).status == SubscriptionStatus.ACTIVE
        assert session.get(Subscription, subscription_id).next_billing_date == date(2026, 10, 1)


def test_consent_review_cannot_activate_historical_floor_enrollment(client, context):
    with Session(engine) as session:
        enrollment = Enrollment(
            student_id=context["student_id"], product_id=context["floor_id"],
            status=EnrollmentStatus.PENDING, fee_amount=Decimal("50000.00"),
        )
        session.add(enrollment); session.commit()
        consent = LegalConsent(
            enrollment_id=enrollment.id,
            document_type=ConsentDocumentType.RISK_DISCLOSURE,
            status=ConsentStatus.PENDING_VERIFICATION,
        )
        session.add(consent); session.commit()
        enrollment_id, consent_id = enrollment.id, consent.id

    response = client.post(f"/api/v1/consents/{consent_id}/verify", headers=context["headers"])
    assert response.status_code == 409
    assert response.json()["detail"]["reason_code"] == "consent_artifact_not_clean"
    with Session(engine) as session:
        assert session.get(Enrollment, enrollment_id).status == EnrollmentStatus.PENDING


@pytest.mark.parametrize("academy_status", ["pending", "active", "completed", "withdrawn"])
def test_academy_generic_payment_and_link_require_billing_order(client, context, academy_status):
    with Session(engine) as session:
        enrollment = Enrollment(
            student_id=context["student_id"], product_id=context["academy_id"],
            status=EnrollmentStatus(academy_status), fee_amount=Decimal("50000.00"),
        )
        session.add(enrollment); session.commit()
        enrollment_id = enrollment.id

    direct = client.post(f"/api/v1/enrollments/{enrollment_id}/payments", headers=context["headers"], json={"amount": "50000.00"})
    link = client.post(f"/api/v1/enrollments/{enrollment_id}/payments/link", headers=context["headers"])
    status_write = client.patch(f"/api/v1/enrollments/{enrollment_id}/status", headers=context["headers"], json={"status": "active"})
    assert reason(direct) == "academy_billing_order_required"
    assert reason(link) == "academy_billing_order_required"
    assert reason(status_write) == "academy_lifecycle_action_required"


def test_unlinked_academy_payment_is_preserved_read_only_and_webhook_cannot_settle_it(client, context):
    with Session(engine) as session:
        enrollment = Enrollment(
            student_id=context["student_id"], product_id=context["academy_id"],
            status=EnrollmentStatus.ACTIVE, fee_amount=Decimal("50000.00"),
        )
        session.add(enrollment); session.commit()
        payment = Payment(
            enrollment_id=enrollment.id, amount=Decimal("50000.00"),
            status=PaymentStatus.PENDING, source=PaymentSource.GATEWAY_LINK,
            gateway_order_id="plink_historical_academy",
        )
        session.add(payment); session.commit()
        enrollment_id, payment_id = enrollment.id, payment.id
        body, headers = signed_webhook(payment)

    manual = client.patch(f"/api/v1/payments/{payment_id}/status", headers=context["headers"], json={"status": "paid"})
    webhook = client.post("/api/v1/webhooks/razorpay", content=body, headers=headers)
    assert reason(manual) == "academy_billing_order_required"
    assert reason(webhook) == "academy_billing_order_required"
    assert client.get(f"/api/v1/enrollments/{enrollment_id}/payments", headers=context["headers"]).json()[0]["billing_order_id"] is None
    with Session(engine) as session:
        assert session.get(Payment, payment_id).status == PaymentStatus.PENDING
        assert session.get(Enrollment, enrollment_id).status == EnrollmentStatus.ACTIVE


def test_forged_floor_billing_order_cannot_settle_through_webhook(client, context):
    with Session(engine) as session:
        enrollment = Enrollment(
            student_id=context["student_id"], product_id=context["floor_id"],
            status=EnrollmentStatus.PENDING, fee_amount=Decimal("50000.00"),
        )
        session.add(enrollment); session.commit()
        order = BillingOrder(
            enrollment_id=enrollment.id,
            purpose=BillingOrderPurpose.ACADEMY_COURSE_FEE,
            amount=Decimal("50000.00"), currency="INR",
            created_by_admin_id=context["admin_id"],
        )
        session.add(order); session.commit()
        payment = Payment(
            enrollment_id=enrollment.id, billing_order_id=order.id,
            amount=order.amount, currency="INR", source=PaymentSource.GATEWAY_LINK,
            gateway_order_id="plink_forged_floor",
        )
        session.add(payment); session.commit()
        body, headers = signed_webhook(payment, order_id=order.id)
        order_id, payment_id, enrollment_id = order.id, payment.id, enrollment.id

    response = client.post("/api/v1/webhooks/razorpay", content=body, headers=headers)
    assert reason(response) == "floor_billing_not_available"
    with Session(engine) as session:
        assert session.get(BillingOrder, order_id).status.value == "pending"
        assert session.get(Payment, payment_id).status == PaymentStatus.PENDING
        assert session.get(Enrollment, enrollment_id).status == EnrollmentStatus.PENDING
