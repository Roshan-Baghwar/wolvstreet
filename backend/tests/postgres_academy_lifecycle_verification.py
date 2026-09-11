"""Explicit PostgreSQL-only Academy lifecycle concurrency/constraint verification.

Run against an isolated, migrated database with ACADEMY_POSTGRES_TEST_URL set.
The filename deliberately does not match pytest's default collection pattern.
"""
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime
from decimal import Decimal
import os
from threading import Barrier
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlmodel import Session, create_engine, select

from app.models import AcademyEnrollmentTerm, AcademyLifecycleEvent, Cohort, Enrollment, Product, Student
from app.models.enums import (
    AcademyLifecycleEventType,
    AcademyTermSource,
    BillingCycle,
    EnrollmentStatus,
    ProductType,
)
from app.services.academy_lifecycle import activate_academy, complete_academy, withdraw_academy


DATABASE_URL = os.environ["ACADEMY_POSTGRES_TEST_URL"]
engine = create_engine(DATABASE_URL, pool_size=6, max_overflow=2, pool_pre_ping=True)


def concurrent(operation):
    gate = Barrier(2)

    def invoke():
        with Session(engine) as session:
            gate.wait()
            operation(session)
            session.commit()

    with ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(lambda _index: invoke(), range(2)))


def main() -> None:
    suffix = uuid4().hex
    with Session(engine) as session:
        academy = Product(name=f"PG Academy {suffix}", type=ProductType.ACADEMY,
                          price=Decimal("120000.00"), billing_cycle=BillingCycle.ONE_TIME,
                          duration_months=3)
        floor = Product(name=f"PG Floor {suffix}", type=ProductType.WOLVS_FLOOR,
                        price=Decimal("1.00"), billing_cycle=BillingCycle.MONTHLY)
        cohort = Cohort(name=f"PG Cohort {suffix}", city="Pune",
                        start_date=date(2027, 1, 31), end_date=date(2027, 4, 30))
        students = [Student(full_name=f"PG Student {index}", email=f"{suffix}-{index}@example.test",
                            phone=f"90000000{index:02d}") for index in range(3)]
        session.add(academy); session.add(floor); session.add(cohort)
        for student in students:
            session.add(student)
        session.commit()
        activation = Enrollment(student_id=students[0].id, product_id=academy.id, cohort_id=cohort.id,
                                status=EnrollmentStatus.PENDING, fee_amount=academy.price)
        withdrawal = Enrollment(student_id=students[1].id, product_id=academy.id, cohort_id=cohort.id,
                                status=EnrollmentStatus.PENDING, fee_amount=academy.price)
        non_academy = Enrollment(student_id=students[2].id, product_id=floor.id,
                                status=EnrollmentStatus.ACTIVE, fee_amount=floor.price)
        session.add(activation); session.add(withdrawal); session.add(non_academy)
        session.commit()
        activation_id, withdrawal_id, non_academy_id = activation.id, withdrawal.id, non_academy.id
        academy_id, spare_student_id = academy.id, students[2].id

    concurrent(lambda session: activate_academy(session, activation_id, now=datetime(2027, 2, 1, 9)))
    with Session(engine) as session:
        assert len(list(session.exec(select(AcademyEnrollmentTerm).where(
            AcademyEnrollmentTerm.enrollment_id == activation_id)))) == 1
        assert len(list(session.exec(select(AcademyLifecycleEvent).where(
            AcademyLifecycleEvent.enrollment_id == activation_id,
            AcademyLifecycleEvent.event_type == AcademyLifecycleEventType.ACTIVATED)))) == 1

    concurrent(lambda session: complete_academy(session, activation_id, now=datetime(2027, 4, 30)))
    with Session(engine) as session:
        assert session.get(Enrollment, activation_id).status == EnrollmentStatus.COMPLETED
        assert len(list(session.exec(select(AcademyLifecycleEvent).where(
            AcademyLifecycleEvent.enrollment_id == activation_id,
            AcademyLifecycleEvent.event_type == AcademyLifecycleEventType.COMPLETED)))) == 1

    concurrent(lambda session: activate_academy(session, withdrawal_id, now=datetime(2027, 2, 1, 9)))
    concurrent(lambda session: withdraw_academy(session, withdrawal_id, "Student requested withdrawal",
                                                 actor_admin_id=None, now=datetime(2027, 2, 2, 9)))
    with Session(engine) as session:
        assert session.get(Enrollment, withdrawal_id).status == EnrollmentStatus.WITHDRAWN
        assert len(list(session.exec(select(AcademyLifecycleEvent).where(
            AcademyLifecycleEvent.enrollment_id == withdrawal_id,
            AcademyLifecycleEvent.event_type == AcademyLifecycleEventType.WITHDRAWN)))) == 1

    # The database enforces one term per enrollment and Academy-only attachment.
    try:
        with Session(engine) as session:
            session.add(AcademyEnrollmentTerm(enrollment_id=activation_id, source=AcademyTermSource.ACTIVATION,
                scheduled_start=datetime(2028, 1, 1), scheduled_end=datetime(2028, 4, 1)))
            session.commit()
        raise AssertionError("duplicate Academy term was accepted")
    except IntegrityError:
        pass
    try:
        with Session(engine) as session:
            session.add(AcademyEnrollmentTerm(enrollment_id=non_academy_id, source=AcademyTermSource.ACTIVATION,
                scheduled_start=datetime(2028, 1, 1), scheduled_end=datetime(2028, 4, 1)))
            session.commit()
        raise AssertionError("non-Academy term was accepted")
    except DBAPIError:
        pass
    try:
        with Session(engine) as session:
            another = Enrollment(student_id=spare_student_id, product_id=academy_id,
                                 status=EnrollmentStatus.ACTIVE, fee_amount=Decimal("120000.00"))
            session.add(another); session.commit()
            session.add(AcademyEnrollmentTerm(enrollment_id=another.id, source=AcademyTermSource.ACTIVATION,
                scheduled_start=datetime(2028, 4, 1), scheduled_end=datetime(2028, 1, 1)))
            session.commit()
        raise AssertionError("invalid Academy term date range was accepted")
    except IntegrityError:
        pass

    # Lifecycle audit rows are append-only in PostgreSQL.
    with Session(engine) as session:
        event_id = session.exec(select(AcademyLifecycleEvent.id).where(
            AcademyLifecycleEvent.enrollment_id == activation_id)).first()
    for statement in (
        "UPDATE academylifecycleevent SET system_generated = false WHERE id = :event_id",
        "DELETE FROM academylifecycleevent WHERE id = :event_id",
    ):
        try:
            with Session(engine) as session:
                session.exec(text(statement), params={"event_id": event_id})
                session.commit()
            raise AssertionError("append-only lifecycle event mutation was accepted")
        except DBAPIError:
            pass
    try:
        with Session(engine) as session:
            session.exec(text("DELETE FROM academyenrollmentterm WHERE enrollment_id = :enrollment_id"),
                         params={"enrollment_id": activation_id})
            session.commit()
        raise AssertionError("Academy term history deletion was accepted")
    except DBAPIError:
        pass

    print("PostgreSQL Academy lifecycle verification passed: concurrent activation/completion/withdrawal, uniqueness, date/product constraints, immutable term history, append-only audit.")
    engine.dispose()


if __name__ == "__main__":
    main()
