import os
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from zoneinfo import ZoneInfo

os.environ["DATABASE_URL"] = "sqlite:///./test_db.sqlite"
os.environ["JWT_SECRET_KEY"] = "testsecret"

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine

from app.core.deps import get_session
from app.core.security import create_access_token, hash_password
from app.main import app
from app.models import (
    Enrollment, EvaluationCycle, EvaluationRetryPayment, Payment,
    Product, Reward, Student, Subscription,
)
from app.models.enums import (
    BillingCycle, EnrollmentStatus, EvaluationRetryPaymentStatus, PaymentSource,
    PaymentStatus, ProductType, SubscriptionStatus,
)
from tests.identity_helpers import admin_account


engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)


def override_session():
    with Session(engine) as session:
        yield session


@pytest.fixture(autouse=True)
def database():
    SQLModel.metadata.drop_all(engine); SQLModel.metadata.create_all(engine)
    app.dependency_overrides[get_session] = override_session
    yield
    app.dependency_overrides.clear(); SQLModel.metadata.drop_all(engine)


@pytest.fixture
def client():
    return TestClient(app)


@pytest.fixture
def headers():
    with Session(engine) as session:
        admin = admin_account(email="finance@example.com", hashed_password=hash_password("test"), full_name="Finance Admin")
        session.add(admin); session.commit()
        return {"Authorization": f"Bearer {create_access_token(str(admin.id))}"}


def add_context(session, *, suffix="one", price="1000.00", monthly=False):
    student = Student(full_name=f"Student {suffix}", email=f"{suffix}@example.com", phone=f"9000{suffix}")
    product = Product(
        name=f"Product {suffix}", type=ProductType.WOLVS_FLOOR if monthly else ProductType.ACADEMY,
        price=Decimal(price), billing_cycle=BillingCycle.MONTHLY if monthly else BillingCycle.ONE_TIME,
    )
    session.add_all([student, product]); session.commit()
    enrollment = Enrollment(student_id=student.id, product_id=product.id, status=EnrollmentStatus.ACTIVE, fee_amount=Decimal(price))
    session.add(enrollment); session.commit()
    return student, product, enrollment


@pytest.mark.parametrize("path", ["summary", "payments", "subscriptions", "rewards"])
def test_finance_requires_authentication(client, path):
    assert client.get(f"/api/v1/admin/finance/{path}").status_code == 401


def test_empty_finance_responses(client, headers):
    summary = client.get("/api/v1/admin/finance/summary", headers=headers).json()
    assert summary == {
        "revenue_received_this_month": "0.00",
        "gross_collections_this_month": "0.00",
        "academy_gross_collections_this_month": "0.00",
        "lab_initial_gross_collections_this_month": "0.00",
        "lab_renewal_gross_collections_this_month": "0.00",
        "legacy_evaluation_gross_collections_this_month": "0.00",
        "legacy_unclassified_gross_collections_this_month": "0.00",
        "other_unclassified_gross_collections_this_month": "0.00",
        "pending_billing_orders": 0,
        "unclassified_payment_records": 0,
        "paid_enrollment_payments_this_month": 0,
        "pending_payment_attempts": 0,
        "failed_payment_attempts": 0,
        "refunded_payment_records": 0,
        "active_subscriptions": 0,
        "past_due_subscriptions": 0,
        "active_renewals_due_within_30_days": 0,
        "rewards_ready_to_disburse": 0,
        "rewards_disbursed_this_month": 0,
    }
    assert client.get("/api/v1/admin/finance/payments", headers=headers).json()["items"] == []
    assert client.get("/api/v1/admin/finance/subscriptions", headers=headers).json() == []
    assert client.get("/api/v1/admin/finance/rewards", headers=headers).json() == []


