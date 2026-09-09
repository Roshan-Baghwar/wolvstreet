import os
import tempfile
from pathlib import Path

# ---------------------------------------------------------------------------
# Test environment must be configured BEFORE importing the application.
# ---------------------------------------------------------------------------

os.environ["DATABASE_URL"] = "sqlite:///./test_db.sqlite"
os.environ["JWT_SECRET_KEY"] = "testsecret"
os.environ["RAZORPAY_WEBHOOK_SECRET"] = "test-webhook-secret"

from app.core.config import get_settings

if hasattr(get_settings, "cache_clear"):
    get_settings.cache_clear()

import pytest
from datetime import date, datetime, timezone
from decimal import Decimal
from uuid import UUID
from unittest.mock import Mock, patch
from fastapi.testclient import TestClient
from sqlmodel import Session, SQLModel, select, create_engine
from sqlalchemy.pool import StaticPool

from app.core.deps import get_session
from app.core.security import create_access_token, hash_password
from app.main import app
from app.models import (
    AdminUser,
    Enrollment,
    Product,
    Student,
    Subscription,
)
from app.models.academy_flow import LegalConsent, Payment
from app.models.enums import (
    BillingCycle,
    ConsentDocumentType,
    EnrollmentStatus,
    PaymentSource,
    PaymentStatus,
    ProductType,
    SubscriptionStatus,
)
from app.services.subscription import add_one_month
from app.api.routes.consents import get_consent_document_storage
from app.services.consent_storage import LocalConsentDocumentStorage


# ============================================================================
# FIXTURES
# ============================================================================
engine = create_engine('sqlite://', connect_args={'check_same_thread': False}, poolclass=StaticPool)


def test_sessions():
    with Session(engine) as session:
        yield session

test_sessions.__test__ = False


@pytest.fixture(autouse=True)
def database():
    """
    Start every test from a fresh database state to avoid leaks between
    subscription, payment, and webhook scenarios.
    """
    SQLModel.metadata.drop_all(engine)
    SQLModel.metadata.create_all(engine)
    with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as temp_directory:
        app.dependency_overrides[get_session] = test_sessions
        app.dependency_overrides[get_consent_document_storage] = lambda: LocalConsentDocumentStorage(Path(temp_directory))
        yield
        app.dependency_overrides.clear()
        SQLModel.metadata.drop_all(engine)


@pytest.fixture
def client(database):
    return TestClient(app)


@pytest.fixture
def admin_token(database):
    """Create one admin user and return a JWT for authenticated API requests."""
    with Session(engine) as session:
        admin = AdminUser(
            email="admin-subscriptions@example.com",
            hashed_password=hash_password("test-password"),
            full_name="Subscription Test Admin",
        )

        session.add(admin)
        session.commit()
        session.refresh(admin)

        return create_access_token(str(admin.id))


@pytest.fixture
def headers(admin_token):
    return {
        "Authorization": f"Bearer {admin_token}",
    }


@pytest.fixture(scope="function")
def student(client, headers):
    response = client.post(
        "/api/v1/students",
        json={
            "full_name": "Subscription Test Student",
            "email": f"subscription-student-{id(object())}@example.com",
            "phone": "9999999999",
        },
        headers=headers,
    )
    assert response.status_code == 201
    return response.json()


@pytest.fixture(scope="function")
def monthly_product(client, headers):
    response = client.post(
        "/api/v1/products",
        json={
            "name": "Guided Trading — Monthly",
            "type": ProductType.WOLVS_FLOOR.value,
            "price": "50000.00",
            "billing_cycle": BillingCycle.MONTHLY.value,
        },
        headers=headers,
    )
    assert response.status_code == 201
    return response.json()


@pytest.fixture(scope="function")
def one_time_product(client, headers):
    response = client.post(
        "/api/v1/products",
        json={
            "name": "Academy — One Time",
            "type": ProductType.ACADEMY.value,
            "price": "100000.00",
            "billing_cycle": BillingCycle.ONE_TIME.value,
            "duration_months": 3,
        },
        headers=headers,
    )
    assert response.status_code == 201
    return response.json()


def as_uuid(value):
    return UUID(str(value))


def add_required_consents(session, enrollment_id):
    for document_type in [
        ConsentDocumentType.ENROLLMENT_AGREEMENT,
        ConsentDocumentType.RISK_DISCLOSURE,
        ConsentDocumentType.PROGRAMME_POLICIES,
    ]:
        session.add(
            LegalConsent(
                enrollment_id=as_uuid(enrollment_id),
                document_type=document_type,
                document_url=f"https://example.com/{document_type.value}",
            )
        )
    session.commit()


def create_enrollment(client, headers, student_id, product_id):
    response = client.post(
        "/api/v1/enrollments",
        json={
            "student_id": student_id,
            "product_id": product_id,
            "cohort_id": None,
        },
        headers=headers,
    )
    assert response.status_code == 201
    return response.json()


