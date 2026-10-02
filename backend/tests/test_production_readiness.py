"""Configuration, readiness and error boundary regressions."""
import pytest
from pydantic import ValidationError
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine

from app.core.config import Settings
from app.core.deps import get_session
from app.main import app
from tests.auth_helpers import app_client


def production(**overrides):
    values = dict(ENVIRONMENT='production', DATABASE_URL='postgresql+psycopg://host/db',
                  APP_ORIGIN='https://app.wolvstreet.com',
                  LOGIN_THROTTLE_SECRET='aB3cD4eF5gH6iJ7kL8mN9oP0qR1sT2uV',
                  TRUSTED_PROXIES='10.0.0.0/8')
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
        yield app_client()
    finally:
        app.dependency_overrides.clear()
        engine.dispose()


@pytest.mark.parametrize('override', [
    {'DATABASE_URL': 'sqlite://'},
    {'LOGIN_THROTTLE_SECRET': ''}, {'LOGIN_THROTTLE_SECRET': 'testsecret'},
    {'LOGIN_THROTTLE_SECRET': 'local-development-only-change-before-deployment'},
    {'LOGIN_THROTTLE_SECRET': 'a' * 40},
    {'APP_ORIGIN': 'http://app.wolvstreet.com'}, {'APP_ORIGIN': 'https://localhost'},
    {'APP_ORIGIN': 'https://app.wolvstreet.com/'}, {'APP_ORIGIN': 'https://app.wolvstreet.com/path'},
    {'APP_ORIGIN': 'https://app.wolvstreet.com:443'}, {'APP_ORIGIN': 'https://App.Wolvstreet.com'},
    {'APP_ORIGIN': 'https://*.wolvstreet.com'}, {'APP_ORIGIN': 'https://user@app.wolvstreet.com'},
    {'APP_ORIGIN': 'null'}, {'APP_ORIGIN': ''},
    {'TRUSTED_PROXIES': '0.0.0.0/0'}, {'TRUSTED_PROXIES': '::/0'}, {'TRUSTED_PROXIES': 'not-a-network'},
    {'LOGIN_THROTTLE_WINDOW_SECONDS': 0}, {'LOGIN_THROTTLE_MAX_ATTEMPTS_PER_IDENTIFIER': 0},
    {'LOGIN_THROTTLE_MAX_ATTEMPTS_PER_IP': 0}, {'TRUSTED_HOSTS': '*'},
])
def test_unsafe_production_config_rejected(override):
    with pytest.raises(ValidationError):
        production(**override)


def test_production_requires_an_explicit_app_origin(monkeypatch):
    monkeypatch.delenv('APP_ORIGIN')
    values = dict(ENVIRONMENT='production', DATABASE_URL='postgresql+psycopg://host/db',
                  LOGIN_THROTTLE_SECRET='aB3cD4eF5gH6iJ7kL8mN9oP0qR1sT2uV')
    with pytest.raises(ValidationError):
        Settings(_env_file=None, **values)  # the development default must not reach production


def test_explicit_production_config():
    settings = production()
    assert settings.APP_ORIGIN == 'https://app.wolvstreet.com' and settings.app_host == 'app.wolvstreet.com'
    assert [str(network) for network in settings.trusted_proxy_networks] == ['10.0.0.0/8']
    assert 'LOGIN_THROTTLE_SECRET' not in repr(settings) and 'aB3cD4' not in repr(settings)


def test_development_defaults_to_the_vite_proxy_origin(monkeypatch):
    monkeypatch.delenv('APP_ORIGIN')
    settings = Settings(_env_file=None, DATABASE_URL='sqlite://', LOGIN_THROTTLE_SECRET='dev-only')
    assert settings.APP_ORIGIN == 'http://localhost:5174' and settings.app_host == 'localhost:5174'
    assert settings.trusted_proxy_networks == []


def test_every_environment_requires_a_throttle_secret():
    with pytest.raises(ValidationError):
        Settings(_env_file=None, DATABASE_URL='sqlite://', LOGIN_THROTTLE_SECRET='  ')


def test_readiness_and_safe_errors(client, caplog):
    assert client.get('/api/v1/health').json() == {'status': 'ok'}
    assert client.get('/api/v1/ready').json() == {'status': 'ready'}

    class BrokenSession:
        def exec(self, *args, **kwargs): raise RuntimeError('private-database-value')
        execute = get = commit = exec
    client.app.dependency_overrides[get_session] = lambda: BrokenSession()
    response = client.get('/api/v1/ready')
    assert response.status_code == 503
    assert response.json() == {'status': 'unavailable'}
    assert 'private-database-value' not in response.text
    response = client.post('/api/v1/auth/login', json={'email': 'someone@example.com', 'password': 'secret-value'})
    assert response.status_code == 500
    assert 'set-cookie' not in response.headers and 'access-control-allow-origin' not in response.headers
    assert 'private-database-value' not in response.text + caplog.text
    assert 'secret-value' not in caplog.text
