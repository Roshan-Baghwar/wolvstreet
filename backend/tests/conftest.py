"""Unit tests must never inherit deployment credentials."""
import os
from pathlib import Path

from dotenv import dotenv_values
import pytest


file_mode = dotenv_values(Path(__file__).resolve().parents[1] / '.env').get('ENVIRONMENT', '')
if any(mode in {'production', 'staging'} for mode in (os.getenv('ENVIRONMENT', ''), file_mode)):
    pytest.exit('Refusing pytest in a production/staging environment. Use a dedicated test checkout.', returncode=2)

os.environ.update({
    'ENVIRONMENT': 'test',
    'DATABASE_URL': 'sqlite://',
    # The application host as the browser sees it (D-40); tests/auth_helpers.py
    # drives the API from this origin.
    'APP_ORIGIN': 'https://app.wolvstreet.test',
    'LOGIN_THROTTLE_SECRET': 'test-only-login-throttle-key',
    'TRUSTED_HOSTS': '',
    'TRUSTED_PROXIES': '',
    'BREACHED_PASSWORD_CHECK': 'disabled',
    'TERMS_OF_SERVICE_VERSION': 'terms-test-1',
    'PRIVACY_POLICY_VERSION': 'privacy-test-1',
    # The published Academy participation-policy version (OQ-4, §9.9.3).
    'ACADEMY_PARTICIPATION_POLICY_VERSION': 'policy-test-1',
})
