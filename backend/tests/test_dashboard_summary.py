import os
from datetime import date, datetime, timedelta
from decimal import Decimal

os.environ["DATABASE_URL"] = "sqlite:///./test_db.sqlite"
os.environ["JWT_SECRET_KEY"] = "testsecret"

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine

from app.core.deps import get_session
from app.core.security import create_access_token, hash_password
from app.core.time import utc_now_naive
from app.api.routes.admin import _current_month_bounds
from app.main import app
from app.models import (
    Enrollment,
    EvaluationAttempt,
    EvaluationCycle,
    EvaluationRetryPayment,
    Lead,
    Payment,
    Product,
    Reward,
    Student,
    Subscription,
)
from app.models.enums import (
    BillingCycle,
    EnrollmentStatus,
    EvaluationPhase,
    EvaluationRetryPaymentStatus,
    EvaluationStatus,
    LeadStatus,
    PaymentStatus,
    ProductType,
    SubscriptionStatus,
)
from tests.identity_helpers import admin_account


test_engine = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)


def override_get_session():
    with Session(test_engine) as session:
        yield session


@pytest.fixture(autouse=True)
def database():
    SQLModel.metadata.drop_all(test_engine)
    SQLModel.metadata.create_all(test_engine)
    app.dependency_overrides[get_session] = override_get_session
    yield
    app.dependency_overrides.clear()
    SQLModel.metadata.drop_all(test_engine)


@pytest.fixture
def client():
    return TestClient(app)


@pytest.fixture
def headers():
    with Session(test_engine) as session:
        admin = admin_account(
            email="dashboard-admin@example.com",
            hashed_password=hash_password("test-password"),
            full_name="Dashboard Test Admin",
        )
        session.add(admin)
        session.commit()
        session.refresh(admin)
        token = create_access_token(str(admin.id))
    return {"Authorization": f"Bearer {token}"}


def test_dashboard_summary_requires_authentication(client):
    response = client.get("/api/v1/admin/dashboard/summary")
    assert response.status_code == 401


def test_current_month_bounds_roll_december_into_january():
    start, end = _current_month_bounds(
        datetime(2026, 12, 15, 12, 30)
    )
    assert start == datetime(2026, 12, 1)
    assert end == datetime(2027, 1, 1)


def test_empty_dashboard_summary_returns_zeros(client, headers):
    response = client.get("/api/v1/admin/dashboard/summary", headers=headers)
    assert response.status_code == 200
    assert response.json() == {
        "students": 0,
        "active_leads": 0,
        "active_enrollments": 0,
        "payments_this_month": 0,
        "active_subscriptions": 0,
        "open_evaluations": 0,
        "rewards_ready_to_disburse": 0,
        "revenue_this_month": "0.00",
        "academy_gross_collections_this_month": "0.00",
        "lab_gross_collections_this_month": "0.00",
        "pending_billing_orders": 0,
        "finance_review_required": 0,
        "academy_lifecycle": {"pending_activation": 0, "active_within_term": 0, "completion_due": 0, "completed": 0, "withdrawn": 0, "reconciliation_required": 0},
    }


@pytest.mark.parametrize(
    ("lead_status", "expected_active_leads"),
    [
        (LeadStatus.NEW, 1),
        (LeadStatus.ASSIGNED, 1),
        (LeadStatus.CONTACTED, 1),
        (LeadStatus.FOLLOW_UP, 1),
        (LeadStatus.INTERESTED, 1),
        (LeadStatus.VISIT_SCHEDULED, 1),
        (LeadStatus.UNREACHABLE, 1),
        (LeadStatus.CONVERTED, 0),
        (LeadStatus.NOT_INTERESTED, 0),
        (LeadStatus.CLOSED, 0),
    ],
)
def test_dashboard_active_lead_status_rule(
    client,
    headers,
    lead_status,
    expected_active_leads,
):
    with Session(test_engine) as session:
        session.add(
            Lead(
                full_name="Dashboard Status Lead",
                email=f"{lead_status.value}@example.com",
                phone="1",
                status=lead_status,
            )
        )
        session.commit()

    response = client.get("/api/v1/admin/dashboard/summary", headers=headers)
    assert response.status_code == 200, response.text
    assert response.json()["active_leads"] == expected_active_leads


