import os

# ---------------------------------------------------------------------------
# Test environment must be configured BEFORE importing the application.
# ---------------------------------------------------------------------------

os.environ["DATABASE_URL"] = "sqlite:///./test_db.sqlite"
os.environ["JWT_SECRET_KEY"] = "testsecret"

import pytest
__test__ = False  # Historical pre-retirement specification; converted coverage is in test_legacy_archive.py.
from decimal import Decimal
from datetime import date
from uuid import UUID
from fastapi.testclient import TestClient
from sqlmodel import Session, SQLModel, create_engine
from sqlalchemy.pool import StaticPool

from app.core.deps import get_session
from app.core.security import create_access_token, hash_password
from app.main import app
from app.models import (
    Cohort,
    EvaluationAttempt,
    EvaluationCycle,
    EvaluationRetryPayment,
    Enrollment,
    Product,
    Reward,
    Student,
)
from app.models.enums import (
    BillingCycle,
    EnrollmentStatus,
    EvaluationPhase,
    EvaluationRetryPaymentStatus,
    EvaluationStatus,
    ProductType,
)
from tests.identity_helpers import admin_account


# ============================================================================
# FIXTURES
# ============================================================================
engine = create_engine('sqlite://', connect_args={'check_same_thread': False}, poolclass=StaticPool)


def isolated_sessions():
    with Session(engine) as session:
        yield session


@pytest.fixture(autouse=True)
def evaluation_date(monkeypatch):
    monkeypatch.setattr("app.services.evaluation_lifecycle.academy_today", lambda: date(2026, 4, 30))


@pytest.fixture(scope="module", autouse=True)
def database():
    """
    Create a clean SQLite database schema for this test module.

    The test suite is intentionally isolated from the real development
    PostgreSQL database.
    """
    SQLModel.metadata.drop_all(engine)
    SQLModel.metadata.create_all(engine)
    app.dependency_overrides[get_session] = isolated_sessions

    yield

    app.dependency_overrides.clear()
    SQLModel.metadata.drop_all(engine)


@pytest.fixture(scope="module")
def client():
    return TestClient(app)


@pytest.fixture(scope="module")
def admin_token():
    """
    Create one admin user and return a JWT for authenticated API requests.
    """
    with Session(engine) as session:
        admin = admin_account(
            email="admin-evaluations@example.com",
            hashed_password=hash_password("test-password"),
            full_name="Evaluation Test Admin",
        )

        session.add(admin)
        session.commit()
        session.refresh(admin)

        return create_access_token(str(admin.id))


@pytest.fixture(scope="module")
def headers(admin_token):
    return {
        "Authorization": f"Bearer {admin_token}",
    }


@pytest.fixture(scope="module")
def product(client, headers):
    response = client.post(
        "/api/v1/products",
        json={
            "name": "WOLVS Academy - Evaluation Test",
            "type": ProductType.ACADEMY.value,
            "price": "100000.00",
            "billing_cycle": BillingCycle.ONE_TIME.value,
            "duration_months": 3,
        },
        headers=headers,
    )

    assert response.status_code == 201, response.text

    return response.json()


def create_student(client, headers, email):
    response = client.post(
        "/api/v1/students",
        json={
            "full_name": "Evaluation Test Student",
            "email": email,
            "phone": "9999999999",
        },
        headers=headers,
    )

    assert response.status_code == 201, response.text

    return response.json()


def create_enrollment(client, headers, student_id, product_id):
    with Session(engine) as session:
        cohort = Cohort(name="Evaluation cohort", city="Ranchi", start_date=date(2026, 1, 31), end_date=date(2026, 4, 30))
        session.add(cohort)
        session.commit()
        cohort_id = str(cohort.id)
    response = client.post(
        "/api/v1/enrollments",
        json={
            "student_id": student_id,
            "product_id": product_id,
            "cohort_id": cohort_id,
        },
        headers=headers,
    )

    assert response.status_code == 201, response.text

    return response.json()


def activate_enrollment(client, headers, enrollment_id):
    # Historical evaluation tests need an already-active legacy enrollment;
    # production activation is now exclusively readiness-guarded.
    with Session(engine) as session:
        enrollment = session.get(Enrollment, UUID(enrollment_id))
        enrollment.status = EnrollmentStatus.ACTIVE
        session.add(enrollment)
        session.commit()
    return client.get(f"/api/v1/enrollments/{enrollment_id}", headers=headers).json()


def create_cycle(client, headers, enrollment_id, retry_of_cycle_id=None):
    # Phase/reward regression setup now purchases the first milestone explicitly.
    if retry_of_cycle_id is None:
        response = client.post(f"/api/v1/enrollments/{enrollment_id}/evaluation-opportunities/1/payment", headers=headers)
        if response.status_code == 201:
            client.patch(f"/api/v1/evaluation-payments/{response.json()['id']}/status", json={"status": "paid"}, headers=headers)
    return client.post(
        f"/api/v1/enrollments/{enrollment_id}/evaluation-cycles",
        json={
            "enrollment_id": enrollment_id,
            "retry_of_cycle_id": retry_of_cycle_id,
            "opportunity_number": 1 if retry_of_cycle_id is None else None,
        },
        headers=headers,
    )


