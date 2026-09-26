"""Compatibility coverage for the retired generic Subscription API.

Current Lab access uses paid MembershipPeriods. Academy access uses an
AcademyEnrollmentTerm. Historical Subscription rows remain readable, while
all generic mutation routes are closed by product policy.
"""
from datetime import date
from decimal import Decimal
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine

from app.core.deps import get_session
from app.core.security import create_access_token, hash_password
from app.main import app
from app.models import Enrollment, Product, Student, Subscription
from app.models.enums import BillingCycle, ProductType, SubscriptionStatus
from app.services.subscription import add_one_month, advance_subscription_if_recurring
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
def headers():
    with Session(engine) as session:
        admin = admin_account(
            email=f"{uuid4().hex}@example.com",
            hashed_password=hash_password("password"),
            full_name="Subscription Archive Admin",
        )
        session.add(admin)
        session.commit()
        return {"Authorization": f"Bearer {create_access_token(str(admin.id))}"}


def historical_subscription(product_type: ProductType):
    with Session(engine) as session:
        student = Student(
            full_name="Historical Student",
            email=f"{uuid4().hex}@example.com",
            phone="9999999999",
        )
        product = Product(
            name=f"Historical {product_type.value}", type=product_type,
            price=Decimal("4999.00" if product_type == ProductType.LAB else "50000.00"),
            billing_cycle=BillingCycle.MONTHLY if product_type != ProductType.ACADEMY else BillingCycle.ONE_TIME,
            duration_months=3 if product_type == ProductType.ACADEMY else None,
        )
        session.add_all([student, product])
        session.commit()
        enrollment = Enrollment(student_id=student.id, product_id=product.id, fee_amount=product.price)
        session.add(enrollment)
        session.commit()
        subscription = Subscription(
            enrollment_id=enrollment.id,
            status=SubscriptionStatus.ACTIVE,
            next_billing_date=date(2026, 10, 31),
        )
        session.add(subscription)
        session.commit()
        return enrollment.id, subscription.id


@pytest.mark.parametrize(
    "value, expected",
    [
        (date(2026, 1, 15), date(2026, 2, 15)),
        (date(2026, 1, 31), date(2026, 2, 28)),
        (date(2028, 1, 31), date(2028, 2, 29)),
        (date(2026, 12, 31), date(2027, 1, 31)),
    ],
)
def test_legacy_calendar_month_math_remains_stable(value, expected):
    assert add_one_month(value) == expected


@pytest.mark.parametrize(
    "product_type, reason_code",
    [
        (ProductType.ACADEMY, "academy_subscription_not_supported"),
        (ProductType.LAB, "lab_membership_action_required"),
        (ProductType.WOLVS_FLOOR, "floor_subscription_not_available"),
    ],
)
def test_historical_subscription_is_readable_but_all_generic_writes_are_closed(
    client, headers, product_type, reason_code,
):
    enrollment_id, subscription_id = historical_subscription(product_type)
    response = client.get(f"/api/v1/enrollments/{enrollment_id}/subscription", headers=headers)
    assert response.status_code == 200
    assert response.json()["id"] == str(subscription_id)

    writes = (
        client.post(f"/api/v1/enrollments/{enrollment_id}/subscription", headers=headers),
        client.patch(
            f"/api/v1/subscriptions/{subscription_id}/status",
            headers=headers,
            json={"status": "cancelled"},
        ),
        client.post(f"/api/v1/subscriptions/{subscription_id}/generate-link", headers=headers),
    )
    for write in writes:
        assert write.status_code == 409
        assert write.json()["detail"]["reason_code"] == reason_code
    with Session(engine) as session:
        subscription = session.get(Subscription, subscription_id)
        assert subscription.status == SubscriptionStatus.ACTIVE
        assert subscription.next_billing_date == date(2026, 10, 31)


def test_missing_subscription_and_enrollment_still_return_not_found(client, headers):
    assert client.get(f"/api/v1/enrollments/{uuid4()}/subscription", headers=headers).status_code == 404
    assert client.post(f"/api/v1/enrollments/{uuid4()}/subscription", headers=headers).status_code == 404
    assert client.patch(
        f"/api/v1/subscriptions/{uuid4()}/status",
        headers=headers,
        json={"status": "cancelled"},
    ).status_code == 404


def test_legacy_advancement_helper_never_advances_floor_history():
    enrollment_id, subscription_id = historical_subscription(ProductType.WOLVS_FLOOR)
    with Session(engine) as session:
        advance_subscription_if_recurring(session, enrollment_id)
        session.commit()
        subscription = session.get(Subscription, subscription_id)
        assert subscription.next_billing_date == date(2026, 10, 31)
        assert subscription.status == SubscriptionStatus.ACTIVE
