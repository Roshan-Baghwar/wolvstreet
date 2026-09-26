"""Opt-in integration check: python -m app.scripts.verify_database_bootstrap.

Uses configured PostgreSQL only for read-only comparison and an unchanged-head
upgrade. Creates and always drops its own uniquely named temporary database.
Requires CREATEDB on the configured account; never drops the configured database.
"""
import os
import subprocess
import sys
from unittest.mock import patch
from uuid import uuid4
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from datetime import date, datetime
from decimal import Decimal

from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import make_url
from sqlmodel import SQLModel, Session, select

from app import models
from app.core.config import get_settings
from app.core.security import verify_password
from app.scripts.bootstrap_database import bootstrap_database, migration_head, BACKEND


def inventory(engine):
    inspector = inspect(engine)
    return {name: sorted((c['name'], str(c['type']), c['nullable']) for c in inspector.get_columns(name))
            for name in inspector.get_table_names()}


def alembic(url, *args):
    env = {**os.environ, 'DATABASE_URL': url}
    subprocess.run([sys.executable, '-m', 'alembic', *args], cwd=BACKEND, env=env, check=True)


def _expect_policy_error(call, reason_code: str) -> None:
    from fastapi import HTTPException

    try:
        call()
    except HTTPException as exc:
        assert exc.status_code == 409 and exc.detail["reason_code"] == reason_code
    else:
        raise AssertionError(f"Expected product-policy rejection: {reason_code}")


