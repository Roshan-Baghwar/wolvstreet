"""Opt-in Batch 4A integration check for an isolated PostgreSQL database."""
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from threading import Barrier
from uuid import uuid4

from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlmodel import Session, SQLModel, select

from app.api.routes.enrollments import create_enrollment
from app.api.routes.products import create_product
from app.core.config import get_settings
from app.models import Enrollment, Payment, Product, Student, Subscription
from app.models.enums import BillingCycle, EnrollmentStatus, ProductType
from app.schemas.enrollment import EnrollmentCreateRequest
from app.schemas.product import ProductCreateRequest
from app.services.lab_eligibility import evaluate_lab_eligibility


def main() -> None:
    url = make_url(get_settings().DATABASE_URL)
    if url.get_backend_name() != "postgresql" or not (url.database or "").startswith("lab4a"):
        raise RuntimeError("Refusing verification: use an isolated PostgreSQL database named lab4a*.")
    engine = create_engine(url, pool_pre_ping=True)
    try:
        with engine.connect() as connection:
            labels = connection.execute(text("SELECT enumlabel FROM pg_enum JOIN pg_type ON pg_type.oid=enumtypid WHERE typname='producttype' ORDER BY enumsortorder")).scalars().all()
            assert labels == ["ACADEMY", "WOLVS_FLOOR", "LAB"], labels
            assert not compare_metadata(MigrationContext.configure(connection), SQLModel.metadata)

        with Session(engine) as session:
            lab = create_product(ProductCreateRequest(name="WOLVS Lab verification", type=ProductType.LAB, price=Decimal("4999.00"), billing_cycle=BillingCycle.MONTHLY), session, None)
            try:
                ProductCreateRequest(name="Bad Lab", type=ProductType.LAB, price=Decimal("5000"), billing_cycle=BillingCycle.MONTHLY)
            except ValidationError:
                pass
            else:
                raise AssertionError("Unsupported Lab price was accepted.")
            academy = Product(name="Academy verification", type=ProductType.ACADEMY, price=Decimal("50000"), billing_cycle=BillingCycle.ONE_TIME, duration_months=3)
            students = [Student(full_name=f"PostgreSQL Lab {index}", email=f"pg-lab-{uuid4().hex}@example.com", phone="1") for index in range(5)]
            session.add(academy); session.add_all(students); session.commit()
            for student, state in zip(students[:4], (EnrollmentStatus.ACTIVE, EnrollmentStatus.COMPLETED, EnrollmentStatus.PENDING, EnrollmentStatus.ACTIVE)):
                session.add(Enrollment(student_id=student.id, product_id=academy.id, status=state, fee_amount=academy.price))
            session.commit()
            ids = [student.id for student in students]
            lab_id = lab.id

        with Session(engine) as session:
            assert evaluate_lab_eligibility(session, ids[0]).reason_code.value == "eligible_active_academy"
            assert evaluate_lab_eligibility(session, ids[1]).reason_code.value == "eligible_academy_graduate"
            assert evaluate_lab_eligibility(session, ids[2]).reason_code.value == "academy_enrollment_pending"
            assert evaluate_lab_eligibility(session, ids[4]).reason_code.value == "academy_enrollment_required"
            try:
                create_enrollment(EnrollmentCreateRequest(student_id=ids[0], product_id=lab_id, cohort_id=uuid4()), session, None)
            except HTTPException as exc:
                assert exc.status_code == 422
            else:
                raise AssertionError("Lab cohort was accepted.")
            created = create_enrollment(EnrollmentCreateRequest(student_id=ids[0], product_id=lab_id), session, None)
            assert created.status == EnrollmentStatus.PENDING and created.fee_amount == Decimal("4999.00")
            assert session.exec(select(Payment).where(Payment.enrollment_id == created.id)).first() is None
            assert session.exec(select(Subscription).where(Subscription.enrollment_id == created.id)).first() is None

        barrier = Barrier(2)
        def enroll_once(_):
            with Session(engine) as session:
                barrier.wait(timeout=10)
                try:
                    enrollment = create_enrollment(EnrollmentCreateRequest(student_id=ids[3], product_id=lab_id), session, None)
                    return 201, enrollment.id
                except HTTPException as exc:
                    return exc.status_code, None

        with ThreadPoolExecutor(max_workers=2) as executor:
            outcomes = list(executor.map(enroll_once, range(2)))
        assert sorted(code for code, _ in outcomes) == [201, 409], outcomes
        with Session(engine) as session:
            current = list(session.exec(select(Enrollment).join(Product, Product.id == Enrollment.product_id).where(Enrollment.student_id == ids[3], Product.type == ProductType.LAB, Enrollment.status.in_((EnrollmentStatus.PENDING, EnrollmentStatus.ACTIVE)))))
            assert len(current) == 1
        print("PostgreSQL Lab foundation verified: enum, drift, price, eligibility, pending creation, no finance side effects, cohort rejection, and concurrent 201/409 with one current enrollment.")
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
