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
from decimal import Decimal

from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import make_url
from sqlmodel import SQLModel, Session, select

from app import models
from app.core.config import get_settings
from app.core.security import verify_password
from app.scripts.bootstrap_database import bootstrap_database, BASELINE, BACKEND


def inventory(engine):
    inspector = inspect(engine)
    return {name: sorted((c['name'], str(c['type']), c['nullable']) for c in inspector.get_columns(name))
            for name in inspector.get_table_names()}


def alembic(url, *args):
    env = {**os.environ, 'DATABASE_URL': url}
    subprocess.run([sys.executable, '-m', 'alembic', *args], cwd=BACKEND, env=env, check=True)


def verify_payment_locks(engine):
    from fastapi import HTTPException
    from app.api.routes.payments import create_payment, update_payment_status
    from app.schemas.payment import PaymentCreateRequest, PaymentStatusUpdateRequest
    from app.models.enums import ProductType, BillingCycle, ConsentDocumentType, ConsentStatus, ConsentTemplateStatus, PaymentStatus
    with Session(engine) as session:
        student = models.Student(full_name='Concurrency Test', email='concurrency@example.com', phone='1')
        product = models.Product(name='Concurrency Academy', type=ProductType.ACADEMY, billing_cycle=BillingCycle.ONE_TIME, duration_months=1, price=Decimal('100'))
        session.add_all([student, product]); session.commit()
        enrollment = models.Enrollment(student_id=student.id, product_id=product.id, fee_amount=product.price)
        session.add(enrollment); session.commit(); eid = enrollment.id
        for kind in (
            ConsentDocumentType.ENROLLMENT_AGREEMENT,
            ConsentDocumentType.RISK_DISCLOSURE,
            ConsentDocumentType.PROGRAMME_POLICIES,
        ):
            template = models.ConsentTemplateVersion(document_type=kind, title=f'Disposable {kind.value}', version='bootstrap-verifier', status=ConsentTemplateStatus.RETIRED, is_legacy_placeholder=False)
            session.add(template); session.flush()
            session.add(models.LegalConsent(enrollment_id=eid, document_type=kind, template_version_id=template.id, status=ConsentStatus.VERIFIED))
        session.commit()
    barrier = Barrier(2)
    def create(_):
        with Session(engine) as session:
            barrier.wait(timeout=10)
            return create_payment(eid, PaymentCreateRequest(amount=Decimal('100')), session, None).id
    with ThreadPoolExecutor(max_workers=2) as executor:
        ids = list(executor.map(create, range(2)))
    assert ids[0] == ids[1], 'Concurrent creation produced duplicate pending rows.'
    with Session(engine) as session:
        second = models.Payment(enrollment_id=eid, amount=Decimal('100'))
        session.add(second); session.commit(); second_id = second.id
    barrier = Barrier(2)
    def pay(pid):
        with Session(engine) as session:
            barrier.wait(timeout=10)
            try:
                update_payment_status(pid, PaymentStatusUpdateRequest(status=PaymentStatus.PAID), session, None)
                return 200
            except HTTPException as exc:
                return exc.status_code
    with ThreadPoolExecutor(max_workers=2) as executor:
        outcomes = list(executor.map(pay, [ids[0], second_id]))
    assert sorted(outcomes) == [200, 409], outcomes
    with Session(engine) as session:
        assert len(session.exec(select(models.Payment).where(models.Payment.enrollment_id == eid, models.Payment.status == PaymentStatus.PAID)).all()) == 1
    print('PostgreSQL concurrent creation reused one pending row; concurrent Paid mutations returned 200/409 with exactly one Paid row.', flush=True)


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
            assert connection.execute(text('SELECT version_num FROM alembic_version')).scalar_one() == BASELINE, 'Existing database must already be at the tested head.'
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
            admin = session.exec(select(models.AdminUser).where(models.AdminUser.email == 'bootstrap-test@example.com')).one()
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
