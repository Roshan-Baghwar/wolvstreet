"""Configuration, token, readiness, error and CORS boundary regressions."""
import pytest
from fastapi.testclient import TestClient
from jose import jwt
from pydantic import ValidationError
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine

from app.core.config import Settings, get_settings
from app.core.deps import get_session
from app.core.security import decode_access_token
from app.main import app


def production(**overrides):
    values = dict(ENVIRONMENT='production', DATABASE_URL='postgresql+psycopg://host/db',
                  JWT_SECRET_KEY='aB3cD4eF5gH6iJ7kL8mN9oP0qR1sT2uV',
                  CORS_ORIGINS='https://admin.example.com,https://staff.example.com')
    return Settings(_env_file=None, **(values | overrides))


@pytest.fixture
def client():
    engine = create_engine('sqlite://', connect_args={'check_same_thread': False}, poolclass=StaticPool)
    SQLModel.metadata.create_all(engine)

    def override():
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_session] = override
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()
        engine.dispose()


@pytest.mark.parametrize('override', [
    {'DATABASE_URL': 'sqlite://'}, {'JWT_SECRET_KEY': 'testsecret'},
    {'JWT_SECRET_KEY': 'local-development-only-change-before-deployment'},
    {'CORS_ORIGINS': '*'}, {'CORS_ORIGINS': 'http://admin.example.com'},
    {'CORS_ORIGINS': 'https://admin.example.com/path'}, {'CORS_ORIGINS': ''},
    {'ACCESS_TOKEN_EXPIRE_MINUTES': 0},
    {'JWT_ALGORITHM': 'HS512'}, {'TRUSTED_HOSTS': '*'},
])
def test_unsafe_production_config_rejected(override):
    with pytest.raises(ValidationError):
        production(**override)


def test_explicit_production_config():
    assert len(production().cors_origins_list) == 2


@pytest.mark.parametrize('claims', [{'sub': 'missing-exp'}, {'exp': 9999999999},
                                  {'sub': [], 'exp': 9999999999}, {'sub': 'expired', 'exp': 1},
                                  {'sub': 'invalid', 'exp': []}, {'sub': 'invalid', 'exp': None}])
def test_invalid_token_claims_rejected(claims):
    token = jwt.encode(claims, get_settings().JWT_SECRET_KEY, algorithm='HS256')
    assert decode_access_token(token) is None


def test_readiness_and_safe_errors(client, caplog):
    assert client.get('/api/v1/health').json() == {'status': 'ok'}
    assert client.get('/api/v1/ready').json() == {'status': 'ready'}

    class BrokenSession:
        def exec(self, *args, **kwargs): raise RuntimeError('private-database-value')
        execute = get = exec
    client.app.dependency_overrides[get_session] = lambda: BrokenSession()
    response = client.get('/api/v1/ready')
    assert response.status_code == 503
    assert response.json() == {'status': 'unavailable'}
    assert 'private-database-value' not in response.text
    response = client.post('/api/v1/auth/login', json={'email': 'someone@example.com', 'password': 'secret-value'},
                           headers={'Origin': 'http://localhost:5174'})
    assert response.status_code == 500
    assert response.headers['access-control-allow-origin'] == 'http://localhost:5174'
    assert 'private-database-value' not in response.text + caplog.text
    assert 'secret-value' not in caplog.text


def test_cors_allows_local_origin_only(client):
    for origin, allowed in [('http://localhost:5174', True), ('https://untrusted.example.com', False)]:
        response = client.options('/api/v1/auth/login', headers={'Origin': origin, 'Access-Control-Request-Method': 'POST'})
        assert ('access-control-allow-origin' in response.headers) == allowed
