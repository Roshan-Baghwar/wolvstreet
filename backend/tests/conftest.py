"""Unit tests must never inherit deployment credentials or storage paths."""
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
    'JWT_SECRET_KEY': 'testsecret',
    'RAZORPAY_KEY_ID': '',
    'RAZORPAY_KEY_SECRET': '',
    'RAZORPAY_WEBHOOK_SECRET': 'test-webhook-secret',
    'CONSENT_STORAGE_ROOT': 'storage/test-consents',
    'CONSENT_QUARANTINE_ROOT': 'storage/test-consent-quarantine',
    'CONSENT_MALWARE_SCANNER_MODE': 'test_fake',
    'TRUSTED_HOSTS': '',
    'CORS_ORIGINS': 'http://localhost:5173,http://localhost:5174',
})