def create_attempt(
    client,
    headers,
    cycle_id,
    phase,
    account_provider=None,
    account_size=None,
):
    return client.post(
        f"/api/v1/evaluation-cycles/{cycle_id}/evaluations",
        json={
            "phase": phase,
            "account_provider": account_provider,
            "account_size": account_size,
        },
        headers=headers,
    )


def update_attempt_status(
    client,
    headers,
    attempt_id,
    status,
    notes=None,
):
    return client.patch(
        f"/api/v1/evaluations/{attempt_id}/status",
        json={
            "status": status,
            "notes": notes,
        },
        headers=headers,
    )


# ============================================================================
# 1. FIRST EVALUATION CYCLE REQUIRES ACTIVE ENROLLMENT
# ============================================================================


def test_first_cycle_requires_active_enrollment(
    client,
    headers,
    product,
):
    student = create_student(
        client,
        headers,
        "pending-cycle@example.com",
    )

    enrollment = create_enrollment(
        client,
        headers,
        student["id"],
        product["id"],
    )

    assert enrollment["status"] == EnrollmentStatus.PENDING.value

    response = create_cycle(
        client,
        headers,
        enrollment["id"],
    )

    assert response.status_code == 400
    assert "ACTIVE" in response.json()["detail"]


# ============================================================================
# 2. HAPPY PATH
#    ACTIVE -> CYCLE -> PRE PASS -> FINAL PASS -> REWARD
# ============================================================================


def test_complete_evaluation_happy_path(
    client,
    headers,
    product,
):
    student = create_student(
        client,
        headers,
        "happy-path@example.com",
    )

    enrollment = create_enrollment(
        client,
        headers,
        student["id"],
        product["id"],
    )

    enrollment = activate_enrollment(
        client,
        headers,
        enrollment["id"],
    )

    assert enrollment["status"] == EnrollmentStatus.ACTIVE.value

    # ------------------------------------------------------------------
    # Create Cycle #1
    # ------------------------------------------------------------------

    response = create_cycle(
        client,
        headers,
        enrollment["id"],
    )

    assert response.status_code == 201, response.text

    cycle = response.json()

    assert cycle["cycle_number"] == 1
    assert cycle["enrollment_id"] == enrollment["id"]
    assert cycle["retry_of_cycle_id"] is None

    # ------------------------------------------------------------------
    # Create PRE
    # ------------------------------------------------------------------

    response = create_attempt(
        client,
        headers,
        cycle["id"],
        EvaluationPhase.WOLVS_PRE_EVALUATION.value,
        account_provider="test",
        account_size="10000",
    )

    assert response.status_code == 201, response.text

    pre = response.json()

    assert pre["evaluation_cycle_id"] == cycle["id"]
    assert pre["enrollment_id"] == enrollment["id"]
    assert pre["phase"] == EvaluationPhase.WOLVS_PRE_EVALUATION.value
    assert pre["status"] == EvaluationStatus.NOT_STARTED.value

    # ------------------------------------------------------------------
    # PRE -> PASSED
    # ------------------------------------------------------------------

    response = update_attempt_status(
        client,
        headers,
        pre["id"],
        EvaluationStatus.PASSED.value,
    )

    assert response.status_code == 200, response.text

    pre = response.json()

    assert pre["status"] == EvaluationStatus.PASSED.value
    assert pre["started_at"] is not None
    assert pre["ended_at"] is not None

    # ------------------------------------------------------------------
    # FINAL can now be created
    # ------------------------------------------------------------------

    response = create_attempt(
        client,
        headers,
        cycle["id"],
        EvaluationPhase.WOLVS_FINAL_EVALUATION.value,
    )

    assert response.status_code == 201, response.text

    final = response.json()

    assert final["evaluation_cycle_id"] == cycle["id"]
    assert final["enrollment_id"] == enrollment["id"]
    assert final["phase"] == EvaluationPhase.WOLVS_FINAL_EVALUATION.value

    # ------------------------------------------------------------------
    # FINAL -> PASSED
    # ------------------------------------------------------------------

    response = update_attempt_status(
        client,
        headers,
        final["id"],
        EvaluationStatus.PASSED.value,
    )

    assert response.status_code == 200, response.text

    final = response.json()

    assert final["status"] == EvaluationStatus.PASSED.value
    assert final["started_at"] is not None
    assert final["ended_at"] is not None

    # ------------------------------------------------------------------
    # Fully passed cycle cannot accept another attempt
    # ------------------------------------------------------------------

    response = create_attempt(
        client,
        headers,
        cycle["id"],
        EvaluationPhase.WOLVS_PRE_EVALUATION.value,
    )

    assert response.status_code == 400

    # ------------------------------------------------------------------
    # Reward creation
    # ------------------------------------------------------------------

    response = client.post(
        f"/api/v1/evaluation-cycles/{cycle['id']}/reward",
        json={
            "amount_retained_by_wolvstreet": "10000.00",
        },
        headers=headers,
    )

    assert response.status_code == 201, response.text

    reward = response.json()

    assert reward["evaluation_cycle_id"] == cycle["id"]
    assert Decimal(reward["amount_to_student"]) == Decimal("50000.00")
    assert Decimal(reward["amount_retained_by_wolvstreet"]) == Decimal("10000.00")

    # ------------------------------------------------------------------
    # Duplicate reward must fail
    # ------------------------------------------------------------------

    response = client.post(
        f"/api/v1/evaluation-cycles/{cycle['id']}/reward",
        json={
            "amount_retained_by_wolvstreet": "10000.00",
        },
        headers=headers,
    )

    assert response.status_code == 409


