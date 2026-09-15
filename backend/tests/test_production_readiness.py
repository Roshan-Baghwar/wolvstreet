"""Configuration, token, error and signed-payment boundary regressions."""
import hashlib
import hmac
import json
from uuid import UUID

import pytest
from jose import jwt
from pydantic import ValidationError
from sqlmodel import Session

from app.core.config import Settings, get_settings
from app.core.deps import get_session
from app.core.security import decode_access_token
from app.models import Payment
from app.models.enums import PaymentSource, PaymentStatus
from tests.test_release_repairs import repair  # noqa: F401 -- shared isolated fixture


def production(tmp_path, **overrides):
    values = dict(ENVIRONMENT='production', DATABASE_URL='postgresql+psycopg://host/db',
                  JWT_SECRET_KEY='aB3cD4eF5gH6iJ7kL8mN9oP0qR1sT2uV',
                  CORS_ORIGINS='https://admin.example.com,https://staff.example.com',
                  CONSENT_STORAGE_ROOT=str(tmp_path / 'clean'), CONSENT_QUARANTINE_ROOT=str(tmp_path / 'quarantine'),
                  CONSENT_MALWARE_SCANNER_MODE='clamav', CLAMAV_HOST='clamav.internal', RAZORPAY_KEY_ID='',
                  RAZORPAY_KEY_SECRET='', RAZORPAY_WEBHOOK_SECRET='')
    return Settings(_env_file=None, **(values | overrides))


@pytest.mark.parametrize('override', [
    {'DATABASE_URL': 'sqlite://'}, {'JWT_SECRET_KEY': 'testsecret'},
    {'JWT_SECRET_KEY': 'local-development-only-change-before-deployment'},
    {'CORS_ORIGINS': '*'}, {'CORS_ORIGINS': 'http://admin.example.com'},
    {'CORS_ORIGINS': 'https://admin.example.com/path'}, {'CORS_ORIGINS': ''},
    {'CONSENT_STORAGE_ROOT': 'relative'}, {'CONSENT_QUARANTINE_ROOT': 'relative'},
    {'CONSENT_QUARANTINE_ROOT': None}, {'CONSENT_MALWARE_SCANNER_MODE': 'structural_only'},
    {'ACCESS_TOKEN_EXPIRE_MINUTES': 0},
    {'JWT_ALGORITHM': 'HS512'}, {'TRUSTED_HOSTS': '*'},
    {'RAZORPAY_KEY_ID': 'rzp_test_example'},
])
def test_unsafe_production_config_rejected(tmp_path, override):
    with pytest.raises(ValidationError):
        production(tmp_path, **override)


def test_explicit_production_config(tmp_path):
    assert len(production(tmp_path).cors_origins_list) == 2


@pytest.mark.parametrize('claims', [{'sub': 'missing-exp'}, {'exp': 9999999999},
                                  {'sub': [], 'exp': 9999999999}, {'sub': 'expired', 'exp': 1},
                                  {'sub': 'invalid', 'exp': []}, {'sub': 'invalid', 'exp': None}])
def test_invalid_token_claims_rejected(claims):
    token = jwt.encode(claims, get_settings().JWT_SECRET_KEY, algorithm='HS256')
    assert decode_access_token(token) is None


def send(client, payload):
    body = json.dumps(payload).encode()
    signature = hmac.new(get_settings().RAZORPAY_WEBHOOK_SECRET.encode(), body, hashlib.sha256).hexdigest()
    return client.post('/api/v1/webhooks/razorpay', content=body,
                       headers={'X-Razorpay-Signature': signature, 'Content-Type': 'application/json'})


@pytest.mark.parametrize('payload', [None, [], {'event': []}, {'event': 'payment_link.paid', 'payload': []}])
def test_signed_malformed_webhook_is_400(repair, payload):
    client, _, _ = repair
    assert send(client, payload).status_code == 400


def test_signed_unknown_webhook_event_is_ignored(repair):
    client, _, _ = repair
    response = send(client, {'event': 'order.paid', 'payload': {}})
    assert response.status_code == 200
    assert response.json() == {'status': 'ignored', 'event': 'order.paid'}