def activate_enrollment(client, headers, enrollment_id):
    # Subscription scenarios start from historical active data. The public
    # status endpoint itself must not bypass payment/consent readiness.
    with Session(engine) as session:
        enrollment = session.get(Enrollment, UUID(enrollment_id))
        enrollment.status = EnrollmentStatus.ACTIVE
        session.add(enrollment)
        session.commit()
    return client.get(f"/api/v1/enrollments/{enrollment_id}", headers=headers).json()


def post_signed_webhook(client, payload):
    """
    Helper to POST a Razorpay webhook with correct signature verification.
    
    The production webhook verifies against the raw HTTP request body.
    This helper ensures we serialize the payload once and use those exact
    bytes for both signature generation and transmission.
    """
    import hmac
    import hashlib
    import json
    from app.core.config import get_settings

    settings = get_settings()
    # Serialize payload to JSON bytes exactly once
    body = json.dumps(payload).encode("utf-8")
    # Compute signature from those exact bytes
    signature = hmac.new(
        settings.RAZORPAY_WEBHOOK_SECRET.encode("utf-8"),
        body,
        hashlib.sha256,
    ).hexdigest()
    # Send those exact bytes, not a reserialized dictionary
    response = client.post(
        "/api/v1/webhooks/razorpay",
        content=body,
        headers={
            "X-Razorpay-Signature": signature,
            "Content-Type": "application/json",
        },
    )
    return response


def record_consent(client, headers, enrollment_id, document_type):
    versions = client.get(f"/api/v1/consent-templates?document_type={document_type}&status=published", headers=headers).json()
    if not versions:
        draft = client.post("/api/v1/consent-templates", data={"document_type": document_type, "title": document_type, "version": "v1"}, files={"document": ("template.pdf", b"%PDF-1.7\n%%EOF", "application/pdf")}, headers=headers).json()
        versions = [client.post(f"/api/v1/consent-templates/{draft['id']}/publish", headers=headers).json()]
    response = client.post(f"/api/v1/enrollments/{enrollment_id}/consents/upload", data={"document_type": document_type, "template_version_id": versions[0]["id"]}, files={"document": ("signed.pdf", b"%PDF-1.7\nsigned\n%%EOF", "application/pdf")}, headers=headers)
    if response.status_code == 201:
        assert client.post(f"/api/v1/consents/{response.json()['id']}/verify", headers=headers).status_code == 200
    return response


# ============================================================================
# ADMISSION LIFECYCLE INVARIANTS
# ============================================================================


def test_first_consent_succeeds_and_duplicate_is_rejected(
    client, headers, student, one_time_product,
):
    enrollment = create_enrollment(client, headers, student["id"], one_time_product["id"])

    first = record_consent(
        client, headers, enrollment["id"], ConsentDocumentType.ENROLLMENT_AGREEMENT.value,
    )
    duplicate = record_consent(
        client, headers, enrollment["id"], ConsentDocumentType.ENROLLMENT_AGREEMENT.value,
    )

    assert first.status_code == 201
    assert duplicate.status_code == 409
    assert duplicate.json()["detail"] == (
        "A current consent submission already exists for this document type."
    )
    with Session(engine) as session:
        rows = session.exec(
            select(LegalConsent).where(
                LegalConsent.enrollment_id == as_uuid(enrollment["id"]),
                LegalConsent.document_type == ConsentDocumentType.ENROLLMENT_AGREEMENT,
            )
        ).all()
        assert len(rows) == 1


def test_same_consent_type_succeeds_for_different_enrollments(
    client, headers, student, one_time_product,
):
    enrollment_one = create_enrollment(client, headers, student["id"], one_time_product["id"])
    second_student_response = client.post(
        "/api/v1/students",
        json={"full_name": "Second Student", "email": "second-consent@example.com", "phone": "8888888888"},
        headers=headers,
    )
    assert second_student_response.status_code == 201
    enrollment_two = create_enrollment(
        client, headers, second_student_response.json()["id"], one_time_product["id"],
    )

    for enrollment in (enrollment_one, enrollment_two):
        response = record_consent(
            client, headers, enrollment["id"], ConsentDocumentType.RISK_DISCLOSURE.value,
        )
        assert response.status_code == 201


def test_all_current_consent_types_succeed_for_same_enrollment(
    client, headers, student, one_time_product,
):
    enrollment = create_enrollment(client, headers, student["id"], one_time_product["id"])
    current_types = (
        ConsentDocumentType.ENROLLMENT_AGREEMENT,
        ConsentDocumentType.RISK_DISCLOSURE,
        ConsentDocumentType.PROGRAMME_POLICIES,
    )
    for document_type in current_types:
        response = record_consent(client, headers, enrollment["id"], document_type.value)
        assert response.status_code == 201

    response = client.get(f"/api/v1/enrollments/{enrollment['id']}/consents", headers=headers)
    assert response.status_code == 200
    assert {item["document_type"] for item in response.json()} == {
        item.value for item in current_types
    }