# ============================================================================
# 3. EVALUATION GATES
# ============================================================================


def test_evaluation_phase_gates(
    client,
    headers,
    product,
):
    student = create_student(
        client,
        headers,
        "phase-gates@example.com",
    )

    enrollment = create_enrollment(
        client,
        headers,
        student["id"],
        product["id"],
    )

    activate_enrollment(
        client,
        headers,
        enrollment["id"],
    )

    response = create_cycle(
        client,
        headers,
        enrollment["id"],
    )

    assert response.status_code == 201

    cycle = response.json()

    # ------------------------------------------------------------------
    # FINAL cannot be created before PRE
    # ------------------------------------------------------------------

    response = create_attempt(
        client,
        headers,
        cycle["id"],
        EvaluationPhase.WOLVS_FINAL_EVALUATION.value,
    )

    assert response.status_code == 400

    # ------------------------------------------------------------------
    # Create PRE
    # ------------------------------------------------------------------

    response = create_attempt(
        client,
        headers,
        cycle["id"],
        EvaluationPhase.WOLVS_PRE_EVALUATION.value,
    )

    assert response.status_code == 201

    pre = response.json()

    # ------------------------------------------------------------------
    # FINAL cannot start while PRE is NOT_STARTED
    # ------------------------------------------------------------------

    response = create_attempt(
        client,
        headers,
        cycle["id"],
        EvaluationPhase.WOLVS_FINAL_EVALUATION.value,
    )

    assert response.status_code == 400

    # ------------------------------------------------------------------
    # Duplicate PRE is rejected
    # ------------------------------------------------------------------

    response = create_attempt(
        client,
        headers,
        cycle["id"],
        EvaluationPhase.WOLVS_PRE_EVALUATION.value,
    )

    assert response.status_code == 409

    # ------------------------------------------------------------------
    # Reward cannot be created before both phases pass
    # ------------------------------------------------------------------

    response = client.post(
        f"/api/v1/evaluation-cycles/{cycle['id']}/reward",
        json={
            "amount_retained_by_wolvstreet": "10000.00",
        },
        headers=headers,
    )

    assert response.status_code == 400


# ============================================================================
# 4. FAILED CYCLE -> RETRY PAYMENT -> NEW CYCLE
# ============================================================================


def test_failed_cycle_retry_flow(
    client,
    headers,
    product,
):
    student = create_student(
        client,
        headers,
        "retry-flow@example.com",
    )

    enrollment = create_enrollment(
        client,
        headers,
        student["id"],
        product["id"],
    )

    activate_enrollment(
        client,
        headers,
        enrollment["id"],
    )

    # ------------------------------------------------------------------
    # Cycle #1
    # ------------------------------------------------------------------

    response = create_cycle(
        client,
        headers,
        enrollment["id"],
    )

    assert response.status_code == 201

    cycle1 = response.json()

    assert cycle1["cycle_number"] == 1

    # ------------------------------------------------------------------
    # PRE -> FAILED
    # ------------------------------------------------------------------

    response = create_attempt(
        client,
        headers,
        cycle1["id"],
        EvaluationPhase.WOLVS_PRE_EVALUATION.value,
    )

    assert response.status_code == 201

    pre = response.json()

    response = update_attempt_status(
        client,
        headers,
        pre["id"],
        EvaluationStatus.FAILED.value,
    )

    assert response.status_code == 200

    # ------------------------------------------------------------------
    # Failed cycle cannot accept another attempt
    # ------------------------------------------------------------------

    response = create_attempt(
        client,
        headers,
        cycle1["id"],
        EvaluationPhase.WOLVS_FINAL_EVALUATION.value,
    )

    assert response.status_code == 400

    # ------------------------------------------------------------------
    # Retry payment can now be created
    # ------------------------------------------------------------------

    response = client.post(
        f"/api/v1/evaluation-cycles/{cycle1['id']}/retry-payment",
        headers=headers,
    )

    assert response.status_code == 201, response.text

    retry_payment = response.json()

    assert retry_payment["enrollment_id"] == enrollment["id"]
    assert retry_payment["retry_of_cycle_id"] == cycle1["id"]
    assert Decimal(retry_payment["amount"]) == Decimal("15000.00")
    assert retry_payment["currency"] == "INR"
    assert retry_payment["status"] == (
        EvaluationRetryPaymentStatus.PENDING.value
    )

    # ------------------------------------------------------------------
    # Cannot create retry cycle before payment is PAID
    # ------------------------------------------------------------------

    response = create_cycle(
        client,
        headers,
        enrollment["id"],
        retry_of_cycle_id=cycle1["id"],
    )

    assert response.status_code == 402

    # ------------------------------------------------------------------
    # Mark retry payment PAID
    # ------------------------------------------------------------------

    response = client.patch(
        f"/api/v1/evaluation-retry-payments/{retry_payment['id']}/status",
        json={
            "status": EvaluationRetryPaymentStatus.PAID.value,
            "gateway_ref": "TEST-GATEWAY-REF",
        },
        headers=headers,
    )

    assert response.status_code == 200, response.text

    retry_payment = response.json()

    assert retry_payment["status"] == (
        EvaluationRetryPaymentStatus.PAID.value
    )
    assert retry_payment["paid_at"] is not None
    assert retry_payment["gateway_ref"] == "TEST-GATEWAY-REF"

    # ------------------------------------------------------------------
    # Create Cycle #2
    # ------------------------------------------------------------------

    response = create_cycle(
        client,
        headers,
        enrollment["id"],
        retry_of_cycle_id=cycle1["id"],
    )

    assert response.status_code == 201, response.text

    cycle2 = response.json()

    assert cycle2["cycle_number"] == 2
    assert cycle2["enrollment_id"] == enrollment["id"]
    assert cycle2["retry_of_cycle_id"] == cycle1["id"]

    # ------------------------------------------------------------------
    # Cycle #1 remains permanently closed
    # ------------------------------------------------------------------

    response = create_attempt(
        client,
        headers,
        cycle1["id"],
        EvaluationPhase.PRE_EVALUATION
        if hasattr(EvaluationPhase, "PRE_EVALUATION")
        else EvaluationPhase.WOLVS_PRE_EVALUATION.value,
    )

    assert response.status_code == 400

    # ------------------------------------------------------------------
    # Cycle #2 is independent and can start PRE
    # ------------------------------------------------------------------

    response = create_attempt(
        client,
        headers,
        cycle2["id"],
        EvaluationPhase.WOLVS_PRE_EVALUATION.value,
    )

    assert response.status_code == 201, response.text

    attempt2 = response.json()

    assert attempt2["evaluation_cycle_id"] == cycle2["id"]
    assert attempt2["enrollment_id"] == enrollment["id"]


