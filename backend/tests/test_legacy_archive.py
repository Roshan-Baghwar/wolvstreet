"""Batch 5A retirement contract and read-only archive regressions."""
import hashlib
import hmac
import json
from datetime import date
from decimal import Decimal
from pathlib import Path
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine, select

from app.core.deps import get_current_admin, get_session
from app.main import app
from app.models import Cohort, Enrollment, EvaluationAttempt, EvaluationCycle, EvaluationRetryPayment, Product, Reward, Student
from app.models.enums import BillingCycle, EnrollmentStatus, EvaluationPhase, EvaluationRetryPaymentStatus, EvaluationStatus, PaymentSource, ProductType


@pytest.fixture
def legacy(monkeypatch):
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    SQLModel.metadata.create_all(engine)
    def sessions():
        with Session(engine) as session:
            yield session
    app.dependency_overrides[get_session] = sessions
    app.dependency_overrides[get_current_admin] = lambda: None
    monkeypatch.setattr("app.services.evaluation_lifecycle.academy_today", lambda: date(2026, 5, 1))
    with Session(engine) as session:
        student = Student(full_name="Archive Student", email="archive@example.com", phone="123")
        product = Product(name="Academy", type=ProductType.ACADEMY, price=Decimal("100"), billing_cycle=BillingCycle.ONE_TIME, duration_months=3)
        cohort = Cohort(name="Historic", city="Ranchi", start_date=date(2025, 1, 1), end_date=date(2025, 4, 1))
        session.add_all([student, product, cohort]); session.commit()
        enrollment = Enrollment(student_id=student.id, product_id=product.id, cohort_id=cohort.id, fee_amount=product.price, status=EnrollmentStatus.ACTIVE)
        session.add(enrollment); session.commit()
        cycle = EvaluationCycle(enrollment_id=enrollment.id, cycle_number=1, opportunity_number=1)
        session.add(cycle); session.commit()
        attempt = EvaluationAttempt(enrollment_id=enrollment.id, evaluation_cycle_id=cycle.id, phase=EvaluationPhase.WOLVS_PRE_EVALUATION, status=EvaluationStatus.FAILED, account_provider="must-not-leak", notes="private")
        payment = EvaluationRetryPayment(enrollment_id=enrollment.id, opportunity_number=1, amount=Decimal("15000"), source=PaymentSource.GATEWAY_LINK, gateway_order_id="plink_legacy")
        reward = Reward(evaluation_cycle_id=cycle.id, amount_to_student=Decimal("50000"), amount_retained_by_wolvstreet=Decimal("0"))
        session.add_all([attempt, payment, reward]); session.commit()
        ids = {"student": str(student.id), "enrollment": str(enrollment.id), "cycle": str(cycle.id), "attempt": str(attempt.id), "payment": str(payment.id), "reward": str(reward.id)}
    with TestClient(app) as client:
        yield client, engine, ids
    app.dependency_overrides.clear(); engine.dispose()


MUTATIONS = [
    ("post", "/enrollments/{enrollment}/evaluation-opportunities/2/payment", None, "legacy_evaluation_payment_retired"),
    ("post", "/enrollments/{enrollment}/evaluation-opportunities/2/cycle", None, "legacy_evaluation_domain_retired"),
    ("post", "/enrollments/{enrollment}/evaluation-cycles", {"enrollment_id": "{enrollment}", "opportunity_number": 2}, "legacy_evaluation_domain_retired"),
    ("post", "/evaluation-cycles/{cycle}/evaluations", {"phase": "wolvs_final_evaluation"}, "legacy_evaluation_domain_retired"),
    ("patch", "/evaluations/{attempt}/status", {"status": "passed"}, "legacy_evaluation_domain_retired"),
    ("post", "/evaluation-cycles/{cycle}/retry-payment", None, "legacy_evaluation_payment_retired"),
    ("patch", "/evaluation-payments/{payment}/status", {"status": "paid"}, "legacy_evaluation_payment_retired"),
    ("post", "/evaluation-cycles/{cycle}/reward", {"amount_to_student": "50000", "amount_retained_by_wolvstreet": "0"}, "legacy_reward_domain_retired"),
    ("patch", "/rewards/{reward}/disburse", {}, "legacy_reward_domain_retired"),
]


@pytest.mark.parametrize("method,path,body,code", MUTATIONS)
def test_every_legacy_mutation_returns_stable_gone(legacy, method, path, body, code):
    client, _, ids = legacy
    path = path.format(**ids)
    if body:
        body = {key: value.format(**ids) if isinstance(value, str) else value for key, value in body.items()}
    response = getattr(client, method)("/api/v1" + path, json=body)
    assert response.status_code == 410
    assert response.json()["detail"] == {"reason_code": code, "message": response.json()["detail"]["message"], "legacy": True, "read_only": True}


@pytest.mark.parametrize("method,path,body,code", MUTATIONS)
def test_retired_mutations_never_change_historical_counts(legacy, method, path, body, code):
    client, engine, ids = legacy
    with Session(engine) as session:
        before = tuple(len(session.exec(select(model)).all()) for model in (EvaluationCycle, EvaluationAttempt, EvaluationRetryPayment, Reward))
    path = path.format(**ids)
    if body: body = {key: value.format(**ids) if isinstance(value, str) else value for key, value in body.items()}
    getattr(client, method)("/api/v1" + path, json=body)
    with Session(engine) as session:
        after = tuple(len(session.exec(select(model)).all()) for model in (EvaluationCycle, EvaluationAttempt, EvaluationRetryPayment, Reward))
    assert after == before


