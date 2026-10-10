"""Academy participation-policy configuration and discovery (OQ-4, Backend
Slice A; Academy spec §9.9.3–§9.9.4).

Discovery fails closed while no version is published and returns the
configured identifier exactly. A ``draft-`` identifier is accepted only when
ENVIRONMENT is explicitly development or test. That check guards the
environment label only; database isolation for draft mode is a deployment
invariant (§9.9.3, point 7) and is not tested here.
"""
import pytest
from pydantic import ValidationError

from app.core.config import Settings, get_settings
from tests.auth_helpers import app_client


POLICY_URL = "/api/v1/academy/participation-policy"
UNAVAILABLE = {"detail": {"code": "academy_registration_unavailable",
                          "message": "Academy registration is not available yet."}}
DRAFT_REFUSAL = "requires ENVIRONMENT to be explicitly set to development or test"
WHITESPACE_REFUSAL = "must not be blank or have leading or trailing whitespace"


def settings(**overrides) -> Settings:
    values = dict(ENVIRONMENT="test", DATABASE_URL="sqlite://", LOGIN_THROTTLE_SECRET="test-only-secret")
    return Settings(_env_file=None, **(values | overrides))


def production(**overrides) -> Settings:
    values = dict(ENVIRONMENT="production", DATABASE_URL="postgresql+psycopg://host/db",
                  APP_ORIGIN="https://app.wolvstreet.com",
                  LOGIN_THROTTLE_SECRET="aB3cD4eF5gH6iJ7kL8mN9oP0qR1sT2uV", TRUSTED_PROXIES="10.0.0.0/8")
    return Settings(_env_file=None, **(values | overrides))


@pytest.fixture
def client():
    return app_client()


# --- Discovery ----------------------------------------------------------------------------

def test_unpublished_by_default_and_discovery_fails_closed(client, monkeypatch):
    monkeypatch.delenv("ACADEMY_PARTICIPATION_POLICY_VERSION")  # tests/conftest.py publishes one
    assert Settings(_env_file=None, DATABASE_URL="sqlite://",
                    LOGIN_THROTTLE_SECRET="test-only-secret").ACADEMY_PARTICIPATION_POLICY_VERSION == ""
    monkeypatch.setattr(get_settings(), "ACADEMY_PARTICIPATION_POLICY_VERSION", "")
    response = client.get(POLICY_URL)
    assert response.status_code == 503
    assert response.json() == UNAVAILABLE
    assert response.headers["cache-control"] == "no-store"
    assert "set-cookie" not in response.headers


@pytest.mark.parametrize("version", ["2026-11-01", "draft-2026-10-10", "v1 (en)", "x" * 64])
def test_discovery_returns_the_configured_version_exactly(client, monkeypatch, version):
    monkeypatch.setattr(get_settings(), "ACADEMY_PARTICIPATION_POLICY_VERSION", version)
    response = client.get(POLICY_URL)
    assert response.status_code == 200
    assert response.json() == {"policy": "academy_participation", "version": version}
    assert response.headers["cache-control"] == "no-store"
    assert "set-cookie" not in response.headers


def test_discovery_is_identity_free(client, monkeypatch):
    """No session is needed or read; a stray cookie changes nothing."""
    monkeypatch.setattr(get_settings(), "ACADEMY_PARTICIPATION_POLICY_VERSION", "2026-11-01")
    client.cookies.set("__Host-wolvstreet_session", "not-a-session")
    response = client.get(POLICY_URL)
    assert response.status_code == 200
    assert response.json() == {"policy": "academy_participation", "version": "2026-11-01"}


# --- Version validation -------------------------------------------------------------------

@pytest.mark.parametrize("version", [" ", "\t", " 2026-11-01", "2026-11-01 ", "2026-11-01\n", " 2026-11-01"])
def test_a_blank_or_padded_version_is_refused_not_trimmed(version):
    with pytest.raises(ValidationError, match=WHITESPACE_REFUSAL):
        settings(ACADEMY_PARTICIPATION_POLICY_VERSION=version)


def test_a_version_longer_than_64_characters_is_refused():
    with pytest.raises(ValidationError):
        settings(ACADEMY_PARTICIPATION_POLICY_VERSION="x" * 65)


@pytest.mark.parametrize("environment", ["development", "test", "staging", "production"])
def test_an_ordinary_version_is_accepted_in_every_environment(environment):
    build = production if environment in {"staging", "production"} else settings
    assert build(ENVIRONMENT=environment,
                 ACADEMY_PARTICIPATION_POLICY_VERSION="2026-11-01").ACADEMY_PARTICIPATION_POLICY_VERSION == "2026-11-01"


# --- Draft mode (§9.9.3) ------------------------------------------------------------------

@pytest.mark.parametrize("environment", ["development", "test"])
def test_a_draft_version_is_accepted_in_an_explicit_development_or_test_environment(environment):
    configured = settings(ENVIRONMENT=environment, ACADEMY_PARTICIPATION_POLICY_VERSION="draft-2026-10-10")
    assert configured.ACADEMY_PARTICIPATION_POLICY_VERSION == "draft-2026-10-10"


@pytest.mark.parametrize("environment", ["staging", "production"])
def test_a_draft_version_is_refused_in_staging_and_production(environment):
    with pytest.raises(ValidationError, match=DRAFT_REFUSAL):
        production(ENVIRONMENT=environment, ACADEMY_PARTICIPATION_POLICY_VERSION="draft-2026-10-10")


def test_the_default_environment_does_not_count_for_a_draft_version(monkeypatch):
    monkeypatch.delenv("ENVIRONMENT", raising=False)
    values = dict(DATABASE_URL="sqlite://", LOGIN_THROTTLE_SECRET="test-only-secret",
                  ACADEMY_PARTICIPATION_POLICY_VERSION="draft-2026-10-10")
    with pytest.raises(ValidationError, match=DRAFT_REFUSAL):
        Settings(_env_file=None, **values)
    assert Settings(_env_file=None, ENVIRONMENT="development", **values).ACADEMY_PARTICIPATION_POLICY_VERSION


@pytest.mark.parametrize("environment", ["", "qa", "Development", "TEST"])
def test_a_draft_version_is_refused_with_an_empty_or_unrecognized_environment(environment):
    with pytest.raises(ValidationError):
        settings(ENVIRONMENT=environment, ACADEMY_PARTICIPATION_POLICY_VERSION="draft-2026-10-10")


@pytest.mark.parametrize("version", ["Draft-2026-10-10", "DRAFT-2026-10-10", "draft2026", "my-draft-1"])
def test_the_draft_prefix_is_exact_and_case_sensitive(version):
    """Only the exact ``draft-`` prefix is a draft identifier; anything else is
    an ordinary identifier and is accepted in production."""
    assert production(ACADEMY_PARTICIPATION_POLICY_VERSION=version).ACADEMY_PARTICIPATION_POLICY_VERSION == version
