from enum import Enum


class EnrollmentStatus(str, Enum):
    PENDING = "pending"          # created, awaiting legal consent + payment
    ACTIVE = "active"            # consent signed, fee paid, in training
    COMPLETED = "completed"      # finished the 3-month program
    WITHDRAWN = "withdrawn"      # dropped out


class AcademyTermSource(str, Enum):
    COHORT = "cohort"
    ACTIVATION = "activation"
    LEGACY_COHORT = "legacy_cohort"
    LEGACY_PAYMENT = "legacy_payment"
    LEGACY_ADMIN = "legacy_admin"


class AcademyLifecycleEventType(str, Enum):
    TERM_CREATED = "term_created"
    ACTIVATED = "activated"
    COMPLETED = "completed"
    WITHDRAWN = "withdrawn"
    LEGACY_TERM_RECONCILED = "legacy_term_reconciled"


class AcademySessionStatus(str, Enum):
    SCHEDULED = "scheduled"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class AttendanceStatus(str, Enum):
    PRESENT = "present"
    ABSENT = "absent"
    LATE = "late"
    EXCUSED = "excused"


class PaymentStatus(str, Enum):
    PENDING = "pending"
    PAID = "paid"
    FAILED = "failed"
    REFUNDED = "refunded"        # the discretionary fee-return, if the student clears both test phases


class ConsentDocumentType(str, Enum):
    ENROLLMENT_AGREEMENT = "enrollment_agreement"
    RISK_DISCLOSURE = "risk_disclosure"
    PROGRAMME_POLICIES = "programme_policies"
    EVALUATION_TERMS = "evaluation_terms"   # deprecated; retained for historical evidence only
    LAB_MEMBERSHIP_AGREEMENT = "lab_membership_agreement"
    LAB_RISK_ACKNOWLEDGEMENT = "lab_risk_acknowledgement"


class ConsentTemplateStatus(str, Enum):
    DRAFT = "draft"
    PUBLISHED = "published"
    RETIRED = "retired"


class ConsentStatus(str, Enum):
    PENDING_VERIFICATION = "pending_verification"
    VERIFIED = "verified"
    REJECTED = "rejected"
    SUPERSEDED = "superseded"


class ConsentCaptureMethod(str, Enum):
    SIGNED_PDF_UPLOAD = "signed_pdf_upload"
    LEGACY = "legacy"


class ConsentIntegrityStatus(str, Enum):
    VERIFIED = "verified"
    UNRECONCILED = "unreconciled"
    MISSING = "missing"
    MISMATCH = "mismatch"


class ConsentArtifactSecurityStatus(str, Enum):
    QUARANTINED = "quarantined"
    CLEAN = "clean"
    REJECTED = "rejected"
    SCAN_ERROR = "scan_error"
    LEGACY_UNSCANNED = "legacy_unscanned"
    STRUCTURAL_ONLY = "structural_only"
    CHECKSUM_MISMATCH = "checksum_mismatch"


class ConsentArtifactKind(str, Enum):
    TEMPLATE = "template"
    SIGNED_CONSENT = "signed_consent"


class ConsentSecurityEventType(str, Enum):
    QUARANTINED = "quarantined"
    CHECK_COMPLETED = "check_completed"
    PROMOTED = "promoted"
    DOWNLOAD_ALLOWED = "download_allowed"
    DOWNLOAD_DENIED = "download_denied"
    CHECKSUM_FAILED = "checksum_failed"


class ConsentAuditEventType(str, Enum):
    CONSENT_CREATED = "consent_created"
    ARTIFACT_UPLOADED = "artifact_uploaded"
    SUBMITTED_FOR_VERIFICATION = "submitted_for_verification"
    VERIFIED = "verified"
    REJECTED = "rejected"
    SUPERSEDED = "superseded"
    DOWNLOADED = "downloaded"
    INTEGRITY_VERIFIED = "integrity_verified"
    INTEGRITY_FAILED = "integrity_failed"
    LEGACY_BACKFILLED = "legacy_backfilled"
    LEGACY_RECONCILED = "legacy_reconciled"


class EvaluationStatus(str, Enum):
    NOT_STARTED = "not_started"
    IN_PROGRESS = "in_progress"
    PASSED = "passed"
    FAILED = "failed"


class EvaluationRetryPaymentStatus(str, Enum):
    PENDING = "pending"
    PAID = "paid"
    FAILED = "failed"
    REFUNDED = "refunded"


class PaymentSource(str, Enum):
    MANUAL = "manual"
    GATEWAY_LINK = "gateway_link"


class ProductType(str, Enum):
    ACADEMY = "academy"
    WOLVS_FLOOR = "wolvs_floor"
    LAB = "lab"


class BillingCycle(str, Enum):
    ONE_TIME = "one_time"
    MONTHLY = "monthly"


class SubscriptionStatus(str, Enum):
    ACTIVE = "active"
    PAST_DUE = "past_due"
    EXPIRED = "expired"
    CANCELLED = "cancelled"


class BillingOrderPurpose(str, Enum):
    ACADEMY_COURSE_FEE = "academy_course_fee"
    LAB_INITIAL_MEMBERSHIP = "lab_initial_membership"
    LAB_MEMBERSHIP_RENEWAL = "lab_membership_renewal"


class BillingOrderStatus(str, Enum):
    PENDING = "pending"
    PAID = "paid"
    CANCELLED = "cancelled"
    EXPIRED = "expired"


class EvaluationPhase(str, Enum):
    WOLVS_PRE_EVALUATION = "wolvs_pre_evaluation"
    WOLVS_FINAL_EVALUATION = "wolvs_final_evaluation"


class LeadStatus(str, Enum):
    NEW = "new"
    ASSIGNED = "assigned"
    CONTACTED = "contacted"
    FOLLOW_UP = "follow_up"
    INTERESTED = "interested"
    VISIT_SCHEDULED = "visit_scheduled"
    CONVERTED = "converted"
    NOT_INTERESTED = "not_interested"
    UNREACHABLE = "unreachable"
    CLOSED = "closed"


class AppointmentMode(str, Enum):
    OFFLINE = "offline"
    PHONE = "phone"
    VIDEO = "video"


class AppointmentStatus(str, Enum):
    SCHEDULED = "scheduled"
    COMPLETED = "completed"
    CANCELLED = "cancelled"
    NO_SHOW = "no_show"
    RESCHEDULED = "rescheduled"


class AccountStatus(str, Enum):
    ACTIVE = "active"            # may authenticate
    DISABLED = "disabled"        # retained for audit history; cannot authenticate


class IdentityRole(str, Enum):
    """Authorisation roles. These are not product memberships: Academy, Lab,
    Floor and Mind participation belong to their own domains."""

    MEMBER = "member"
    STAFF = "staff"
    MENTOR = "mentor"
    ADMIN = "admin"