# ============================================================================
# 5. RETRY PAYMENT PROTECTION
# ============================================================================


def test_retry_payment_cannot_be_duplicated_or_reversed(
    client,
    headers,
    product,
):
    student = create_student(
        client,
        headers,
        "retry-payment-protection@example.com",
    )

    enrollment = create_enrollment(
        client,
        headers,
        student["id"],
        product["id"],
    )

    activate_enrollment(
        client,
        headers,
        enrollment["id"],
    )

    response = create_cycle(
        client,
        headers,
        enrollment["id"],
    )

    assert response.status_code == 201

    cycle = response.json()

    response = create_attempt(
        client,
        headers,
        cycle["id"],
        EvaluationPhase.WOLVS_PRE_EVALUATION.value,
    )

    assert response.status_code == 201

    pre = response.json()

    response = update_attempt_status(
        client,
        headers,
        pre["id"],
        EvaluationStatus.FAILED.value,
    )

    assert response.status_code == 200

    # First retry payment succeeds.
    response = client.post(
        f"/api/v1/evaluation-cycles/{cycle['id']}/retry-payment",
        headers=headers,
    )

    assert response.status_code == 201

    retry_payment = response.json()

    # Duplicate retry payment is rejected.
    response = client.post(
        f"/api/v1/evaluation-cycles/{cycle['id']}/retry-payment",
        headers=headers,
    )

    assert response.status_code == 409

    # Mark PAID.
    response = client.patch(
        f"/api/v1/evaluation-retry-payments/{retry_payment['id']}/status",
        json={
            "status": EvaluationRetryPaymentStatus.PAID.value,
        },
        headers=headers,
    )

    assert response.status_code == 200

    # Paid retry payment cannot be changed back.
    response = client.patch(
        f"/api/v1/evaluation-retry-payments/{retry_payment['id']}/status",
        json={
            "status": EvaluationRetryPaymentStatus.PENDING.value,
        },
        headers=headers,
    )

    assert response.status_code == 400


# ============================================================================
# 6. COMPLETED ATTEMPT CANNOT BE REOPENED
# ============================================================================


def test_completed_attempt_cannot_be_reopened(
    client,
    headers,
    product,
):
    student = create_student(
        client,
        headers,
        "completed-attempt@example.com",
    )

    enrollment = create_enrollment(
        client,
        headers,
        student["id"],
        product["id"],
    )

    activate_enrollment(
        client,
        headers,
        enrollment["id"],
    )

    response = create_cycle(
        client,
        headers,
        enrollment["id"],
    )

    assert response.status_code == 201

    cycle = response.json()

    response = create_attempt(
        client,
        headers,
        cycle["id"],
        EvaluationPhase.WOLVS_PRE_EVALUATION.value,
    )

    assert response.status_code == 201

    attempt = response.json()

    response = update_attempt_status(
        client,
        headers,
        attempt["id"],
        EvaluationStatus.PASSED.value,
    )

    assert response.status_code == 200

    # PASSED -> IN_PROGRESS must be rejected.
    response = update_attempt_status(
        client,
        headers,
        attempt["id"],
        EvaluationStatus.IN_PROGRESS.value,
    )

    assert response.status_code == 400


# ============================================================================
# 7. FAILED ATTEMPT CANNOT BE REOPENED
# ============================================================================