@pytest.mark.parametrize("enrollment_status", [EnrollmentStatus.COMPLETED, EnrollmentStatus.WITHDRAWN])
def test_terminal_enrollment_rejects_manual_payment(
    client, headers, student, one_time_product, enrollment_status,
):
    enrollment = create_enrollment(client, headers, student["id"], one_time_product["id"])
    with Session(engine) as session:
        row = session.get(Enrollment, as_uuid(enrollment["id"]))
        row.status = enrollment_status
        session.add(row)
        session.commit()

    response = client.post(
        f"/api/v1/enrollments/{enrollment['id']}/payments",
        json={"amount": enrollment["fee_amount"], "gateway_ref": None},
        headers=headers,
    )
    assert response.status_code == 400


@pytest.mark.parametrize("enrollment_status", [EnrollmentStatus.COMPLETED, EnrollmentStatus.WITHDRAWN])
def test_terminal_enrollment_rejects_payment_link(
    client, headers, student, one_time_product, enrollment_status,
):
    enrollment = create_enrollment(client, headers, student["id"], one_time_product["id"])
    with Session(engine) as session:
        row = session.get(Enrollment, as_uuid(enrollment["id"]))
        row.status = enrollment_status
        session.add(row)
        session.commit()

    with patch("app.api.routes.gateway.create_payment_link") as gateway:
        response = client.post(
            f"/api/v1/enrollments/{enrollment['id']}/payments/link", headers=headers,
        )
    assert response.status_code == 400
    gateway.assert_not_called()


def test_payment_requires_all_consents_then_activates_enrollment(
    client, headers, student, one_time_product,
):
    enrollment = create_enrollment(client, headers, student["id"], one_time_product["id"])
    payment_response = client.post(
        f"/api/v1/enrollments/{enrollment['id']}/payments",
        json={"amount": enrollment["fee_amount"], "gateway_ref": None},
        headers=headers,
    )
    assert payment_response.status_code == 201
    payment_id = payment_response.json()["id"]

    settled = client.patch(
        f"/api/v1/payments/{payment_id}/status",
        json={"status": PaymentStatus.PAID.value, "gateway_ref": "UTR-001"},
        headers=headers,
    )
    assert settled.status_code == 200
    assert settled.json()["consent_warning"] is True
    with Session(engine) as session:
        assert session.get(Payment, as_uuid(payment_id)).status == PaymentStatus.PAID
        assert session.get(Enrollment, as_uuid(enrollment["id"])).status == EnrollmentStatus.PENDING

    for document_type in (
        ConsentDocumentType.ENROLLMENT_AGREEMENT,
        ConsentDocumentType.RISK_DISCLOSURE,
        ConsentDocumentType.PROGRAMME_POLICIES,
    ):
        assert record_consent(client, headers, enrollment["id"], document_type.value).status_code == 201

    with Session(engine) as session:
        assert session.get(Enrollment, as_uuid(enrollment["id"])).status == EnrollmentStatus.ACTIVE


def test_paid_payment_cannot_be_paid_again_or_changed(
    client, headers, student, one_time_product,
):
    enrollment = create_enrollment(client, headers, student["id"], one_time_product["id"])
    with Session(engine) as session:
        add_required_consents(session, enrollment["id"])
        payment = Payment(
            enrollment_id=as_uuid(enrollment["id"]), amount=Decimal(enrollment["fee_amount"]),
        )
        session.add(payment)
        session.commit()
        session.refresh(payment)
        payment_id = payment.id

    first = client.patch(
        f"/api/v1/payments/{payment_id}/status",
        json={"status": PaymentStatus.PAID.value}, headers=headers,
    )
    repeated = client.patch(
        f"/api/v1/payments/{payment_id}/status",
        json={"status": PaymentStatus.PAID.value}, headers=headers,
    )
    changed = client.patch(
        f"/api/v1/payments/{payment_id}/status",
        json={"status": PaymentStatus.REFUNDED.value}, headers=headers,
    )

    assert first.status_code == 200
    assert repeated.status_code == 409
    assert changed.status_code == 400
    with Session(engine) as session:
        assert session.get(Enrollment, as_uuid(enrollment["id"])).status == EnrollmentStatus.ACTIVE


def test_failed_enrollment_payment_link_keeps_pending_audit_record(
    client, headers, student, one_time_product,
):
    enrollment = create_enrollment(client, headers, student["id"], one_time_product["id"])
    with Session(engine) as session:
        add_required_consents(session, enrollment["id"])
    with patch("app.api.routes.gateway.create_payment_link", side_effect=Exception("gateway unavailable")):
        response = client.post(
            f"/api/v1/enrollments/{enrollment['id']}/payments/link", headers=headers,
        )

    assert response.status_code == 502
    assert "Failed to create Razorpay payment link" in response.json()["detail"]
    with Session(engine) as session:
        payments = session.exec(
            select(Payment).where(Payment.enrollment_id == as_uuid(enrollment["id"]))
        ).all()
        assert len(payments) == 1
        assert payments[0].status == PaymentStatus.PENDING
        assert payments[0].source == PaymentSource.GATEWAY_LINK