def test_finance_summary_semantics_and_decimal_accuracy(client, headers):
    now = datetime.now(timezone.utc)
    india_today = now.astimezone(ZoneInfo("Asia/Kolkata")).date()
    with Session(engine) as session:
        _student, _product, enrollment = add_context(session)
        cycle = EvaluationCycle(enrollment_id=enrollment.id, cycle_number=1)
        session.add(cycle); session.commit()
        session.add_all([
            Payment(enrollment_id=enrollment.id, amount=Decimal("100.25"), status=PaymentStatus.PAID, paid_at=now),
            Payment(enrollment_id=enrollment.id, amount=Decimal("1"), status=PaymentStatus.PENDING),
            Payment(enrollment_id=enrollment.id, amount=Decimal("2"), status=PaymentStatus.FAILED),
            Payment(enrollment_id=enrollment.id, amount=Decimal("3"), status=PaymentStatus.REFUNDED),
            EvaluationRetryPayment(enrollment_id=enrollment.id, retry_of_cycle_id=cycle.id, amount=Decimal("15.50"), status=EvaluationRetryPaymentStatus.PAID, paid_at=now),
            Subscription(enrollment_id=enrollment.id, status=SubscriptionStatus.ACTIVE, next_billing_date=india_today + timedelta(days=30)),
            Reward(evaluation_cycle_id=cycle.id, amount_retained_by_wolvstreet=Decimal("10"), received_at=now),
        ]); session.commit()
        _s2, _p2, e2 = add_context(session, suffix="two", monthly=True)
        c2 = EvaluationCycle(enrollment_id=e2.id, cycle_number=1)
        session.add(c2); session.commit()
        session.add_all([
            Subscription(enrollment_id=e2.id, status=SubscriptionStatus.PAST_DUE, next_billing_date=india_today - timedelta(days=1)),
            Reward(evaluation_cycle_id=c2.id, amount_retained_by_wolvstreet=Decimal("5"), received_at=now, paid_to_student_at=now),
        ]); session.commit()
    data = client.get("/api/v1/admin/finance/summary", headers=headers).json()
    assert data == {
        "revenue_received_this_month": "100.25",
        "gross_collections_this_month": "115.75",
        "academy_gross_collections_this_month": "0.00",
        "lab_initial_gross_collections_this_month": "0.00",
        "lab_renewal_gross_collections_this_month": "0.00",
        "legacy_evaluation_gross_collections_this_month": "15.50",
        "legacy_unclassified_gross_collections_this_month": "100.25",
        "other_unclassified_gross_collections_this_month": "0.00",
        "pending_billing_orders": 0,
        "unclassified_payment_records": 4,
        "paid_enrollment_payments_this_month": 1,
        "pending_payment_attempts": 1, "failed_payment_attempts": 1, "refunded_payment_records": 1,
        "active_subscriptions": 1, "past_due_subscriptions": 1,
        "active_renewals_due_within_30_days": 1,
        "rewards_ready_to_disburse": 0, "rewards_disbursed_this_month": 0,
        }


def test_collections_registry_keeps_legacy_evaluation_and_unclassified_separate(client, headers):
    now = datetime.now(timezone.utc)
    with Session(engine) as session:
        _student, _product, enrollment = add_context(session)
        cycle = EvaluationCycle(enrollment_id=enrollment.id, cycle_number=1)
        session.add(cycle); session.commit()
        session.add(Payment(enrollment_id=enrollment.id, amount=Decimal("100.00"), status=PaymentStatus.PAID, paid_at=now))
        session.add(EvaluationRetryPayment(enrollment_id=enrollment.id, retry_of_cycle_id=cycle.id,
            amount=Decimal("15.00"), status=EvaluationRetryPaymentStatus.PAID, paid_at=now))
        session.commit()
    rows = client.get("/api/v1/admin/finance/collections", headers=headers).json()
    assert rows["total"] == 2
    assert {row["financial_category"] for row in rows["items"]} == {"legacy_unclassified", "legacy_evaluation"}
    assert client.get("/api/v1/admin/finance/collections?category=legacy_evaluation", headers=headers).json()["total"] == 1


def test_payments_preserve_attempts_context_fields_and_null_paid_at(client, headers):
    with Session(engine) as session:
        student, product, enrollment = add_context(session)
        session.add_all([
            Payment(enrollment_id=enrollment.id, amount=Decimal("1000"), currency="INR", status=PaymentStatus.PENDING, source=PaymentSource.GATEWAY_LINK, gateway_order_id="plink", consent_warning=True),
            Payment(enrollment_id=enrollment.id, amount=Decimal("1000"), currency="USD", status=PaymentStatus.PAID, source=PaymentSource.MANUAL, gateway_ref="UTR-1", gateway_payment_id="pay-1", paid_at=datetime(2026, 8, 2, 12)),
        ]); session.commit()
        student_id, product_id = student.id, product.id
    response = client.get("/api/v1/admin/finance/payments", headers=headers).json()
    assert response["total"] == 2
    assert {item["status"] for item in response["items"]} == {"pending", "paid"}
    paid = next(item for item in response["items"] if item["status"] == "paid")
    pending = next(item for item in response["items"] if item["status"] == "pending")
    assert paid["student"]["id"] == str(student_id) and paid["product"]["id"] == str(product_id)
    assert paid["currency"] == "USD" and paid["gateway_ref"] == "UTR-1" and paid["gateway_payment_id"] == "pay-1"
    assert paid["paid_at"].endswith("Z")
    assert pending["paid_at"] is None and pending["consent_warning"] is True


@pytest.mark.parametrize("query,expected", [
    ("search=Student+one", 2), ("search=missing", 0), ("status=paid", 1),
    ("source=gateway_link", 1), ("paid_from=2026-08-02&paid_to=2026-08-02", 1),
    ("paid_from=2026-08-03", 0),
])
def test_payment_filters(client, headers, query, expected):
    with Session(engine) as session:
        _student, product, enrollment = add_context(session)
        session.add_all([
            Payment(enrollment_id=enrollment.id, amount=Decimal("1"), status=PaymentStatus.PAID, source=PaymentSource.MANUAL, paid_at=datetime(2026, 8, 2, 12)),
            Payment(enrollment_id=enrollment.id, amount=Decimal("1"), status=PaymentStatus.PENDING, source=PaymentSource.GATEWAY_LINK),
        ]); session.commit()
        product_id = product.id
    suffix = f"{query}&product_id={product_id}" if query else f"product_id={product_id}"
    assert client.get(f"/api/v1/admin/finance/payments?{suffix}", headers=headers).json()["total"] == expected