def test_failed_attempt_cannot_be_reopened(
    client,
    headers,
    product,
):
    student = create_student(
        client,
        headers,
        "failed-attempt@example.com",
    )

    enrollment = create_enrollment(
        client,
        headers,
        student["id"],
        product["id"],
    )

    activate_enrollment(
        client,
        headers,
        enrollment["id"],
    )

    response = create_cycle(
        client,
        headers,
        enrollment["id"],
    )

    assert response.status_code == 201

    cycle = response.json()

    response = create_attempt(
        client,
        headers,
        cycle["id"],
        EvaluationPhase.WOLVS_PRE_EVALUATION.value,
    )

    assert response.status_code == 201

    attempt = response.json()

    response = update_attempt_status(
        client,
        headers,
        attempt["id"],
        EvaluationStatus.FAILED.value,
    )

    assert response.status_code == 200

    # FAILED -> IN_PROGRESS must be rejected.
    response = update_attempt_status(
        client,
        headers,
        attempt["id"],
        EvaluationStatus.IN_PROGRESS.value,
    )

    assert response.status_code == 400

    # FAILED -> PASSED must be rejected.
    response = update_attempt_status(
        client,
        headers,
        attempt["id"],
        EvaluationStatus.PASSED.value,
    )

    assert response.status_code == 400


# ============================================================================
# 8. DUPLICATE FINAL PHASE REJECTION
# ============================================================================


def test_duplicate_final_phase_rejection(
    client,
    headers,
    product,
):
    student = create_student(
        client,
        headers,
        "duplicate-final@example.com",
    )

    enrollment = create_enrollment(
        client,
        headers,
        student["id"],
        product["id"],
    )

    activate_enrollment(
        client,
        headers,
        enrollment["id"],
    )

    response = create_cycle(
        client,
        headers,
        enrollment["id"],
    )

    assert response.status_code == 201

    cycle = response.json()

    # Create PRE
    response = create_attempt(
        client,
        headers,
        cycle["id"],
        EvaluationPhase.WOLVS_PRE_EVALUATION.value,
    )

    assert response.status_code == 201

    pre = response.json()

    # PRE -> PASSED
    response = update_attempt_status(
        client,
        headers,
        pre["id"],
        EvaluationStatus.PASSED.value,
    )

    assert response.status_code == 200

    # Create first FINAL (should succeed)
    response = create_attempt(
        client,
        headers,
        cycle["id"],
        EvaluationPhase.WOLVS_FINAL_EVALUATION.value,
    )

    assert response.status_code == 201

    # Create duplicate FINAL (should fail)
    response = create_attempt(
        client,
        headers,
        cycle["id"],
        EvaluationPhase.WOLVS_FINAL_EVALUATION.value,
    )

    assert response.status_code == 409


# ============================================================================
# 9. CANNOT CREATE RETRY FROM NON-FAILED CYCLE
# ============================================================================


def test_cannot_create_retry_from_non_failed_cycle(
    client,
    headers,
    product,
):
    student = create_student(
        client,
        headers,
        "non-failed-retry@example.com",
    )

    enrollment = create_enrollment(
        client,
        headers,
        student["id"],
        product["id"],
    )

    activate_enrollment(
        client,
        headers,
        enrollment["id"],
    )

    response = create_cycle(
        client,
        headers,
        enrollment["id"],
    )

    assert response.status_code == 201

    cycle = response.json()

    # Create PRE but don't complete it
    response = create_attempt(
        client,
        headers,
        cycle["id"],
        EvaluationPhase.WOLVS_PRE_EVALUATION.value,
    )

    assert response.status_code == 201

    # Try to create retry payment for a cycle without failed evaluation
    response = client.post(
        f"/api/v1/evaluation-cycles/{cycle['id']}/retry-payment",
        headers=headers,
    )

    assert response.status_code == 400


# ============================================================================
# 10. REWARD: CANNOT CREATE WITHOUT PRE ATTEMPT
# ============================================================================


def test_reward_cannot_create_without_pre_attempt(
    client,
    headers,
    product,
):
    student = create_student(
        client,
        headers,
        "reward-no-pre@example.com",
    )

    enrollment = create_enrollment(
        client,
        headers,
        student["id"],
        product["id"],
    )

    activate_enrollment(
        client,
        headers,
        enrollment["id"],
    )

    response = create_cycle(
        client,
        headers,
        enrollment["id"],
    )

    assert response.status_code == 201

    cycle = response.json()

    # Try to create reward without any PRE attempt
    response = client.post(
        f"/api/v1/evaluation-cycles/{cycle['id']}/reward",
        json={
            "amount_retained_by_wolvstreet": "10000.00",
        },
        headers=headers,
    )

    assert response.status_code == 400
    assert "Pre-Evaluation" in response.json()["detail"]


# ============================================================================
# 11. REWARD: CANNOT CREATE WHEN PRE NOT PASSED
# ============================================================================


def test_reward_cannot_create_when_pre_not_passed(
    client,
    headers,
    product,
):
    student = create_student(
        client,
        headers,
        "reward-pre-not-passed@example.com",
    )

    enrollment = create_enrollment(
        client,
        headers,
        student["id"],
        product["id"],
    )

    activate_enrollment(
        client,
        headers,
        enrollment["id"],
    )

    response = create_cycle(
        client,
        headers,
        enrollment["id"],
    )

    assert response.status_code == 201

    cycle = response.json()

    # Create PRE but leave it NOT_STARTED
    response = create_attempt(
        client,
        headers,
        cycle["id"],
        EvaluationPhase.WOLVS_PRE_EVALUATION.value,
    )

    assert response.status_code == 201

    # Try to create reward when PRE is not PASSED
    response = client.post(
        f"/api/v1/evaluation-cycles/{cycle['id']}/reward",
        json={
            "amount_retained_by_wolvstreet": "10000.00",
        },
        headers=headers,
    )

    assert response.status_code == 400
    assert "PASSED" in response.json()["detail"]


