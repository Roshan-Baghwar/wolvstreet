"""Seed repeatable Academy foundation data in the local development database.

Run explicitly from ``backend`` after applying migrations:

    python -m app.scripts.seed_academy_demo

This module is never imported by application startup and refuses to run outside
a development/local environment. It intentionally does not manufacture consent,
payment, attendance, or active-enrollment state; complete those operationally.
"""
from datetime import date, datetime, time
from decimal import Decimal

from sqlmodel import Session, create_engine, select

from app.core.config import get_settings
from app.models import (
    AcademySession,
    Attendance,
    Cohort,
    Enrollment,
    Product,
    Student,
)
from app.models.enums import (
    AcademySessionStatus,
    AttendanceStatus,
    BillingCycle,
    ProductType,
)


PRODUCT_NAME = "WOLVS Academy — 3-Month Training"
LAB_PRODUCT_NAME = "WOLVS Lab — Monthly Membership"
COHORT_NAME = "Ranchi — Aug 2026 Demo"
STUDENT_EMAIL = "demo.attendance@wolvstreet.example"
LEGACY_STUDENT_EMAIL = "demo.attendance@wolvstreet.local"

SESSION_DEFINITIONS = (
    ("Market Structure Foundations", date(2026, 8, 10), AttendanceStatus.PRESENT, "On time and engaged."),
    ("Risk Management Basics", date(2026, 8, 12), AttendanceStatus.LATE, "Arrived 12 minutes late."),
    ("Trade Execution", date(2026, 8, 14), AttendanceStatus.PRESENT, None),
    ("Trading Psychology", date(2026, 8, 17), AttendanceStatus.ABSENT, "Absent for this session."),
    ("Position Sizing Workshop", date(2026, 8, 19), AttendanceStatus.EXCUSED, "Excused absence."),
    ("Review and Practice Session", date(2026, 8, 21), AttendanceStatus.PRESENT, "Completed the practice review."),
)

def _require_development(environment: str) -> None:
    if environment.strip().lower() not in {"development", "dev", "local"}:
        raise SystemExit(
            "Refusing to seed: ENVIRONMENT must be development, dev, or local."
        )


def _ensure_product(session: Session) -> tuple[Product, str]:
    product = session.exec(select(Product).where(Product.name == PRODUCT_NAME)).first()
    if product is None:
        product = Product(
            name=PRODUCT_NAME,
            type=ProductType.ACADEMY,
            price=Decimal("50000.00"),
            billing_cycle=BillingCycle.ONE_TIME,
            duration_months=3,
            is_active=True,
        )
        session.add(product)
        session.commit()
        session.refresh(product)
        return product, "created"
    if product.type != ProductType.ACADEMY:
        raise RuntimeError(f"Demo product name is already used by a non-Academy product: {product.id}")
    product.is_active = True
    session.add(product)
    session.commit()
    session.refresh(product)
    return product, "reused"


def _ensure_lab_product(session: Session) -> tuple[Product, str]:
    product = session.exec(select(Product).where(Product.name == LAB_PRODUCT_NAME)).first()
    if product is None:
        product = Product(
            name=LAB_PRODUCT_NAME,
            type=ProductType.LAB,
            price=Decimal("4999.00"),
            billing_cycle=BillingCycle.MONTHLY,
            duration_months=None,
            is_active=True,
        )
        session.add(product)
        session.commit()
        session.refresh(product)
        return product, "created"
    if (
        product.type != ProductType.LAB
        or product.price != Decimal("4999.00")
        or product.billing_cycle != BillingCycle.MONTHLY
        or product.duration_months is not None
    ):
        raise RuntimeError(f"Existing Lab product does not match the launch policy: {product.id}")
    product.is_active = True
    session.add(product)
    session.commit()
    session.refresh(product)
    return product, "reused"


def _ensure_cohort(session: Session) -> tuple[Cohort, str]:
    cohort = session.exec(select(Cohort).where(Cohort.name == COHORT_NAME)).first()
    if cohort is None:
        cohort = Cohort(
            name=COHORT_NAME,
            city="Ranchi",
            start_date=date(2026, 8, 1),
            end_date=date(2026, 11, 30),
            capacity=30,
        )
        session.add(cohort)
        session.commit()
        session.refresh(cohort)
        return cohort, "created"
    return cohort, "reused"