def verify_payment_locks(engine):
    from app.api.routes.enrollments import update_enrollment_status
    from app.api.routes.payments import create_payment
    from app.api.routes.subscriptions import create_subscription
    from app.api.routes.academy_billing import record_manual_academy_settlement
    from app.schemas.enrollment import EnrollmentStatusUpdateRequest
    from app.schemas.payment import PaymentCreateRequest
    from app.schemas.academy_billing import ManualAcademySettlementRequest
    from app.services.academy_billing import create_academy_order
    from app.services.enrollment_activation import activate_if_eligible
    from app.core.product_operations import require_billing_purpose
    from app.models.enums import (
        BillingCycle,
        BillingOrderPurpose,
        ConsentDocumentType,
        ConsentArtifactSecurityStatus,
        ConsentStatus,
        ConsentTemplateStatus,
        EnrollmentStatus,
        PaymentSource,
        PaymentStatus,
        ProductType,
        SubscriptionStatus,
    )
    with Session(engine) as session:
        admin = models.UserAccount(email='concurrency-admin@example.com', hashed_password='x', full_name='Concurrency Admin')
        student = models.Student(full_name='Concurrency Test', email='concurrency@example.com', phone='1')
        product = models.Product(name='Concurrency Academy', type=ProductType.ACADEMY, billing_cycle=BillingCycle.ONE_TIME, duration_months=3, price=Decimal('100'))
        session.add_all([admin, student, product]); session.commit()
        enrollment = models.Enrollment(student_id=student.id, product_id=product.id, fee_amount=product.price)
        session.add(enrollment); session.commit(); eid, admin_id = enrollment.id, admin.id
        for kind in (
            ConsentDocumentType.ENROLLMENT_AGREEMENT,
            ConsentDocumentType.RISK_DISCLOSURE,
            ConsentDocumentType.PROGRAMME_POLICIES,
        ):
            template = models.ConsentTemplateVersion(document_type=kind, title=f'Disposable {kind.value}', version='bootstrap-verifier', status=ConsentTemplateStatus.RETIRED, is_legacy_placeholder=False)
            session.add(template); session.flush()
            consent = models.LegalConsent(enrollment_id=eid, document_type=kind, template_version_id=template.id, status=ConsentStatus.VERIFIED)
            session.add(consent); session.flush()
            session.add(models.ConsentArtifact(consent_id=consent.id, storage_key=f"verifier/{consent.id}.pdf", original_name="synthetic.pdf", size_bytes=1, sha256="0" * 64, security_status=ConsentArtifactSecurityStatus.CLEAN, security_checked_at=datetime(2026, 9, 1)))
        session.commit()
    barrier = Barrier(2)
    def create_order(_):
        with Session(engine) as session:
            barrier.wait(timeout=10)
            order = create_academy_order(session, eid, admin_id)
            session.commit()
            return order.id
    with ThreadPoolExecutor(max_workers=2) as executor:
        order_ids = list(executor.map(create_order, range(2)))
    assert order_ids[0] == order_ids[1], 'Concurrent creation produced duplicate Academy orders.'
    barrier = Barrier(2)
    def settle(reference):
        with Session(engine) as session:
            barrier.wait(timeout=10)
            admin = session.get(models.UserAccount, admin_id)
            result = record_manual_academy_settlement(
                order_ids[0], ManualAcademySettlementRequest(external_reference=reference), session, admin,
            )
            return result.id
    with ThreadPoolExecutor(max_workers=2) as executor:
        settled_ids = list(executor.map(settle, ['UTR-CONCURRENT-A', 'UTR-CONCURRENT-B']))
    assert settled_ids[0] == settled_ids[1] == order_ids[0]
    with Session(engine) as session:
        paid = session.exec(select(models.Payment).where(models.Payment.enrollment_id == eid, models.Payment.status == PaymentStatus.PAID)).all()
        assert len(paid) == 1 and paid[0].billing_order_id == order_ids[0]
        assert session.get(models.Enrollment, eid).status.value == 'active'
        _expect_policy_error(
            lambda: create_payment(eid, PaymentCreateRequest(amount=Decimal('100')), session, None),
            'academy_billing_order_required',
        )

        # Representative historical Floor data is inserted directly only to
        # prove preservation/readability and rejection by every current write
        # path. It is not a supported provisioning path.
        floor_student = models.Student(full_name='Historical Floor', email='historical-floor@example.invalid', phone='2')
        floor_product = models.Product(
            name='Historical Floor', type=ProductType.WOLVS_FLOOR,
            billing_cycle=BillingCycle.MONTHLY, price=Decimal('1'),
        )
        session.add_all([floor_student, floor_product]); session.commit()
        floor_enrollment = models.Enrollment(
            student_id=floor_student.id, product_id=floor_product.id,
            fee_amount=floor_product.price, status=EnrollmentStatus.PENDING,
        )
        session.add(floor_enrollment); session.commit()
        floor_payment = models.Payment(
            enrollment_id=floor_enrollment.id, amount=Decimal('1'),
            source=PaymentSource.MANUAL, status=PaymentStatus.PENDING,
        )
        floor_subscription = models.Subscription(
            enrollment_id=floor_enrollment.id, status=SubscriptionStatus.ACTIVE,
            next_billing_date=date(2026, 10, 31),
        )
        session.add_all([floor_payment, floor_subscription]); session.commit()

        _expect_policy_error(
            lambda: create_payment(
                floor_enrollment.id, PaymentCreateRequest(amount=Decimal('1')), session, admin,
            ),
            'floor_billing_not_available',
        )
        _expect_policy_error(
            lambda: create_subscription(floor_enrollment.id, session, admin),
            'floor_subscription_not_available',
        )
        _expect_policy_error(
            lambda: update_enrollment_status(
                floor_enrollment.id,
                EnrollmentStatusUpdateRequest(status=EnrollmentStatus.ACTIVE),
                session,
                admin,
            ),
            'floor_enrollment_not_available',
        )
        _expect_policy_error(
            lambda: require_billing_purpose(
                ProductType.WOLVS_FLOOR, BillingOrderPurpose.ACADEMY_COURSE_FEE,
            ),
            'floor_billing_not_available',
        )
        activation = activate_if_eligible(session, floor_enrollment.id)
        assert activation.activation_state == 'floor_activation_not_available'
        session.rollback()
        assert session.get(models.Enrollment, floor_enrollment.id).status == EnrollmentStatus.PENDING
        assert session.get(models.Payment, floor_payment.id).status == PaymentStatus.PENDING
        assert session.get(models.Subscription, floor_subscription.id).status == SubscriptionStatus.ACTIVE
    print(
        'PostgreSQL product lockdown verified: concurrent Academy order/settlement produced one paid Payment, '
        'active generic Academy billing was rejected, and historical Floor rows stayed unchanged while all '
        'commercial writes were rejected.',
        flush=True,
    )