ARCHIVE_PATHS = ["evaluation-cycles", "evaluation-cycles/{cycle}", "rewards", "rewards/{reward}", "evaluation-payments", "evaluation-payments/{payment}"]


@pytest.mark.parametrize("resource", ["evaluation-cycles", "rewards", "evaluation-payments"])
def test_archive_missing_detail_returns_404(legacy, resource):
    client, _, _ = legacy
    assert client.get(f"/api/v1/admin/legacy/{resource}/00000000-0000-0000-0000-000000000000").status_code == 404


@pytest.mark.parametrize("path", ARCHIVE_PATHS)
def test_archive_endpoints_are_admin_authenticated(legacy, path):
    client, _, ids = legacy
    app.dependency_overrides.pop(get_current_admin)
    assert client.get("/api/v1/admin/legacy/" + path.format(**ids)).status_code == 401


@pytest.mark.parametrize("path", ARCHIVE_PATHS)
def test_archive_endpoints_expose_read_only_metadata(legacy, path):
    client, _, ids = legacy
    data = client.get("/api/v1/admin/legacy/" + path.format(**ids)).json()
    assert data["legacy"] is True and data["read_only"] is True


@pytest.mark.parametrize("field", ["account_provider", "account_size", "notes", "credentials", "password", "api_key"])
def test_archive_does_not_expose_sensitive_operational_fields(legacy, field):
    client, _, _ = legacy
    body = json.dumps(client.get("/api/v1/admin/legacy/evaluation-cycles").json())
    assert field not in body


@pytest.mark.parametrize("query,total", [
    ("", 1), ("?historical_status=failed", 1), ("?historical_status=passed", 0),
    ("?limit=1&offset=0", 1), ("?offset=1", 1),
])
def test_cycle_archive_filters_and_pagination(legacy, query, total):
    client, _, _ = legacy
    data = client.get("/api/v1/admin/legacy/evaluation-cycles" + query).json()
    assert data["total"] == total
    if "offset=1" in query: assert data["items"] == []


@pytest.mark.parametrize("status,expected", [("pending", 1), ("paid", 0), ("failed", 0), ("refunded", 0)])
def test_legacy_payment_status_filter(legacy, status, expected):
    client, _, _ = legacy
    assert client.get(f"/api/v1/admin/legacy/evaluation-payments?status={status}").json()["total"] == expected


def _webhook(client, payment_id, amount=1500000, currency="INR"):
    body = json.dumps({"event": "payment_link.paid", "payload": {"payment_link": {"entity": {"id": "plink_legacy", "notes": {"payment_id": payment_id}, "amount": amount, "currency": currency}}, "payment": {"entity": {"id": "pay_legacy", "amount": amount, "currency": currency}}}}).encode()
    signature = hmac.new(b"test-webhook-secret", body, hashlib.sha256).hexdigest()
    return client.post("/api/v1/webhooks/razorpay", content=body, headers={"Content-Type": "application/json", "X-Razorpay-Signature": signature})


def test_valid_legacy_webhook_preserves_payment_truth_only(legacy):
    client, engine, ids = legacy
    response = _webhook(client, ids["payment"])
    assert response.status_code == 200
    assert response.json()["reason_code"] == "legacy_reconciliation_required"
    assert response.json()["lifecycle_advanced"] is False
    with Session(engine) as session:
        assert session.get(EvaluationRetryPayment, UUID(ids["payment"])).status == EvaluationRetryPaymentStatus.PAID
        assert len(session.exec(select(EvaluationCycle)).all()) == 1
        assert len(session.exec(select(Reward)).all()) == 1
        assert session.get(Enrollment, UUID(ids["enrollment"])).status == EnrollmentStatus.ACTIVE


def test_duplicate_legacy_webhook_is_idempotent(legacy):
    client, _, ids = legacy
    assert _webhook(client, ids["payment"]).json()["status"] == "processed"
    assert _webhook(client, ids["payment"]).json()["status"] == "already_processed"


def test_legacy_webhook_invalid_signature_is_rejected(legacy):
    client, engine, ids = legacy
    body = json.dumps({"event": "payment_link.paid", "payload": {}}).encode()
    assert client.post("/api/v1/webhooks/razorpay", content=body, headers={"X-Razorpay-Signature": "invalid"}).status_code == 400
    with Session(engine) as session: assert session.get(EvaluationRetryPayment, UUID(ids["payment"])).status == EvaluationRetryPaymentStatus.PENDING


@pytest.mark.parametrize("amount,currency", [(1499999, "INR"), (1500001, "INR"), (1500000, "USD")])
def test_legacy_webhook_rejects_financial_mismatch(legacy, amount, currency):
    client, engine, ids = legacy
    assert _webhook(client, ids["payment"], amount, currency).status_code == 400
    with Session(engine) as session: assert session.get(EvaluationRetryPayment, UUID(ids["payment"])).status == EvaluationRetryPaymentStatus.PENDING


@pytest.mark.parametrize("needle", ["BEFORE INSERT OR UPDATE OR DELETE", "evaluationcycle", "reward", "ERRCODE = '55000'", "down_revision = \"8b6e1d4f2a90\""])
def test_migration_contains_postgresql_read_only_guards(needle):
    migration = Path("alembic/versions/5c7d9e2a4b61_archive_legacy_evaluation_reward.py").read_text()
    assert needle in migration


@pytest.mark.parametrize("route", ["/api/v1/enrollments/{enrollment_id}/evaluation-lifecycle", "/api/v1/admin/evaluations", "/api/v1/admin/finance/rewards"])
def test_legacy_openapi_routes_are_deprecated(route):
    operation = app.openapi()["paths"][route]
    assert next(iter(operation.values()))["deprecated"] is True