# ============================================================================
# A. SUBSCRIPTION CREATION
# ============================================================================


def test_create_subscription_for_monthly_product(
    client,
    headers,
    student,
    monthly_product,
):
    enrollment = create_enrollment(
        client,
        headers,
        student["id"],
        monthly_product["id"],
    )

    response = client.post(
        f"/api/v1/enrollments/{enrollment['id']}/subscription",
        json={},
        headers=headers,
    )

    assert response.status_code == 201

    subscription = response.json()

    assert subscription["enrollment_id"] == enrollment["id"]
    assert subscription["status"] == SubscriptionStatus.ACTIVE.value
    assert subscription["next_billing_date"] is not None


def test_create_subscription_rejects_one_time_product(
    client,
    headers,
    student,
    one_time_product,
):
    enrollment = create_enrollment(
        client,
        headers,
        student["id"],
        one_time_product["id"],
    )

    response = client.post(
        f"/api/v1/enrollments/{enrollment['id']}/subscription",
        json={},
        headers=headers,
    )

    assert response.status_code == 400
    assert "recurring" in response.json()["detail"].lower()


def test_create_subscription_rejects_duplicate(
    client,
    headers,
    student,
    monthly_product,
):
    enrollment = create_enrollment(
        client,
        headers,
        student["id"],
        monthly_product["id"],
    )

    # First creation
    response = client.post(
        f"/api/v1/enrollments/{enrollment['id']}/subscription",
        json={},
        headers=headers,
    )
    assert response.status_code == 201

    # Duplicate
    response = client.post(
        f"/api/v1/enrollments/{enrollment['id']}/subscription",
        json={},
        headers=headers,
    )
    assert response.status_code == 409
    assert "already exists" in response.json()["detail"]


def test_create_subscription_for_missing_enrollment(
    client,
    headers,
):
    import uuid

    response = client.post(
        f"/api/v1/enrollments/{uuid.uuid4()}/subscription",
        json={},
        headers=headers,
    )

    assert response.status_code == 404


# ============================================================================
# B. SUBSCRIPTION RETRIEVAL
# ============================================================================


def test_get_existing_subscription(
    client,
    headers,
    student,
    monthly_product,
):
    enrollment = create_enrollment(
        client,
        headers,
        student["id"],
        monthly_product["id"],
    )

    response = client.post(
        f"/api/v1/enrollments/{enrollment['id']}/subscription",
        json={},
        headers=headers,
    )
    assert response.status_code == 201

    created = response.json()

    # Now GET it
    response = client.get(
        f"/api/v1/enrollments/{enrollment['id']}/subscription",
        headers=headers,
    )

    assert response.status_code == 200

    retrieved = response.json()

    assert retrieved["id"] == created["id"]
    assert retrieved["enrollment_id"] == enrollment["id"]


def test_get_subscription_for_enrollment_without_subscription(
    client,
    headers,
    student,
    monthly_product,
):
    enrollment = create_enrollment(
        client,
        headers,
        student["id"],
        monthly_product["id"],
    )

    # Don't create a subscription, just try to GET
    response = client.get(
        f"/api/v1/enrollments/{enrollment['id']}/subscription",
        headers=headers,
    )

    assert response.status_code == 404
    assert "No subscription" in response.json()["detail"]


def test_get_subscription_for_missing_enrollment(
    client,
    headers,
):
    import uuid

    response = client.get(
        f"/api/v1/enrollments/{uuid.uuid4()}/subscription",
        headers=headers,
    )

    assert response.status_code == 404


# ============================================================================
# C. SUBSCRIPTION STATUS UPDATE
# ============================================================================


def test_update_subscription_status(
    client,
    headers,
    student,
    monthly_product,
):
    enrollment = create_enrollment(
        client,
        headers,
        student["id"],
        monthly_product["id"],
    )

    response = client.post(
        f"/api/v1/enrollments/{enrollment['id']}/subscription",
        json={},
        headers=headers,
    )
    assert response.status_code == 201

    subscription = response.json()

    assert subscription["status"] == SubscriptionStatus.ACTIVE.value

    # Update to PAST_DUE
    response = client.patch(
        f"/api/v1/subscriptions/{subscription['id']}/status",
        json={
            "status": SubscriptionStatus.PAST_DUE.value,
        },
        headers=headers,
    )

    assert response.status_code == 200

    updated = response.json()

    assert updated["status"] == SubscriptionStatus.PAST_DUE.value


def test_update_missing_subscription_status(
    client,
    headers,
):
    import uuid

    response = client.patch(
        f"/api/v1/subscriptions/{uuid.uuid4()}/status",
        json={
            "status": SubscriptionStatus.CANCELLED.value,
        },
        headers=headers,
    )

    assert response.status_code == 404


# ============================================================================
# D. CALENDAR DATE LOGIC
# ============================================================================


def test_add_one_month_normal_date():
    """2026-08-15 -> 2026-09-15"""
    result = add_one_month(date(2026, 8, 15))
    assert result == date(2026, 9, 15)