# ============================================================================
# 12. REWARD: CANNOT CREATE WHEN FINAL MISSING
# ============================================================================


def test_reward_cannot_create_when_final_missing(
    client,
    headers,
    product,
):
    student = create_student(
        client,
        headers,
        "reward-no-final@example.com",
    )

    enrollment = create_enrollment(
        client,
        headers,
        student["id"],
        product["id"],
    )

    activate_enrollment(
        client,
        headers,
        enrollment["id"],
    )

    response = create_cycle(
        client,
        headers,
        enrollment["id"],
    )

    assert response.status_code == 201

    cycle = response.json()

    # Create and PASS PRE
    response = create_attempt(
        client,
        headers,
        cycle["id"],
        EvaluationPhase.WOLVS_PRE_EVALUATION.value,
    )

    assert response.status_code == 201

    pre = response.json()

    response = update_attempt_status(
        client,
        headers,
        pre["id"],
        EvaluationStatus.PASSED.value,
    )

    assert response.status_code == 200

    # Try to create reward without FINAL attempt
    response = client.post(
        f"/api/v1/evaluation-cycles/{cycle['id']}/reward",
        json={
            "amount_retained_by_wolvstreet": "10000.00",
        },
        headers=headers,
    )

    assert response.status_code == 400
    assert "Final-Evaluation" in response.json()["detail"]


# ============================================================================
# 13. REWARD: CANNOT CREATE WHEN FINAL NOT PASSED
# ============================================================================


def test_reward_cannot_create_when_final_not_passed(
    client,
    headers,
    product,
):
    student = create_student(
        client,
        headers,
        "reward-final-not-passed@example.com",
    )

    enrollment = create_enrollment(
        client,
        headers,
        student["id"],
        product["id"],
    )

    activate_enrollment(
        client,
        headers,
        enrollment["id"],
    )

    response = create_cycle(
        client,
        headers,
        enrollment["id"],
    )

    assert response.status_code == 201

    cycle = response.json()

    # Create and PASS PRE
    response = create_attempt(
        client,
        headers,
        cycle["id"],
        EvaluationPhase.WOLVS_PRE_EVALUATION.value,
    )

    assert response.status_code == 201

    pre = response.json()

    response = update_attempt_status(
        client,
        headers,
        pre["id"],
        EvaluationStatus.PASSED.value,
    )

    assert response.status_code == 200

    # Create FINAL but leave it NOT_STARTED
    response = create_attempt(
        client,
        headers,
        cycle["id"],
        EvaluationPhase.WOLVS_FINAL_EVALUATION.value,
    )

    assert response.status_code == 201

    # Try to create reward when FINAL is not PASSED
    response = client.post(
        f"/api/v1/evaluation-cycles/{cycle['id']}/reward",
        json={
            "amount_retained_by_wolvstreet": "10000.00",
        },
        headers=headers,
    )

    assert response.status_code == 400
    assert "Final-Evaluation" in response.json()["detail"]
    assert "PASSED" in response.json()["detail"]


# ============================================================================
# 14. REWARD: CAN CREATE WHEN BOTH PASSED
# ============================================================================


def test_reward_can_create_when_both_passed(
    client,
    headers,
    product,
):
    student = create_student(
        client,
        headers,
        "reward-both-passed@example.com",
    )

    enrollment = create_enrollment(
        client,
        headers,
        student["id"],
        product["id"],
    )

    activate_enrollment(
        client,
        headers,
        enrollment["id"],
    )

    response = create_cycle(
        client,
        headers,
        enrollment["id"],
    )

    assert response.status_code == 201

    cycle = response.json()

    # Create and PASS PRE
    response = create_attempt(
        client,
        headers,
        cycle["id"],
        EvaluationPhase.WOLVS_PRE_EVALUATION.value,
    )

    assert response.status_code == 201

    pre = response.json()

    response = update_attempt_status(
        client,
        headers,
        pre["id"],
        EvaluationStatus.PASSED.value,
    )

    assert response.status_code == 200

    # Create and PASS FINAL
    response = create_attempt(
        client,
        headers,
        cycle["id"],
        EvaluationPhase.WOLVS_FINAL_EVALUATION.value,
    )

    assert response.status_code == 201

    final = response.json()

    response = update_attempt_status(
        client,
        headers,
        final["id"],
        EvaluationStatus.PASSED.value,
    )

    assert response.status_code == 200

    # Now reward can be created
    response = client.post(
        f"/api/v1/evaluation-cycles/{cycle['id']}/reward",
        json={
            "amount_retained_by_wolvstreet": "10000.00",
        },
        headers=headers,
    )

    assert response.status_code == 201

    reward = response.json()

    assert reward["evaluation_cycle_id"] == cycle["id"]
    assert "amount_to_student" in reward
    assert "amount_retained_by_wolvstreet" in reward
    assert Decimal(reward["amount_retained_by_wolvstreet"]) == Decimal(
        "10000.00"
    )


# ============================================================================
# 15. REWARD: DUPLICATE CREATION REJECTED
# ============================================================================


