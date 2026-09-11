from sqlmodel import Session, select

from app.models import AcademyEnrollmentTerm, Enrollment, Product, Student
from app.core.time import utc_now_naive
from app.models.enums import EnrollmentStatus, ProductType
from app.schemas.lab import LabEligibilityEnrollment, LabEligibilityReason, LabEligibilityResponse


CURRENT_LAB_STATUSES = (EnrollmentStatus.PENDING, EnrollmentStatus.ACTIVE)


def evaluate_lab_eligibility(session: Session, student_id, *, lock_student: bool = False) -> LabEligibilityResponse:
    student_query = select(Student).where(Student.id == student_id)
    if lock_student:
        student_query = student_query.with_for_update().execution_options(populate_existing=True)
    student = session.exec(student_query).first()
    if student is None:
        return LabEligibilityResponse(eligible=False, reason_code=LabEligibilityReason.STUDENT_NOT_FOUND, message="Student not found.", may_create_enrollment=False, blocking_reason=LabEligibilityReason.STUDENT_NOT_FOUND)

    academy_rows = list(session.exec(
        select(Enrollment).join(Product, Product.id == Enrollment.product_id).where(
            Enrollment.student_id == student_id, Product.type == ProductType.ACADEMY,
        ).order_by(Enrollment.enrolled_at.desc(), Enrollment.id)
    ))
    active_ids = [row.id for row in academy_rows if row.status == EnrollmentStatus.ACTIVE]
    now = utc_now_naive()
    valid_active_ids = set(session.exec(
        select(AcademyEnrollmentTerm.enrollment_id).where(
            AcademyEnrollmentTerm.enrollment_id.in_(active_ids),
            AcademyEnrollmentTerm.scheduled_start <= now,
            AcademyEnrollmentTerm.scheduled_end > now,
            AcademyEnrollmentTerm.withdrawn_at.is_(None),
        )
    )) if active_ids else set()
    qualifying = next((row for row in academy_rows if row.status == EnrollmentStatus.ACTIVE and row.id in valid_active_ids),
                      next((row for row in academy_rows if row.status == EnrollmentStatus.COMPLETED), None))
    current_lab = session.exec(
        select(Enrollment).join(Product, Product.id == Enrollment.product_id).where(
            Enrollment.student_id == student_id,
            Product.type == ProductType.LAB,
            Enrollment.status.in_(CURRENT_LAB_STATUSES),
        ).order_by(Enrollment.enrolled_at.desc(), Enrollment.id)
    ).first()
    qualifying_summary = LabEligibilityEnrollment(id=qualifying.id, status=qualifying.status) if qualifying else None
    existing_summary = LabEligibilityEnrollment(id=current_lab.id, status=current_lab.status) if current_lab else None

    if qualifying is None:
        pending = any(row.status == EnrollmentStatus.PENDING for row in academy_rows)
        reason = LabEligibilityReason.ACADEMY_ENROLLMENT_PENDING if pending else LabEligibilityReason.ACADEMY_ENROLLMENT_REQUIRED
        invalid_active = any(row.status == EnrollmentStatus.ACTIVE for row in academy_rows)
        message = ("A pending Academy enrollment does not yet qualify for WOLVS Lab." if pending else
                   "The active Academy enrollment requires a valid current course term before it can qualify for WOLVS Lab." if invalid_active else
                   "An active or completed Academy enrollment is required for WOLVS Lab.")
        return LabEligibilityResponse(eligible=False, reason_code=reason, message=message, existing_lab_enrollment=existing_summary, may_create_enrollment=False, blocking_reason=reason)

    if current_lab is not None:
        return LabEligibilityResponse(eligible=True, reason_code=LabEligibilityReason.EXISTING_LAB_ENROLLMENT, message="The student is Academy-eligible but already has a pending or active WOLVS Lab enrollment.", qualifying_academy_enrollment=qualifying_summary, existing_lab_enrollment=existing_summary, may_create_enrollment=False, blocking_reason=LabEligibilityReason.EXISTING_LAB_ENROLLMENT)

    reason = LabEligibilityReason.ELIGIBLE_ACTIVE_ACADEMY if qualifying.status == EnrollmentStatus.ACTIVE else LabEligibilityReason.ELIGIBLE_ACADEMY_GRADUATE
    message = "Eligible through an active Academy enrollment." if qualifying.status == EnrollmentStatus.ACTIVE else "Eligible as an Academy graduate."
    return LabEligibilityResponse(eligible=True, reason_code=reason, message=message, qualifying_academy_enrollment=qualifying_summary, may_create_enrollment=True)
