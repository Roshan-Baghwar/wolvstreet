from datetime import datetime, timezone
from decimal import Decimal
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends
from sqlalchemy import and_, func
from sqlmodel import Session, select

from app.core.deps import get_current_admin, get_session
from app.models import (
    AdminUser,
    AcademySession,
    Attendance,
    Cohort,
    Enrollment,
    EvaluationAttempt,
    EvaluationRetryPayment,
    LegalConsent,
    Lead,
    Payment,
    Product,
    Reward,
    Student,
    Subscription,
)
from app.models.enums import (
    AcademySessionStatus,
    EnrollmentStatus,
    EvaluationRetryPaymentStatus,
    EvaluationStatus,
    LeadStatus,
    PaymentStatus,
    SubscriptionStatus,
)
from app.schemas.dashboard import (
    DashboardActivityItem,
    DashboardNotification,
    DashboardOperationsResponse,
    DashboardSummaryResponse,
)
from app.services.consent import REQUIRED_CONSENT_TYPES

router = APIRouter(prefix="/admin", tags=["admin"])
BUSINESS_TIMEZONE = ZoneInfo("Asia/Kolkata")
ACTIVITY_LIMIT = 10


def _current_month_bounds(now: datetime) -> tuple[datetime, datetime]:
    month_start = datetime(now.year, now.month, 1)
    if now.month == 12:
        next_month_start = datetime(now.year + 1, 1, 1)
    else:
        next_month_start = datetime(now.year, now.month + 1, 1)
    return month_start, next_month_start


def _count(session: Session, model, *conditions) -> int:
    statement = select(func.count()).select_from(model)
    if conditions:
        statement = statement.where(*conditions)
    return session.exec(statement).one()


def _as_utc(value: datetime) -> datetime:
    """Normalize mixed legacy naive/aware timestamps for safe ordering/output."""
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def _notification_counts(session: Session, now: datetime) -> list[DashboardNotification]:
    required_count = len(REQUIRED_CONSENT_TYPES)
    consent_counts = (
        select(
            LegalConsent.enrollment_id.label("enrollment_id"),
            func.count(func.distinct(LegalConsent.document_type)).label("consent_count"),
        )
        .where(LegalConsent.document_type.in_(REQUIRED_CONSENT_TYPES))
        .group_by(LegalConsent.enrollment_id)
        .subquery()
    )
    paid_enrollments = (
        select(Payment.enrollment_id.label("enrollment_id"))
        .where(Payment.status == PaymentStatus.PAID)
        .distinct()
        .subquery()
    )
    pending_base = Enrollment.status == EnrollmentStatus.PENDING
    incomplete_consents = session.exec(
        select(func.count()).select_from(Enrollment)
        .outerjoin(consent_counts, consent_counts.c.enrollment_id == Enrollment.id)
        .where(pending_base, func.coalesce(consent_counts.c.consent_count, 0) < required_count)
    ).one()
    payment_ready = session.exec(
        select(func.count()).select_from(Enrollment)
        .join(consent_counts, consent_counts.c.enrollment_id == Enrollment.id)
        .outerjoin(paid_enrollments, paid_enrollments.c.enrollment_id == Enrollment.id)
        .where(
            pending_base,
            consent_counts.c.consent_count == required_count,
            paid_enrollments.c.enrollment_id.is_(None),
        )
    ).one()

    local_now = now.astimezone(BUSINESS_TIMEZONE)
    today = local_now.date()
    sessions_today = _count(
        session,
        AcademySession,
        AcademySession.session_date == today,
        AcademySession.status != AcademySessionStatus.CANCELLED,
    )
    missing_attendance = (
        select(Attendance.id)
        .where(
            Attendance.academy_session_id == AcademySession.id,
            Attendance.enrollment_id == Enrollment.id,
        )
        .correlate(AcademySession, Enrollment)
        .exists()
    )
    attendance_due = session.exec(
        select(func.count(func.distinct(AcademySession.id)))
        .select_from(AcademySession)
        .join(
            Enrollment,
            and_(
                Enrollment.cohort_id == AcademySession.cohort_id,
                Enrollment.status == EnrollmentStatus.ACTIVE,
            ),
        )
        .where(
            AcademySession.status != AcademySessionStatus.CANCELLED,
            ~missing_attendance,
            (
                (AcademySession.session_date < today)
                | (
                    (AcademySession.session_date == today)
                    & (AcademySession.end_time <= local_now.time().replace(tzinfo=None))
                )
            ),
        )
    ).one()

    definitions = [
        ("new_leads", _count(session, Lead, Lead.status == LeadStatus.NEW), "new lead", "new leads", "is awaiting contact", "are awaiting contact", "warning", "/admin/leads"),
        ("follow_up_leads", _count(session, Lead, Lead.status == LeadStatus.FOLLOW_UP), "lead", "leads", "is marked for follow-up", "are marked for follow-up", "info", "/admin/leads"),
        ("incomplete_consents", incomplete_consents, "pending enrollment", "pending enrollments", "has incomplete consents", "have incomplete consents", "warning", "/admin/enrollments"),
        ("payment_ready", payment_ready, "enrollment", "enrollments", "is ready for payment", "are ready for payment", "info", "/admin/enrollments"),
        ("sessions_today", sessions_today, "Academy session", "Academy sessions", "is scheduled today", "are scheduled today", "info", "/admin/cohorts"),
        ("attendance_due", attendance_due, "session", "sessions", "needs attendance completed", "need attendance completed", "warning", "/admin/cohorts"),
    ]
    return [
        DashboardNotification(
            key=key,
            count=int(count),
            message=f"{count} {singular if count == 1 else plural} {singular_verb if count == 1 else plural_verb}",
            tone=tone,
            destination=destination,
        )
        for key, count, singular, plural, singular_verb, plural_verb, tone, destination in definitions
        if count
    ]