def test_reward_duplicate_creation_rejected(
    client,
    headers,
    product,
):
    student = create_student(
        client,
        headers,
        "reward-duplicate@example.com",
    )

    enrollment = create_enrollment(
        client,
        headers,
        student["id"],
        product["id"],
    )

    activate_enrollment(
        client,
        headers,
        enrollment["id"],
    )

    response = create_cycle(
        client,
        headers,
        enrollment["id"],
    )

    assert response.status_code == 201

    cycle = response.json()

    # Create and PASS PRE
    response = create_attempt(
        client,
        headers,
        cycle["id"],
        EvaluationPhase.WOLVS_PRE_EVALUATION.value,
    )

    assert response.status_code == 201

    pre = response.json()

    response = update_attempt_status(
        client,
        headers,
        pre["id"],
        EvaluationStatus.PASSED.value,
    )

    assert response.status_code == 200

    # Create and PASS FINAL
    response = create_attempt(
        client,
        headers,
        cycle["id"],
        EvaluationPhase.WOLVS_FINAL_EVALUATION.value,
    )

    assert response.status_code == 201

    final = response.json()

    response = update_attempt_status(
        client,
        headers,
        final["id"],
        EvaluationStatus.PASSED.value,
    )

    assert response.status_code == 200

    # Create first reward
    response = client.post(
        f"/api/v1/evaluation-cycles/{cycle['id']}/reward",
        json={
            "amount_retained_by_wolvstreet": "10000.00",
        },
        headers=headers,
    )

    assert response.status_code == 201

    # Try to create duplicate
    response = client.post(
        f"/api/v1/evaluation-cycles/{cycle['id']}/reward",
        json={
            "amount_retained_by_wolvstreet": "5000.00",
        },
        headers=headers,
    )

    assert response.status_code == 409
    assert "already exists" in response.json()["detail"]


# ============================================================================
# 16. REWARD: GET EXISTING REWARD
# ============================================================================


def test_reward_get_existing_reward(
    client,
    headers,
    product,
):
    student = create_student(
        client,
        headers,
        "reward-get@example.com",
    )

    enrollment = create_enrollment(
        client,
        headers,
        student["id"],
        product["id"],
    )

    activate_enrollment(
        client,
        headers,
        enrollment["id"],
    )

    response = create_cycle(
        client,
        headers,
        enrollment["id"],
    )

    assert response.status_code == 201

    cycle = response.json()

    # Create and PASS both PRE and FINAL
    response = create_attempt(
        client,
        headers,
        cycle["id"],
        EvaluationPhase.WOLVS_PRE_EVALUATION.value,
    )

    assert response.status_code == 201

    pre = response.json()

    response = update_attempt_status(
        client,
        headers,
        pre["id"],
        EvaluationStatus.PASSED.value,
    )

    assert response.status_code == 200

    response = create_attempt(
        client,
        headers,
        cycle["id"],
        EvaluationPhase.WOLVS_FINAL_EVALUATION.value,
    )

    assert response.status_code == 201

    final = response.json()

    response = update_attempt_status(
        client,
        headers,
        final["id"],
        EvaluationStatus.PASSED.value,
    )

    assert response.status_code == 200

    # Create reward
    response = client.post(
        f"/api/v1/evaluation-cycles/{cycle['id']}/reward",
        json={
            "amount_retained_by_wolvstreet": "10000.00",
        },
        headers=headers,
    )

    assert response.status_code == 201

    created_reward = response.json()

    # GET the reward
    response = client.get(
        f"/api/v1/evaluation-cycles/{cycle['id']}/reward",
        headers=headers,
    )

    assert response.status_code == 200

    retrieved_reward = response.json()

    assert retrieved_reward["id"] == created_reward["id"]
    assert retrieved_reward["evaluation_cycle_id"] == cycle["id"]


# ============================================================================
# 17. REWARD: GET NON-EXISTENT REWARD
# ============================================================================


def test_reward_get_non_existent_reward(
    client,
    headers,
    product,
):
    student = create_student(
        client,
        headers,
        "reward-get-none@example.com",
    )

    enrollment = create_enrollment(
        client,
        headers,
        student["id"],
        product["id"],
    )

    activate_enrollment(
        client,
        headers,
        enrollment["id"],
    )

    response = create_cycle(
        client,
        headers,
        enrollment["id"],
    )

    assert response.status_code == 201

    cycle = response.json()

    # Try to GET reward when none exists
    response = client.get(
        f"/api/v1/evaluation-cycles/{cycle['id']}/reward",
        headers=headers,
    )

    assert response.status_code == 404
    assert "No reward" in response.json()["detail"]


# ============================================================================
# 18. REWARD: DISBURSE SUCCESSFULLY
# ============================================================================


