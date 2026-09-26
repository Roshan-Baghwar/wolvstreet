from datetime import datetime, timezone
from decimal import Decimal

from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlmodel import Session, select

from app.core.deps import get_current_admin, get_session
from app.core.time import utc_now_naive
from app.models import (
    UserAccount,
    AcademyEnrollmentTerm,
    AcademySession,
    Attendance,
    BillingOrder,
    Cohort,
    ConsentArtifact,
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
    BillingOrderPurpose,
    BillingOrderStatus,
    ConsentArtifactSecurityStatus,
    ConsentStatus,
    EnrollmentStatus,
    EvaluationRetryPaymentStatus,
    EvaluationStatus,
    LeadStatus,
    PaymentStatus,
    ProductType,
    SubscriptionStatus,
)
from app.schemas.dashboard import (
    AcademyLifecycleCounts,
    DashboardActivityItem,
    DashboardNotification,
    DashboardOperationsResponse,
    DashboardSummaryResponse,
)
from app.services.consent import REQUIRED_CONSENT_TYPES
from app.services.academy_operations import (
    ACADEMY_TIMEZONE,
    academy_local_now,
    attendance_due_condition,
)

router = APIRouter(prefix="/admin", tags=["admin"])
BUSINESS_TIMEZONE = ACADEMY_TIMEZONE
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
        .outerjoin(ConsentArtifact, ConsentArtifact.consent_id == LegalConsent.id)
        .where(
            LegalConsent.document_type.in_(REQUIRED_CONSENT_TYPES),
            (
                (LegalConsent.status == ConsentStatus.VERIFIED)
                & (ConsentArtifact.security_status == ConsentArtifactSecurityStatus.CLEAN)
            ) | (
                LegalConsent.is_legacy_accepted.is_(True)
                & LegalConsent.document_storage_key.is_(None)
            ),
        )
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

    local_now = academy_local_now(now)
    today = local_now.date()
    sessions_today = _count(
        session,
        AcademySession,
        AcademySession.session_date == today,
        AcademySession.status != AcademySessionStatus.CANCELLED,
    )
    attendance_due = session.exec(
        select(func.count(func.distinct(AcademySession.id)))
        .select_from(AcademySession)
        .where(attendance_due_condition(local_now))
    ).one()

    definitions = [
        ("new_leads", _count(session, Lead, Lead.status == LeadStatus.NEW), "new lead", "new leads", "is awaiting contact", "are awaiting contact", "warning", "/admin/leads"),
        ("follow_up_leads", _count(session, Lead, Lead.status == LeadStatus.FOLLOW_UP), "lead", "leads", "is marked for follow-up", "are marked for follow-up", "info", "/admin/leads"),
        ("incomplete_consents", incomplete_consents, "pending enrollment", "pending enrollments", "has incomplete consents", "have incomplete consents", "warning", "/admin/enrollments"),
        ("payment_ready", payment_ready, "enrollment", "enrollments", "is ready for payment", "are ready for payment", "info", "/admin/enrollments"),
        ("sessions_today", sessions_today, "Academy session", "Academy sessions", "is scheduled today", "are scheduled today", "info", "/admin/operations"),
        ("attendance_due", attendance_due, "session", "sessions", "needs attendance completed", "need attendance completed", "warning", "/admin/operations"),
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
        add("session_scheduled", "Session scheduled", f"{academy_session.title} — {cohort.name}", academy_session.created_at, f"/admin/sessions/{academy_session.id}")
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
        add("attendance_recorded", f"Attendance recorded for {count} {'student' if count == 1 else 'students'}", session_title, latest, f"/admin/sessions/{_session_id}")

    return sorted(items, key=lambda item: item.timestamp, reverse=True)[:ACTIVITY_LIMIT]


@router.get("/dashboard/summary", response_model=DashboardSummaryResponse)
def get_dashboard_summary(
    session: Session = Depends(get_session),
    _admin: UserAccount = Depends(get_current_admin),
) -> DashboardSummaryResponse:
    month_start, next_month_start = _current_month_bounds(utc_now_naive())

    payment_month_conditions = (
        Payment.status == PaymentStatus.PAID,
        Payment.paid_at >= month_start,
        Payment.paid_at < next_month_start,
    )
    academy_collections = session.exec(select(func.sum(Payment.amount)).join(BillingOrder, BillingOrder.id == Payment.billing_order_id).where(
        *payment_month_conditions, BillingOrder.purpose == BillingOrderPurpose.ACADEMY_COURSE_FEE)).one()
    lab_collections = session.exec(select(func.sum(Payment.amount)).join(BillingOrder, BillingOrder.id == Payment.billing_order_id).where(
        *payment_month_conditions, BillingOrder.purpose.in_((BillingOrderPurpose.LAB_INITIAL_MEMBERSHIP, BillingOrderPurpose.LAB_MEMBERSHIP_RENEWAL)))).one()
    compatibility_total = session.exec(select(func.sum(Payment.amount)).where(*payment_month_conditions)).one()

    now = utc_now_naive()
    academy_type = Product.type == ProductType.ACADEMY
    academy_counts = AcademyLifecycleCounts(
        pending_activation=session.exec(select(func.count()).select_from(Enrollment).join(Product).where(academy_type, Enrollment.status == EnrollmentStatus.PENDING)).one(),
        active_within_term=session.exec(select(func.count()).select_from(Enrollment).join(Product).join(AcademyEnrollmentTerm, AcademyEnrollmentTerm.enrollment_id == Enrollment.id).where(academy_type, Enrollment.status == EnrollmentStatus.ACTIVE, AcademyEnrollmentTerm.scheduled_start <= now, AcademyEnrollmentTerm.scheduled_end > now)).one(),
        completion_due=session.exec(select(func.count()).select_from(Enrollment).join(Product).join(AcademyEnrollmentTerm, AcademyEnrollmentTerm.enrollment_id == Enrollment.id).where(academy_type, Enrollment.status == EnrollmentStatus.ACTIVE, AcademyEnrollmentTerm.scheduled_end <= now)).one(),
        completed=session.exec(select(func.count()).select_from(Enrollment).join(Product).where(academy_type, Enrollment.status == EnrollmentStatus.COMPLETED)).one(),
        withdrawn=session.exec(select(func.count()).select_from(Enrollment).join(Product).where(academy_type, Enrollment.status == EnrollmentStatus.WITHDRAWN)).one(),
        reconciliation_required=session.exec(select(func.count()).select_from(Enrollment).join(Product).outerjoin(AcademyEnrollmentTerm, AcademyEnrollmentTerm.enrollment_id == Enrollment.id).where(academy_type, Enrollment.status == EnrollmentStatus.ACTIVE, AcademyEnrollmentTerm.id.is_(None))).one(),
    )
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
        open_evaluations=0,
        rewards_ready_to_disburse=0,
        revenue_this_month=Decimal(compatibility_total or 0).quantize(Decimal("0.01")),
        academy_gross_collections_this_month=Decimal(academy_collections or 0).quantize(Decimal("0.01")),
        lab_gross_collections_this_month=Decimal(lab_collections or 0).quantize(Decimal("0.01")),
        pending_billing_orders=_count(session, BillingOrder, BillingOrder.status == BillingOrderStatus.PENDING),
        finance_review_required=_count(session, Payment, Payment.billing_order_id.is_(None)),
        academy_lifecycle=academy_counts,
    )


@router.get("/dashboard/operations", response_model=DashboardOperationsResponse)
def get_dashboard_operations(
    session: Session = Depends(get_session),
    _admin: UserAccount = Depends(get_current_admin),
) -> DashboardOperationsResponse:
    now = datetime.now(timezone.utc)
    return DashboardOperationsResponse(
        notifications=_notification_counts(session, now),
        recent_activity=_recent_activity(session),
    )