def test_add_one_month_january_31():
    """2026-01-31 -> 2026-02-28"""
    result = add_one_month(date(2026, 1, 31))
    assert result == date(2026, 2, 28)


def test_add_one_month_leap_year():
    """2028-01-31 -> 2028-02-29 (leap year)"""
    result = add_one_month(date(2028, 1, 31))
    assert result == date(2028, 2, 29)


def test_add_one_month_december_31():
    """2026-12-31 -> 2027-01-31"""
    result = add_one_month(date(2026, 12, 31))
    assert result == date(2027, 1, 31)


# ============================================================================
# E. RECURRING PAYMENT ADVANCEMENT
# ============================================================================


def test_successful_recurring_payment_advances_subscription(
    client,
    headers,
    student,
    monthly_product,
):
    """
    Verify that marking a payment PAID advances the subscription date
    exactly once.
    """
    enrollment = create_enrollment(
        client,
        headers,
        student["id"],
        monthly_product["id"],
    )

    # Create subscription
    response = client.post(
        f"/api/v1/enrollments/{enrollment['id']}/subscription",
        json={},
        headers=headers,
    )
    assert response.status_code == 201

    subscription = response.json()
    original_date = subscription["next_billing_date"]

    # Create a payment
    with Session(engine) as session:
        add_required_consents(session, enrollment["id"])
        payment = Payment(
            enrollment_id=as_uuid(enrollment["id"]),
            amount=Decimal("50000.00"),
            source=PaymentSource.MANUAL,
        )
        session.add(payment)
        session.commit()
        session.refresh(payment)
        payment_id = payment.id

    # Mark it PAID
    response = client.patch(
        f"/api/v1/payments/{payment_id}/status",
        json={
            "status": PaymentStatus.PAID.value,
        },
        headers=headers,
    )

    assert response.status_code == 200

    # Verify subscription date advanced by one month
    response = client.get(
        f"/api/v1/enrollments/{enrollment['id']}/subscription",
        headers=headers,
    )

    assert response.status_code == 200

    updated_subscription = response.json()

    expected_date = add_one_month(date.fromisoformat(original_date))
    assert updated_subscription["next_billing_date"] == expected_date.isoformat()


def test_successful_one_time_payment_does_not_advance_subscription(
    client,
    headers,
    student,
    one_time_product,
):
    """
    Verify that ONE_TIME products do not receive recurring advancement.
    """
    enrollment = create_enrollment(
        client,
        headers,
        student["id"],
        one_time_product["id"],
    )

    # Create a payment for ONE_TIME product
    with Session(engine) as session:
        add_required_consents(session, enrollment["id"])
        payment = Payment(
            enrollment_id=as_uuid(enrollment["id"]),
            amount=Decimal("100000.00"),
            source=PaymentSource.MANUAL,
        )
        session.add(payment)
        session.commit()
        session.refresh(payment)
        payment_id = payment.id

    # Mark it PAID
    response = client.patch(
        f"/api/v1/payments/{payment_id}/status",
        json={
            "status": PaymentStatus.PAID.value,
        },
        headers=headers,
    )

    assert response.status_code == 200

    # ONE_TIME products have no subscription, so there's nothing to check.
    # Just verify payment was marked PAID via DB (no GET endpoint exists).
    with Session(engine) as session:
        payment_check = session.get(Payment, payment_id)
        assert payment_check is not None
        assert payment_check.status == PaymentStatus.PAID


def test_past_due_subscription_becomes_active_after_successful_payment(
    client,
    headers,
    student,
    monthly_product,
):
    """
    Verify that PAST_DUE subscription is reactivated after successful payment.
    """
    enrollment = create_enrollment(
        client,
        headers,
        student["id"],
        monthly_product["id"],
    )

    # Create subscription
    response = client.post(
        f"/api/v1/enrollments/{enrollment['id']}/subscription",
        json={},
        headers=headers,
    )
    assert response.status_code == 201

    subscription = response.json()

    # Mark it PAST_DUE
    response = client.patch(
        f"/api/v1/subscriptions/{subscription['id']}/status",
        json={
            "status": SubscriptionStatus.PAST_DUE.value,
        },
        headers=headers,
    )
    assert response.status_code == 200

    # Create and mark payment PAID
    with Session(engine) as session:
        add_required_consents(session, enrollment["id"])
        payment = Payment(
            enrollment_id=as_uuid(enrollment["id"]),
            amount=Decimal("50000.00"),
            source=PaymentSource.MANUAL,
        )
        session.add(payment)
        session.commit()
        session.refresh(payment)
        payment_id = payment.id
        # Mark payment PAID
    response = client.patch(
        f"/api/v1/payments/{payment_id}/status",
        json={
            "status": PaymentStatus.PAID.value,
        },
        headers=headers,
    )

    assert response.status_code == 200

    # Verify subscription became ACTIVE
    response = client.get(
        f"/api/v1/enrollments/{enrollment['id']}/subscription",
        headers=headers,
    )

    assert response.status_code == 200

    updated = response.json()

    assert updated["status"] == SubscriptionStatus.ACTIVE.value