def test_dashboard_summary_counts_only_intended_records(client, headers):
    now = utc_now_naive()
    previous_month = now.replace(day=1) - timedelta(days=1)

    with Session(test_engine) as session:
        students = [
            Student(full_name=f"Student {index}", email=f"s{index}@example.com", phone="1")
            for index in range(2)
        ]
        session.add_all(students)

        for index, lead_status in enumerate(LeadStatus):
            session.add(
                Lead(
                    full_name=f"Lead {index}",
                    email=f"lead{index}@example.com",
                    phone="1",
                    status=lead_status,
                )
            )

        product = Product(
            name="Dashboard Product",
            type=ProductType.WOLVS_FLOOR,
            price=Decimal("1000.00"),
            billing_cycle=BillingCycle.MONTHLY,
        )
        session.add(product)
        session.commit()
        session.refresh(product)
        for student in students:
            session.refresh(student)

        active_enrollment = Enrollment(
            student_id=students[0].id,
            product_id=product.id,
            status=EnrollmentStatus.ACTIVE,
            fee_amount=product.price,
        )
        inactive_enrollment = Enrollment(
            student_id=students[1].id,
            product_id=product.id,
            status=EnrollmentStatus.COMPLETED,
            fee_amount=product.price,
        )
        session.add_all([active_enrollment, inactive_enrollment])
        session.commit()
        session.refresh(active_enrollment)
        session.refresh(inactive_enrollment)

        session.add_all(
            [
                Payment(
                    enrollment_id=active_enrollment.id,
                    amount=Decimal("100.25"),
                    status=PaymentStatus.PAID,
                    paid_at=now,
                ),
                Payment(
                    enrollment_id=active_enrollment.id,
                    amount=Decimal("200.00"),
                    status=PaymentStatus.PAID,
                    paid_at=previous_month,
                ),
                Payment(
                    enrollment_id=active_enrollment.id,
                    amount=Decimal("300.00"),
                    status=PaymentStatus.PENDING,
                    paid_at=now,
                ),
                Payment(
                    enrollment_id=active_enrollment.id,
                    amount=Decimal("400.00"),
                    status=PaymentStatus.FAILED,
                    paid_at=now,
                ),
                Payment(
                    enrollment_id=active_enrollment.id,
                    amount=Decimal("500.00"),
                    status=PaymentStatus.REFUNDED,
                    paid_at=now,
                ),
            ]
        )

        session.add_all(
            [
                Subscription(
                    enrollment_id=active_enrollment.id,
                    status=SubscriptionStatus.ACTIVE,
                    next_billing_date=date.today(),
                ),
                Subscription(
                    enrollment_id=inactive_enrollment.id,
                    status=SubscriptionStatus.CANCELLED,
                    next_billing_date=date.today(),
                ),
            ]
        )

        cycle = EvaluationCycle(enrollment_id=active_enrollment.id, cycle_number=1)
        second_cycle = EvaluationCycle(enrollment_id=active_enrollment.id, cycle_number=2)
        session.add_all([cycle, second_cycle])
        session.commit()
        session.refresh(cycle)
        session.refresh(second_cycle)

        attempts = []
        for index, evaluation_status in enumerate(EvaluationStatus):
            attempts.append(
                EvaluationAttempt(
                    evaluation_cycle_id=cycle.id if index < 2 else second_cycle.id,
                    enrollment_id=active_enrollment.id,
                    phase=(
                        EvaluationPhase.WOLVS_PRE_EVALUATION
                        if index % 2 == 0
                        else EvaluationPhase.WOLVS_FINAL_EVALUATION
                    ),
                    status=evaluation_status,
                )
            )
        session.add_all(attempts)

        received = now
        session.add_all(
            [
                Reward(
                    evaluation_cycle_id=cycle.id,
                    amount_retained_by_wolvstreet=Decimal("1.00"),
                    received_at=received,
                ),
                Reward(
                    evaluation_cycle_id=second_cycle.id,
                    amount_retained_by_wolvstreet=Decimal("1.00"),
                    received_at=received,
                    paid_to_student_at=received,
                ),
            ]
        )

        third_cycle = EvaluationCycle(enrollment_id=inactive_enrollment.id, cycle_number=1)
        session.add(third_cycle)
        session.commit()
        session.refresh(third_cycle)
        session.add(
            Reward(
                evaluation_cycle_id=third_cycle.id,
                amount_retained_by_wolvstreet=Decimal("1.00"),
            )
        )

        session.add_all(
            [
                EvaluationRetryPayment(
                    enrollment_id=active_enrollment.id,
                    retry_of_cycle_id=cycle.id,
                    amount=Decimal("15000.50"),
                    status=EvaluationRetryPaymentStatus.PAID,
                    paid_at=now,
                ),
                EvaluationRetryPayment(
                    enrollment_id=active_enrollment.id,
                    retry_of_cycle_id=second_cycle.id,
                    amount=Decimal("15000.00"),
                    status=EvaluationRetryPaymentStatus.FAILED,
                    paid_at=now,
                ),
                EvaluationRetryPayment(
                    enrollment_id=inactive_enrollment.id,
                    retry_of_cycle_id=third_cycle.id,
                    amount=Decimal("15000.00"),
                    status=EvaluationRetryPaymentStatus.PAID,
                    paid_at=previous_month,
                ),
            ]
        )
        session.commit()

    response = client.get("/api/v1/admin/dashboard/summary", headers=headers)
    assert response.status_code == 200, response.text
    assert response.json() == {
        "students": 2,
        "active_leads": 7,
        "active_enrollments": 1,
        "payments_this_month": 1,
        "active_subscriptions": 1,
        "open_evaluations": 0,
        "rewards_ready_to_disburse": 0,
        "revenue_this_month": "100.25",
        "academy_gross_collections_this_month": "0.00",
        "lab_gross_collections_this_month": "0.00",
        "pending_billing_orders": 0,
        "finance_review_required": 5,
        "academy_lifecycle": {"pending_activation": 0, "active_within_term": 0, "completion_due": 0, "completed": 0, "withdrawn": 0, "reconciliation_required": 0},
    }