def test_reward_disburse_successfully(
    client,
    headers,
    product,
):
    student = create_student(
        client,
        headers,
        "reward-disburse@example.com",
    )

    enrollment = create_enrollment(
        client,
        headers,
        student["id"],
        product["id"],
    )

    activate_enrollment(
        client,
        headers,
        enrollment["id"],
    )

    response = create_cycle(
        client,
        headers,
        enrollment["id"],
    )

    assert response.status_code == 201

    cycle = response.json()

    # Create and PASS both PRE and FINAL
    response = create_attempt(
        client,
        headers,
        cycle["id"],
        EvaluationPhase.WOLVS_PRE_EVALUATION.value,
    )

    assert response.status_code == 201

    pre = response.json()

    response = update_attempt_status(
        client,
        headers,
        pre["id"],
        EvaluationStatus.PASSED.value,
    )

    assert response.status_code == 200

    response = create_attempt(
        client,
        headers,
        cycle["id"],
        EvaluationPhase.WOLVS_FINAL_EVALUATION.value,
    )

    assert response.status_code == 201

    final = response.json()

    response = update_attempt_status(
        client,
        headers,
        final["id"],
        EvaluationStatus.PASSED.value,
    )

    assert response.status_code == 200

    # Create reward
    response = client.post(
        f"/api/v1/evaluation-cycles/{cycle['id']}/reward",
        json={
            "amount_retained_by_wolvstreet": "10000.00",
        },
        headers=headers,
    )

    assert response.status_code == 201

    reward = response.json()

    # Disburse reward
    response = client.patch(
        f"/api/v1/rewards/{reward['id']}/disburse",
        json={},
        headers=headers,
    )

    assert response.status_code == 200

    disbursed = response.json()

    assert disbursed["id"] == reward["id"]
    assert disbursed["paid_to_student_at"] is not None
    assert disbursed["received_at"] is not None


# ============================================================================
# 19. REWARD: DISBURSE WITH EXPLICIT RECEIVED_AT
# ============================================================================


def test_reward_disburse_with_explicit_received_at(
    client,
    headers,
    product,
):
    student = create_student(
        client,
        headers,
        "reward-disburse-explicit@example.com",
    )

    enrollment = create_enrollment(
        client,
        headers,
        student["id"],
        product["id"],
    )

    activate_enrollment(
        client,
        headers,
        enrollment["id"],
    )

    response = create_cycle(
        client,
        headers,
        enrollment["id"],
    )

    assert response.status_code == 201

    cycle = response.json()

    # Create and PASS both PRE and FINAL
    response = create_attempt(
        client,
        headers,
        cycle["id"],
        EvaluationPhase.WOLVS_PRE_EVALUATION.value,
    )

    assert response.status_code == 201

    pre = response.json()

    response = update_attempt_status(
        client,
        headers,
        pre["id"],
        EvaluationStatus.PASSED.value,
    )

    assert response.status_code == 200

    response = create_attempt(
        client,
        headers,
        cycle["id"],
        EvaluationPhase.WOLVS_FINAL_EVALUATION.value,
    )

    assert response.status_code == 201

    final = response.json()

    response = update_attempt_status(
        client,
        headers,
        final["id"],
        EvaluationStatus.PASSED.value,
    )

    assert response.status_code == 200

    # Create reward
    response = client.post(
        f"/api/v1/evaluation-cycles/{cycle['id']}/reward",
        json={
            "amount_retained_by_wolvstreet": "10000.00",
        },
        headers=headers,
    )

    assert response.status_code == 201

    reward = response.json()

    # Disburse with explicit received_at
    explicit_received_at = "2026-08-15T10:30:00Z"
    response = client.patch(
        f"/api/v1/rewards/{reward['id']}/disburse",
        json={
            "received_at": explicit_received_at,
        },
        headers=headers,
    )

    assert response.status_code == 200

    disbursed = response.json()

    assert disbursed["id"] == reward["id"]
    assert disbursed["paid_to_student_at"] is not None
    # Verify the timestamp was preserved (format may normalize without Z suffix)
    assert "2026-08-15T10:30:00" in disbursed["received_at"]


# ============================================================================
# 20. REWARD: CANNOT DISBURSE TWICE
# ============================================================================


def test_reward_cannot_disburse_twice(
    client,
    headers,
    product,
):
    student = create_student(
        client,
        headers,
        "reward-disburse-twice@example.com",
    )

    enrollment = create_enrollment(
        client,
        headers,
        student["id"],
        product["id"],
    )

    activate_enrollment(
        client,
        headers,
        enrollment["id"],
    )

    response = create_cycle(
        client,
        headers,
        enrollment["id"],
    )

    assert response.status_code == 201

    cycle = response.json()

    # Create and PASS both PRE and FINAL
    response = create_attempt(
        client,
        headers,
        cycle["id"],
        EvaluationPhase.WOLVS_PRE_EVALUATION.value,
    )

    assert response.status_code == 201

    pre = response.json()

    response = update_attempt_status(
        client,
        headers,
        pre["id"],
        EvaluationStatus.PASSED.value,
    )

    assert response.status_code == 200

    response = create_attempt(
        client,
        headers,
        cycle["id"],
        EvaluationPhase.WOLVS_FINAL_EVALUATION.value,
    )

    assert response.status_code == 201

    final = response.json()

    response = update_attempt_status(
        client,
        headers,
        final["id"],
        EvaluationStatus.PASSED.value,
    )

    assert response.status_code == 200

    # Create reward
    response = client.post(
        f"/api/v1/evaluation-cycles/{cycle['id']}/reward",
        json={
            "amount_retained_by_wolvstreet": "10000.00",
        },
        headers=headers,
    )

    assert response.status_code == 201

    reward = response.json()

    # Disburse first time
    response = client.patch(
        f"/api/v1/rewards/{reward['id']}/disburse",
        json={},
        headers=headers,
    )

    assert response.status_code == 200

    # Try to disburse again
    response = client.patch(
        f"/api/v1/rewards/{reward['id']}/disburse",
        json={},
        headers=headers,
    )

    assert response.status_code == 409
    assert "already been disbursed" in response.json()["detail"]