def test_payment_pagination(client, headers):
    with Session(engine) as session:
        _student, _product, enrollment = add_context(session)
        session.add_all([Payment(enrollment_id=enrollment.id, amount=Decimal("1")) for _ in range(3)]); session.commit()
    data = client.get("/api/v1/admin/finance/payments?limit=1&offset=1", headers=headers).json()
    assert data["total"] == 3 and len(data["items"]) == 1 and data["limit"] == 1 and data["offset"] == 1


def test_subscriptions_context_latest_payment_and_billing_semantics(client, headers):
    today = datetime.now(timezone.utc).astimezone(ZoneInfo("Asia/Kolkata")).date()
    with Session(engine) as session:
        student, product, enrollment = add_context(session, monthly=True)
        subscription = Subscription(enrollment_id=enrollment.id, status=SubscriptionStatus.ACTIVE, next_billing_date=today - timedelta(days=1))
        session.add_all([subscription,
            Payment(enrollment_id=enrollment.id, amount=Decimal("900"), status=PaymentStatus.PAID, paid_at=datetime(2026, 7, 1)),
            Payment(enrollment_id=enrollment.id, amount=Decimal("950"), status=PaymentStatus.PAID, paid_at=datetime(2026, 8, 1)),
        ]); session.commit()
        student_id, product_id = student.id, product.id
    row = client.get("/api/v1/admin/finance/subscriptions", headers=headers).json()[0]
    assert row["student"]["id"] == str(student_id) and row["product"]["id"] == str(product_id)
    assert Decimal(row["product"]["current_price"]) == Decimal("1000.00")
    assert Decimal(row["enrollment"]["fee_amount"]) == Decimal("1000.00")
    assert Decimal(row["last_successful_payment_amount"]) == Decimal("950.00")
    assert row["last_successful_payment_at"].startswith("2026-08-01")
    assert row["billing_date_passed"] is True and row["status"] == "active"


def test_subscription_filters_and_no_payment(client, headers):
    today = datetime.now(timezone.utc).astimezone(ZoneInfo("Asia/Kolkata")).date()
    with Session(engine) as session:
        student, product, enrollment = add_context(session, monthly=True)
        session.add(Subscription(enrollment_id=enrollment.id, status=SubscriptionStatus.CANCELLED, next_billing_date=today + timedelta(days=5))); session.commit()
        product_id, student_email = product.id, student.email
    base = "/api/v1/admin/finance/subscriptions"
    assert len(client.get(f"{base}?search={student_email}&status=cancelled&product_id={product_id}", headers=headers).json()) == 1
    assert len(client.get(f"{base}?due_within_days=5", headers=headers).json()) == 1
    assert client.get(f"{base}?billing_date_passed=true", headers=headers).json() == []
    row = client.get(base, headers=headers).json()[0]
    assert row["last_successful_payment_at"] is None and row["last_successful_payment_amount"] is None


def add_reward(session, enrollment, cycle_number, state):
    cycle = EvaluationCycle(enrollment_id=enrollment.id, cycle_number=cycle_number)
    session.add(cycle); session.commit()
    now = datetime(2026, 8, cycle_number, 12)
    reward = Reward(
        evaluation_cycle_id=cycle.id, amount_to_student=Decimal("50000"), amount_retained_by_wolvstreet=Decimal("100"),
        received_at=now if state != "awaiting_receipt" else None,
        paid_to_student_at=now if state == "disbursed" else None,
    )
    session.add(reward); session.commit()
    return reward


def test_rewards_joined_states_multiple_cycles_and_filters(client, headers):
    with Session(engine) as session:
        student, product, enrollment = add_context(session)
        add_reward(session, enrollment, 1, "awaiting_receipt")
        add_reward(session, enrollment, 2, "ready_to_disburse")
        add_reward(session, enrollment, 3, "disbursed")
        product_id, student_id = product.id, student.id
    rows = client.get("/api/v1/admin/finance/rewards", headers=headers).json()
    assert {row["state"] for row in rows} == {"awaiting_receipt", "ready_to_disburse", "disbursed"}
    assert {row["cycle_number"] for row in rows} == {1, 2, 3}
    assert all(row["student"]["id"] == str(student_id) for row in rows)
    base = "/api/v1/admin/finance/rewards"
    assert len(client.get(f"{base}?state=ready_to_disburse&search=Student&product_id={product_id}", headers=headers).json()) == 1
    assert len(client.get(f"{base}?received_from=2026-08-02&received_to=2026-08-02", headers=headers).json()) == 1
    assert len(client.get(f"{base}?disbursed_from=2026-08-03&disbursed_to=2026-08-03", headers=headers).json()) == 1