def _recent_activity(session: Session) -> list[DashboardActivityItem]:
    items: list[DashboardActivityItem] = []

    def add(activity_type, title, context, timestamp, destination):
        if timestamp is not None:
            items.append(DashboardActivityItem(
                type=activity_type, title=title, context=context,
                timestamp=_as_utc(timestamp), destination=destination,
            ))

    for lead in session.exec(select(Lead).order_by(Lead.created_at.desc()).limit(ACTIVITY_LIMIT)):
        add("lead_created", "Lead created", lead.full_name, lead.created_at, "/admin/leads")
    for student in session.exec(select(Student).order_by(Student.created_at.desc()).limit(ACTIVITY_LIMIT)):
        add("student_created", "Student created", student.full_name, student.created_at, f"/admin/students/{student.id}")
    for enrollment, student, product in session.exec(
        select(Enrollment, Student, Product)
        .select_from(Enrollment)
        .join(Student, Student.id == Enrollment.student_id)
        .join(Product, Product.id == Enrollment.product_id)
        .order_by(Enrollment.enrolled_at.desc()).limit(ACTIVITY_LIMIT)
    ):
        add("enrollment_created", "Enrollment created", f"{student.full_name} — {product.name}", enrollment.enrolled_at, f"/admin/students/{student.id}")
    for consent, enrollment, student in session.exec(
        select(LegalConsent, Enrollment, Student)
        .select_from(LegalConsent)
        .join(Enrollment, Enrollment.id == LegalConsent.enrollment_id)
        .join(Student, Student.id == Enrollment.student_id)
        .order_by(LegalConsent.signed_at.desc()).limit(ACTIVITY_LIMIT)
    ):
        label = consent.document_type.value.replace("_", " ").title()
        add("consent_recorded", "Consent recorded", f"{student.full_name} — {label}", consent.signed_at, f"/admin/students/{student.id}")
    for payment, enrollment, student in session.exec(
        select(Payment, Enrollment, Student)
        .select_from(Payment)
        .join(Enrollment, Enrollment.id == Payment.enrollment_id)
        .join(Student, Student.id == Enrollment.student_id)
        .where(Payment.status == PaymentStatus.PAID, Payment.paid_at.is_not(None))
        .order_by(Payment.paid_at.desc()).limit(ACTIVITY_LIMIT)
    ):
        add("payment_received", "Payment received", f"{student.full_name} — INR {payment.amount}", payment.paid_at, f"/admin/students/{student.id}")
    for academy_session, cohort in session.exec(
        select(AcademySession, Cohort)
        .select_from(AcademySession)
        .join(Cohort, Cohort.id == AcademySession.cohort_id)
        .order_by(AcademySession.created_at.desc()).limit(ACTIVITY_LIMIT)
    ):
        add("session_scheduled", "Session scheduled", f"{academy_session.title} — {cohort.name}", academy_session.created_at, "/admin/cohorts")
    for _session_id, session_title, count, latest in session.exec(
        select(
            AcademySession.id,
            AcademySession.title,
            func.count(Attendance.id),
            func.max(Attendance.recorded_at),
        )
        .join(Attendance, Attendance.academy_session_id == AcademySession.id)
        .group_by(AcademySession.id, AcademySession.title)
        .order_by(func.max(Attendance.recorded_at).desc()).limit(ACTIVITY_LIMIT)
    ):
        add("attendance_recorded", f"Attendance recorded for {count} {'student' if count == 1 else 'students'}", session_title, latest, "/admin/cohorts")

    return sorted(items, key=lambda item: item.timestamp, reverse=True)[:ACTIVITY_LIMIT]