def main():
    url = make_url(get_settings().DATABASE_URL)
    if url.get_backend_name() != 'postgresql':
        raise RuntimeError('PostgreSQL required.')
    existing = create_engine(url)
    temporary_name = 'wolvs_bootstrap_test_' + uuid4().hex[:16]
    temporary_url = url.set(database=temporary_name).render_as_string(hide_password=False)
    control = create_engine(url.set(database='postgres'), isolation_level='AUTOCOMMIT')
    fresh = None
    created = False
    try:
        with existing.connect() as connection:
            assert connection.execute(text('SELECT version_num FROM alembic_version')).scalar_one() == migration_head(), 'Existing database must already be at the tested head.'
        before = inventory(existing)
        existing_url = url.render_as_string(hide_password=False)
        alembic(existing_url, 'current')
        alembic(existing_url, 'upgrade', 'head')
        alembic(existing_url, 'heads')
        assert inventory(existing) == before
        print('Existing database: unchanged schema; current/upgrade/heads passed.', flush=True)
        # The name is generated locally from a fixed prefix and UUID, never input.
        assert temporary_name.startswith('wolvs_bootstrap_test_') and temporary_name != url.database
        with control.connect() as connection:
            connection.exec_driver_sql(f'CREATE DATABASE "{temporary_name}" TEMPLATE template0')
        created = True
        bootstrap_database(temporary_url)
        fresh = create_engine(temporary_url)
        with fresh.connect() as connection:
            differences = compare_metadata(MigrationContext.configure(connection), SQLModel.metadata)
            assert not differences, repr(differences)
        actual = inventory(fresh)
        assert set(actual) == set(before), 'Table inventory differs from development database.'
        print(f'Fresh database: {len(actual)} tables; model columns, types, indexes, foreign keys and unique constraints match.', flush=True)
        column_differences = [name for name in actual if actual[name] != before[name]]
        print(f'Existing/fresh column inventory differences: {column_differences}', flush=True)
        alembic(temporary_url, 'upgrade', 'head')
        alembic(temporary_url, 'current')
        alembic(temporary_url, 'heads')
        try:
            bootstrap_database(temporary_url)
        except RuntimeError as exc:
            assert 'not empty' in str(exc)
        else:
            raise AssertionError('Populated database bootstrap was not refused.')
        from app.scripts import create_admin
        password = uuid4().hex
        with patch.object(create_admin.settings, 'DATABASE_URL', temporary_url), patch('builtins.input', side_effect=['bootstrap-test@example.com', 'Bootstrap Test']), patch.object(create_admin.getpass, 'getpass', return_value=password):
            create_admin.main()
        with Session(fresh) as session:
            admin = session.exec(select(models.UserAccount).where(models.UserAccount.email == 'bootstrap-test@example.com')).one()
            assert verify_password(password, admin.hashed_password) and admin.is_active
        print('Admin creation and password verification passed; populated bootstrap refused.', flush=True)
        verify_payment_locks(fresh)
    finally:
        if fresh is not None:
            fresh.dispose()
        existing.dispose()
        if created:
            with control.connect() as connection:
                connection.execute(text('SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname=:name AND pid<>pg_backend_pid()'), {'name': temporary_name})
                connection.exec_driver_sql(f'DROP DATABASE "{temporary_name}"')
            print(f'Temporary database removed: {temporary_name}', flush=True)
        control.dispose()


if __name__ == '__main__':
    main()