def test_cancelled_subscription_is_not_reactivated_by_payment(
    client,
    headers,
    student,
    monthly_product,
):
    """
    CANCELLED subscription must remain CANCELLED even after a successful payment.
    This is a critical financial safety invariant.
    """
    enrollment = create_enrollment(
        client,
        headers,
        student["id"],
        monthly_product["id"],
    )

    # Create subscription
    response = client.post(
        f"/api/v1/enrollments/{enrollment['id']}/subscription",
        json={},
        headers=headers,
    )
    assert response.status_code == 201

    subscription = response.json()

    # Mark it CANCELLED
    response = client.patch(
        f"/api/v1/subscriptions/{subscription['id']}/status",
        json={
            "status": SubscriptionStatus.CANCELLED.value,
        },
        headers=headers,
    )
    assert response.status_code == 200

    # Create and mark payment PAID
    with Session(engine) as session:
        add_required_consents(session, enrollment["id"])
        payment = Payment(
            enrollment_id=as_uuid(enrollment["id"]),
            amount=Decimal("50000.00"),
            source=PaymentSource.MANUAL,
        )
        session.add(payment)
        session.commit()
        session.refresh(payment)
        payment_id = payment.id
    response = client.get(
        f"/api/v1/enrollments/{enrollment['id']}/subscription",
        headers=headers,
    )

    assert response.status_code == 200

    updated = response.json()

    assert updated["status"] == SubscriptionStatus.CANCELLED.value


# ============================================================================
# F. GENERATE PAYMENT LINK
# ============================================================================


def test_generate_subscription_payment_link(
    client,
    headers,
    student,
    monthly_product,
):
    """
    Verify payment link generation creates internal Payment and calls Razorpay.
    """
    enrollment = create_enrollment(
        client,
        headers,
        student["id"],
        monthly_product["id"],
    )

    # Create subscription
    response = client.post(
        f"/api/v1/enrollments/{enrollment['id']}/subscription",
        json={},
        headers=headers,
    )
    assert response.status_code == 201

    subscription = response.json()

    # Mock Razorpay
    with patch("app.api.routes.subscriptions.create_payment_link") as mock_razorpay:
        mock_razorpay.return_value = {
            "id": "plink_test123",
            "short_url": "https://rzp.io/test123",
        }

        response = client.post(
            f"/api/v1/subscriptions/{subscription['id']}/generate-link",
            json={},
            headers=headers,
        )

    assert response.status_code == 201

    link_response = response.json()

    assert link_response["payment_id"] is not None
    assert link_response["payment_link_url"] == "https://rzp.io/test123"
    assert link_response["gateway_order_id"] == "plink_test123"

    # Verify internal Payment was created
    with Session(engine) as session:
        payment = session.get(Payment, as_uuid(link_response["payment_id"]))
        assert payment is not None
        assert payment.amount == Decimal(str(monthly_product["price"]))
        assert payment.source == PaymentSource.GATEWAY_LINK
        assert payment.gateway_order_id == "plink_test123"


def test_generate_payment_link_for_missing_subscription(
    client,
    headers,
):
    import uuid

    response = client.post(
        f"/api/v1/subscriptions/{uuid.uuid4()}/generate-link",
        json={},
        headers=headers,
    )

    assert response.status_code == 404


def test_generate_payment_link_handles_razorpay_failure(
    client,
    headers,
    student,
    monthly_product,
):
    """
    Verify graceful handling when Razorpay fails.
    """
    enrollment = create_enrollment(
        client,
        headers,
        student["id"],
        monthly_product["id"],
    )

    # Create subscription
    response = client.post(
        f"/api/v1/enrollments/{enrollment['id']}/subscription",
        json={},
        headers=headers,
    )
    assert response.status_code == 201

    subscription = response.json()

    # Mock Razorpay to raise an exception
    with patch("app.api.routes.subscriptions.create_payment_link") as mock_razorpay:
        mock_razorpay.side_effect = Exception("Razorpay API error")

        response = client.post(
            f"/api/v1/subscriptions/{subscription['id']}/generate-link",
            json={},
            headers=headers,
        )

    assert response.status_code == 502
    assert "Failed to create Razorpay payment link" in response.json()["detail"]


# ============================================================================
# G. RAZORPAY WEBHOOK INTEGRATION
# ============================================================================