def _ensure_student(session: Session) -> tuple[Student, str]:
    student = session.exec(select(Student).where(Student.email == STUDENT_EMAIL)).first()
    if student is None:
        student = session.exec(
            select(Student).where(Student.email == LEGACY_STUDENT_EMAIL)
        ).first()
        if student is not None:
            student.email = STUDENT_EMAIL
            session.add(student)
            session.commit()
            session.refresh(student)
            return student, "repaired legacy email"
    if student is None:
        student = Student(
            full_name="Demo Academy Student",
            email=STUDENT_EMAIL,
            phone="9999999999",
        )
        session.add(student)
        session.commit()
        session.refresh(student)
        return student, "created"
    return student, "reused"


def _ensure_enrollment(
    session: Session, student: Student, product: Product, cohort: Cohort
) -> tuple[Enrollment, str]:
    enrollment = session.exec(select(Enrollment).where(
        Enrollment.student_id == student.id,
        Enrollment.product_id == product.id,
        Enrollment.cohort_id == cohort.id,
    )).first()
    if enrollment is None:
        enrollment = Enrollment(
            student_id=student.id,
            product_id=product.id,
            cohort_id=cohort.id,
            fee_amount=product.price,
        )
        session.add(enrollment)
        session.commit()
        session.refresh(enrollment)
        state = "created"
    else:
        state = "reused"

    return enrollment, state


def _ensure_sessions_and_attendance(
    session: Session, cohort: Cohort, enrollment: Enrollment
) -> tuple[list[AcademySession], list[Attendance]]:
    sessions = []
    attendance_records = []
    for title, session_date, attendance_status, notes in SESSION_DEFINITIONS:
        academy_session = session.exec(select(AcademySession).where(
            AcademySession.cohort_id == cohort.id,
            AcademySession.title == title,
        )).first()
        if academy_session is None:
            academy_session = AcademySession(
                cohort_id=cohort.id,
                title=title,
                session_date=session_date,
                start_time=time(10, 0),
                end_time=time(11, 30),
                status=AcademySessionStatus.COMPLETED,
                notes="Local Academy attendance demo session.",
            )
        else:
            academy_session.session_date = session_date
            academy_session.start_time = time(10, 0)
            academy_session.end_time = time(11, 30)
            academy_session.status = AcademySessionStatus.COMPLETED
        session.add(academy_session)
        session.commit()
        session.refresh(academy_session)
        sessions.append(academy_session)

        attendance = session.exec(select(Attendance).where(
            Attendance.academy_session_id == academy_session.id,
            Attendance.enrollment_id == enrollment.id,
        )).first()
        checked_in_at = None
        if attendance_status == AttendanceStatus.PRESENT:
            checked_in_at = datetime.combine(session_date, time(9, 57))
        elif attendance_status == AttendanceStatus.LATE:
            checked_in_at = datetime.combine(session_date, time(10, 12))
        if attendance is None:
            attendance = Attendance(
                academy_session_id=academy_session.id,
                enrollment_id=enrollment.id,
                status=attendance_status,
                checked_in_at=checked_in_at,
                notes=notes,
            )
        else:
            attendance.status = attendance_status
            attendance.checked_in_at = checked_in_at
            attendance.notes = notes
        session.add(attendance)
        session.commit()
        session.refresh(attendance)
        attendance_records.append(attendance)
    return sessions, attendance_records


def main() -> None:
    settings = get_settings()
    _require_development(settings.ENVIRONMENT)
    engine = create_engine(settings.DATABASE_URL)
    with Session(engine) as session:
        product, product_state = _ensure_product(session)
        lab_product, lab_product_state = _ensure_lab_product(session)
        cohort, cohort_state = _ensure_cohort(session)
        student, student_state = _ensure_student(session)
        enrollment, enrollment_state = _ensure_enrollment(
            session, student, product, cohort
        )
        print("WOLVSTREET Academy demo foundation seed complete")
        print(f"Student: {student.full_name} ({student_state})")
        print(f"Student ID: {student.id}")
        print(f"Student email: {student.email}")
        print(f"Product: {product.name} ({product_state})")
        print(f"Lab product: {lab_product.name} ({lab_product_state}, INR {lab_product.price} monthly)")
        print(f"Enrollment ID: {enrollment.id} ({enrollment_state}, {enrollment.status.value})")
        print(f"Cohort: {cohort.name} ({cohort_state})")
        print(f"Cohort ID: {cohort.id}")
        print("Consent, payment, activation, sessions, and attendance were not seeded.")
        print("Publish approved templates and complete the signed-PDF review workflow operationally.")
        print(f"Frontend route: /admin/students/{student.id}")


if __name__ == "__main__":
    main()