@router.get("/dashboard/summary", response_model=DashboardSummaryResponse)
def get_dashboard_summary(
    session: Session = Depends(get_session),
    _admin: AdminUser = Depends(get_current_admin),
) -> DashboardSummaryResponse:
    month_start, next_month_start = _current_month_bounds(datetime.utcnow())

    payment_month_conditions = (
        Payment.status == PaymentStatus.PAID,
        Payment.paid_at >= month_start,
        Payment.paid_at < next_month_start,
    )
    retry_month_conditions = (
        EvaluationRetryPayment.status == EvaluationRetryPaymentStatus.PAID,
        EvaluationRetryPayment.paid_at >= month_start,
        EvaluationRetryPayment.paid_at < next_month_start,
    )

    payment_revenue = session.exec(
        select(func.sum(Payment.amount)).where(*payment_month_conditions)
    ).one()
    retry_revenue = session.exec(
        select(func.sum(EvaluationRetryPayment.amount)).where(*retry_month_conditions)
    ).one()

    return DashboardSummaryResponse(
        students=_count(session, Student),
        active_leads=_count(
            session,
            Lead,
            Lead.status.in_(
                [
                    LeadStatus.NEW,
                    LeadStatus.ASSIGNED,
                    LeadStatus.CONTACTED,
                    LeadStatus.FOLLOW_UP,
                    LeadStatus.INTERESTED,
                    LeadStatus.VISIT_SCHEDULED,
                    LeadStatus.UNREACHABLE,
                ]
            ),
        ),
        active_enrollments=_count(
            session,
            Enrollment,
            Enrollment.status == EnrollmentStatus.ACTIVE,
        ),
        payments_this_month=_count(session, Payment, *payment_month_conditions),
        active_subscriptions=_count(
            session,
            Subscription,
            Subscription.status == SubscriptionStatus.ACTIVE,
        ),
        open_evaluations=_count(
            session,
            EvaluationAttempt,
            EvaluationAttempt.status.in_(
                [EvaluationStatus.NOT_STARTED, EvaluationStatus.IN_PROGRESS]
            ),
        ),
        rewards_ready_to_disburse=_count(
            session,
            Reward,
            Reward.received_at.is_not(None),
            Reward.paid_to_student_at.is_(None),
        ),
        revenue_this_month=(
            Decimal(payment_revenue or 0) + Decimal(retry_revenue or 0)
        ).quantize(Decimal("0.01")),
    )


@router.get("/dashboard/operations", response_model=DashboardOperationsResponse)
def get_dashboard_operations(
    session: Session = Depends(get_session),
    _admin: AdminUser = Depends(get_current_admin),
) -> DashboardOperationsResponse:
    now = datetime.now(timezone.utc)
    return DashboardOperationsResponse(
        notifications=_notification_counts(session, now),
        recent_activity=_recent_activity(session),
    )