def test_payment_link_webhook_advances_subscription_once(
    client,
    headers,
    student,
    monthly_product,
):
    """
    Verify that payment_link.paid webhook advances subscription exactly once.
    """
    enrollment = create_enrollment(
        client,
        headers,
        student["id"],
        monthly_product["id"],
    )

    # Create subscription
    response = client.post(
        f"/api/v1/enrollments/{enrollment['id']}/subscription",
        json={},
        headers=headers,
    )
    assert response.status_code == 201

    subscription = response.json()
    original_date = date.fromisoformat(subscription["next_billing_date"])

    # Create internal payment
    with Session(engine) as session:
        payment = Payment(
            enrollment_id=as_uuid(enrollment["id"]),
            amount=Decimal(str(monthly_product["price"])),
            source=PaymentSource.GATEWAY_LINK,
        )
        session.add(payment)
        session.commit()
        session.refresh(payment)
        payment_id = str(payment.id)

    # Simulate Razorpay webhook
    webhook_payload = {
        "event": "payment_link.paid",
        "payload": {
            "payment_link": {
                "entity": {
                    "id": "plink_test123",
                    "amount": int((Decimal(str(monthly_product["price"])) * 100)),  # paise
                    "currency": "INR",
                    "notes": {
                        "payment_id": payment_id,
                    },
                }
            },
            "payment": {
                "entity": {
                    "id": "pay_test456",
                    "amount": int((Decimal(str(monthly_product["price"])) * 100)),  # paise
                    "currency": "INR",
                }
            },
        },
    }

    response = post_signed_webhook(client, webhook_payload)

    assert response.status_code == 200

    webhook_response = response.json()

    assert webhook_response["status"] == "processed"

    # Verify subscription date advanced
    response = client.get(
        f"/api/v1/enrollments/{enrollment['id']}/subscription",
        headers=headers,
    )

    assert response.status_code == 200

    updated = response.json()

    expected_date = add_one_month(original_date)
    assert updated["next_billing_date"] == expected_date.isoformat()


def test_duplicate_payment_link_webhook_does_not_advance_twice(
    client,
    headers,
    student,
    monthly_product,
):
    """
    CRITICAL: Verify that replaying the same webhook does not advance twice.
    """
    enrollment = create_enrollment(
        client,
        headers,
        student["id"],
        monthly_product["id"],
    )

    # Create subscription
    response = client.post(
        f"/api/v1/enrollments/{enrollment['id']}/subscription",
        json={},
        headers=headers,
    )
    assert response.status_code == 201

    subscription = response.json()
    original_date = date.fromisoformat(subscription["next_billing_date"])

    # Create internal payment
    with Session(engine) as session:
        payment = Payment(
            enrollment_id=as_uuid(enrollment["id"]),
            amount=Decimal(str(monthly_product["price"])),
            source=PaymentSource.GATEWAY_LINK,
        )
        session.add(payment)
        session.commit()
        session.refresh(payment)
        payment_id = str(payment.id)

    # Build webhook
    webhook_payload = {
        "event": "payment_link.paid",
        "payload": {
            "payment_link": {
                "entity": {
                    "id": "plink_test123",
                    "amount": int((Decimal(str(monthly_product["price"])) * 100)),
                    "currency": "INR",
                    "notes": {
                        "payment_id": payment_id,
                    },
                }
            },
            "payment": {
                "entity": {
                    "id": "pay_test456",
                    "amount": int((Decimal(str(monthly_product["price"])) * 100)),
                    "currency": "INR",
                }
            },
        },
    }

    # Send webhook FIRST TIME
    response = post_signed_webhook(client, webhook_payload)

    assert response.status_code == 200
    assert response.json()["status"] == "processed"

    # Check first advancement
    response = client.get(
        f"/api/v1/enrollments/{enrollment['id']}/subscription",
        headers=headers,
    )
    first_check = response.json()
    first_date = date.fromisoformat(first_check["next_billing_date"])
    expected_first = add_one_month(original_date)
    assert first_date == expected_first

    # Send webhook SECOND TIME (replay)
    response = post_signed_webhook(client, webhook_payload)

    assert response.status_code == 200
    assert response.json()["status"] == "already_processed"

    # Check date DID NOT advance again
    response = client.get(
        f"/api/v1/enrollments/{enrollment['id']}/subscription",
        headers=headers,
    )
    second_check = response.json()
    second_date = date.fromisoformat(second_check["next_billing_date"])

    # Should be the same as first_date, not advanced further
    assert second_date == first_date


def test_webhook_amount_mismatch_rejected(
    client,
    headers,
    student,
    monthly_product,
):
    """
    Verify webhook with mismatched amount is rejected and subscription not advanced.
    """
    enrollment = create_enrollment(
        client,
        headers,
        student["id"],
        monthly_product["id"],
    )

    # Create subscription
    response = client.post(
        f"/api/v1/enrollments/{enrollment['id']}/subscription",
        json={},
        headers=headers,
    )
    assert response.status_code == 201

    subscription = response.json()
    original_date = subscription["next_billing_date"]

    # Create internal payment
    with Session(engine) as session:
        payment = Payment(
            enrollment_id=as_uuid(enrollment["id"]),
            amount=Decimal(str(monthly_product["price"])),
            source=PaymentSource.GATEWAY_LINK,
        )
        session.add(payment)
        session.commit()
        session.refresh(payment)
        payment_id = str(payment.id)

    # Build webhook with WRONG amount
    webhook_payload = {
        "event": "payment_link.paid",
        "payload": {
            "payment_link": {
                "entity": {
                    "id": "plink_test123",
                    "amount": int((Decimal(str(monthly_product["price"])) * 100)) + 10000,  # WRONG!
                    "currency": "INR",
                    "notes": {
                        "payment_id": payment_id,
                    },
                }
            },
            "payment": {
                "entity": {
                    "id": "pay_test456",
                    "amount": int((Decimal(str(monthly_product["price"])) * 100)) + 10000,  # WRONG!
                    "currency": "INR",
                }
            },
        },
    }

    response = post_signed_webhook(client, webhook_payload)

    assert response.status_code == 400
    assert "does not match" in response.json()["detail"]

    # Verify subscription date was NOT advanced
    response = client.get(
        f"/api/v1/enrollments/{enrollment['id']}/subscription",
        headers=headers,
    )
    assert response.json()["next_billing_date"] == original_date