@pytest.mark.parametrize('change', ['amount', 'currency', 'link', 'manual', 'float', 'payment'])
def test_webhook_rejects_mismatches_without_mutation(repair, change):
    client, engine, ids = repair
    with Session(engine) as session:
        payment = Payment(enrollment_id=UUID(ids['enrollment']), amount=100,
                          source=PaymentSource.MANUAL if change == 'manual' else PaymentSource.GATEWAY_LINK,
                          gateway_order_id='plink_expected')
        session.add(payment); session.commit(); payment_id = payment.id
    entity = {'id': 'pay_expected', 'amount': 10000, 'currency': 'INR'}
    link = {'id': 'plink_expected', 'notes': {'payment_id': str(payment_id)}}
    if change in {'amount', 'currency'}: entity.pop(change)
    if change == 'float': entity['amount'] = 10000.9
    if change == 'link': link['id'] = 'plink_wrong'
    if change == 'payment': entity.pop('id')
    response = send(client, {'event': 'payment_link.paid', 'payload': {
        'payment_link': {'entity': link}, 'payment': {'entity': entity}}})
    assert response.status_code in {400, 409}
    with Session(engine) as session:
        assert session.get(Payment, payment_id).status == PaymentStatus.PENDING


def test_readiness_and_safe_errors(repair, caplog):
    client, _, _ = repair
    assert client.get('/api/v1/health').status_code == 200
    assert client.get('/api/v1/ready').status_code == 200
    class BrokenSession:
        def exec(self, *args, **kwargs): raise RuntimeError('private-database-value')
        execute = exec
    client.app.dependency_overrides[get_session] = lambda: BrokenSession()
    response = client.get('/api/v1/ready')
    assert response.status_code == 503
    assert 'private-database-value' not in response.text
    response = client.get('/api/v1/students', headers={'Origin': 'http://localhost:5174'})
    assert response.status_code == 500
    assert response.headers['access-control-allow-origin'] == 'http://localhost:5174'
    assert 'private-database-value' not in response.text + caplog.text


@pytest.mark.parametrize('model,values', [
    ('product', {'name': 'Academy', 'type': 'academy', 'price': '100.001', 'billing_cycle': 'one_time', 'duration_months': 3}),
    ('payment', {'amount': '100.001'}),
    ('reward', {'amount_retained_by_wolvstreet': '100.001'}),
])
def test_fractional_paise_rejected(model, values):
    from app.schemas.product import ProductCreateRequest
    from app.schemas.payment import PaymentCreateRequest
    from app.schemas.reward import RewardCreateRequest
    with pytest.raises(ValidationError):
        {'product': ProductCreateRequest, 'payment': PaymentCreateRequest, 'reward': RewardCreateRequest}[model](**values)


def test_cors_allows_local_origin_only(repair):
    client, _, _ = repair
    for origin, allowed in [('http://localhost:5174', True), ('https://untrusted.example.com', False)]:
        response = client.options('/api/v1/auth/login', headers={'Origin': origin, 'Access-Control-Request-Method': 'POST'})
        assert ('access-control-allow-origin' in response.headers) == allowed


def test_captured_order_event_waits_for_canonical_link_event(repair):
    client, engine, ids = repair
    with Session(engine) as session:
        payment = Payment(enrollment_id=UUID(ids['enrollment']), amount=100,
                          source=PaymentSource.GATEWAY_LINK, gateway_order_id='plink_expected')
        session.add(payment); session.commit(); payment_id = payment.id
    response = send(client, {'event': 'payment.captured', 'payload': {'payment': {'entity': {
        'id': 'pay_expected', 'order_id': 'order_different_namespace', 'amount': 10000,
        'currency': 'INR', 'notes': {'payment_id': str(payment_id)}}}}})
    assert response.status_code == 409
    assert response.json()['detail']['reason_code'] == 'academy_billing_order_required'
    with Session(engine) as session:
        assert session.get(Payment, payment_id).status == PaymentStatus.PENDING
