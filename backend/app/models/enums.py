from enum import Enum


class EnrollmentStatus(str, Enum):
    PENDING = "pending"          # created, awaiting legal consent + payment
    ACTIVE = "active"            # consent signed, fee paid, in training
    COMPLETED = "completed"      # finished the 3-month program
    WITHDRAWN = "withdrawn"      # dropped out


class PaymentStatus(str, Enum):
    PENDING = "pending"
    PAID = "paid"
    FAILED = "failed"
    REFUNDED = "refunded"        # the discretionary fee-return, if the student clears both test phases


class ConsentDocumentType(str, Enum):
    ENROLLMENT_AGREEMENT = "enrollment_agreement"
    RISK_DISCLOSURE = "risk_disclosure"
    EVALUATION_TERMS = "evaluation_terms"   # spells out: performance-contingent opportunity, not a guarantee


class EvaluationPhase(str, Enum):
    PART_1_EVALUATION = "part_1_evaluation"          # passes the prop firm's rules-based evaluation
    PART_2_FUNDED_DISCIPLINE = "part_2_funded_discipline"  # trades the funded account with discipline to a payout


class EvaluationStatus(str, Enum):
    NOT_STARTED = "not_started"
    IN_PROGRESS = "in_progress"
    PASSED = "passed"
    FAILED = "failed"


class PaymentSource(str, Enum):
    MANUAL = "manual"
    GATEWAY_LINK = "gateway_link"


class ProductType(str, Enum):
    ACADEMY = "academy"
    WOLVS_FLOOR = "wolvs_floor"


class BillingCycle(str, Enum):
    ONE_TIME = "one_time"
    MONTHLY = "monthly"


class SubscriptionStatus(str, Enum):
    ACTIVE = "active"
    PAST_DUE = "past_due"
    CANCELLED = "cancelled"


class EvaluationPhase(str, Enum):
    WOLVS_PRE_EVALUATION = "wolvs_pre_evaluation"
    WOLVS_FINAL_EVALUATION = "wolvs_final_evaluation"


class LeadStatus(str, Enum):
    NEW = "new"
    CONTACTED = "contacted"
    CONVERTED = "converted"
    CLOSED = "closed"