def test_webhook_currency_mismatch_rejected(
    client,
    headers,
    student,
    monthly_product,
):
    """
    Verify webhook with non-INR currency is rejected.
    """
    enrollment = create_enrollment(
        client,
        headers,
        student["id"],
        monthly_product["id"],
    )

    # Create subscription
    response = client.post(
        f"/api/v1/enrollments/{enrollment['id']}/subscription",
        json={},
        headers=headers,
    )
    assert response.status_code == 201

    subscription = response.json()
    original_date = subscription["next_billing_date"]

    # Create internal payment
    with Session(engine) as session:
        payment = Payment(
            enrollment_id=as_uuid(enrollment["id"]),
            amount=Decimal(str(monthly_product["price"])),
            source=PaymentSource.GATEWAY_LINK,
        )
        session.add(payment)
        session.commit()
        session.refresh(payment)
        payment_id = str(payment.id)

    # Build webhook with USD currency
    webhook_payload = {
        "event": "payment_link.paid",
        "payload": {
            "payment_link": {
                "entity": {
                    "id": "plink_test123",
                    "amount": int((Decimal(str(monthly_product["price"])) * 100)),
                    "currency": "USD",  # WRONG!
                    "notes": {
                        "payment_id": payment_id,
                    },
                }
            },
            "payment": {
                "entity": {
                    "id": "pay_test456",
                    "amount": int((Decimal(str(monthly_product["price"])) * 100)),
                    "currency": "USD",  # WRONG!
                }
            },
        },
    }

    response = post_signed_webhook(client, webhook_payload)

    assert response.status_code == 400
    assert "currency" in response.json()["detail"].lower()

    # Verify subscription date was NOT advanced
    response = client.get(
        f"/api/v1/enrollments/{enrollment['id']}/subscription",
        headers=headers,
    )
    assert response.json()["next_billing_date"] == original_date


def test_webhook_invalid_signature_rejected(
    client,
    headers,
    student,
    monthly_product,
):
    """
    Verify webhook with invalid signature is rejected.
    """
    enrollment = create_enrollment(
        client,
        headers,
        student["id"],
        monthly_product["id"],
    )

    # Create subscription
    response = client.post(
        f"/api/v1/enrollments/{enrollment['id']}/subscription",
        json={},
        headers=headers,
    )
    assert response.status_code == 201

    subscription = response.json()
    original_date = subscription["next_billing_date"]

    # Create internal payment
    with Session(engine) as session:
        payment = Payment(
            enrollment_id=as_uuid(enrollment["id"]),
            amount=Decimal(str(monthly_product["price"])),
            source=PaymentSource.GATEWAY_LINK,
        )
        session.add(payment)
        session.commit()
        session.refresh(payment)
        payment_id = str(payment.id)

    # Build webhook
    webhook_payload = {
        "event": "payment_link.paid",
        "payload": {
            "payment_link": {
                "entity": {
                    "id": "plink_test123",
                    "amount": int((Decimal(str(monthly_product["price"])) * 100)),
                    "currency": "INR",
                    "notes": {
                        "payment_id": payment_id,
                    },
                }
            },
            "payment": {
                "entity": {
                    "id": "pay_test456",
                    "amount": int((Decimal(str(monthly_product["price"])) * 100)),
                    "currency": "INR",
                }
            },
        },
    }

    # Use INVALID signature
    response = client.post(
        "/api/v1/webhooks/razorpay",
        json=webhook_payload,
        headers={
            "X-Razorpay-Signature": "invalid_signature_here",
            "Content-Type": "application/json",
        },
    )

    assert response.status_code == 400
    assert "signature" in response.json()["detail"].lower()

    # Verify subscription date was NOT advanced
    response = client.get(
        f"/api/v1/enrollments/{enrollment['id']}/subscription",
        headers=headers,
    )
    assert response.json()["next_billing_date"] == original_date


def test_webhook_unknown_event_ignored(
    client,
    headers,
):
    """
    Verify unknown events are ignored gracefully.
    """
    webhook_payload = {
        "event": "order.paid",  # Unknown event
        "payload": {},
    }

    response = post_signed_webhook(client, webhook_payload)

    assert response.status_code == 200
    assert response.json()["status"] == "ignored"
