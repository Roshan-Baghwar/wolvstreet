"""Authoritative commercial-operation policy for current products.

Public lead capture is intentionally outside this policy: Academy, Lab, and
Floor may all receive leads.  This module governs only enrollment and the
trusted financial/access lifecycle behind the authenticated admin API.
"""
from dataclasses import dataclass
from enum import Enum

from fastapi import HTTPException

from app.models.enums import BillingOrderPurpose, ProductType


class ProductOperation(str, Enum):
    ENROLLMENT = "enrollment"
    GENERIC_ENROLLMENT_STATUS = "generic_enrollment_status"
    GENERIC_PAYMENT = "generic_payment"
    GENERIC_SUBSCRIPTION = "generic_subscription"
    ACTIVATION = "activation"


@dataclass(frozen=True)
class ProductOperationPolicy:
    classification: str
    enrollment_available: bool
    billing_purposes: frozenset[BillingOrderPurpose]
    generic_subscription_available: bool
    activation_owner: str | None


PRODUCT_OPERATION_POLICIES = {
    ProductType.ACADEMY: ProductOperationPolicy(
        classification="commercially_active",
        enrollment_available=True,
        billing_purposes=frozenset({BillingOrderPurpose.ACADEMY_COURSE_FEE}),
        generic_subscription_available=False,
        activation_owner="academy_lifecycle",
    ),
    ProductType.LAB: ProductOperationPolicy(
        classification="commercially_active",
        enrollment_available=True,
        billing_purposes=frozenset({
            BillingOrderPurpose.LAB_INITIAL_MEMBERSHIP,
            BillingOrderPurpose.LAB_MEMBERSHIP_RENEWAL,
        }),
        generic_subscription_available=False,
        activation_owner="lab_membership",
    ),
    ProductType.WOLVS_FLOOR: ProductOperationPolicy(
        classification="lead_only",
        enrollment_available=False,
        billing_purposes=frozenset(),
        generic_subscription_available=False,
        activation_owner=None,
    ),
}


_ERRORS = {
    (ProductType.WOLVS_FLOOR, ProductOperation.ENROLLMENT): (
        "floor_enrollment_not_available",
        "WOLVS Floor is lead-only and is not available for enrollment.",
    ),
    (ProductType.WOLVS_FLOOR, ProductOperation.GENERIC_ENROLLMENT_STATUS): (
        "floor_enrollment_not_available",
        "Historical WOLVS Floor enrollments are read-only.",
    ),
    (ProductType.WOLVS_FLOOR, ProductOperation.GENERIC_PAYMENT): (
        "floor_billing_not_available",
        "WOLVS Floor billing and payment collection are not available.",
    ),
    (ProductType.WOLVS_FLOOR, ProductOperation.GENERIC_SUBSCRIPTION): (
        "floor_subscription_not_available",
        "WOLVS Floor subscriptions are not available.",
    ),
    (ProductType.WOLVS_FLOOR, ProductOperation.ACTIVATION): (
        "floor_activation_not_available",
        "WOLVS Floor has no active commercial access lifecycle.",
    ),
    (ProductType.ACADEMY, ProductOperation.GENERIC_ENROLLMENT_STATUS): (
        "academy_lifecycle_action_required",
        "Academy status is owned by course-fee settlement and explicit lifecycle actions.",
    ),
    (ProductType.ACADEMY, ProductOperation.GENERIC_PAYMENT): (
        "academy_billing_order_required",
        "Use the trusted Academy course-fee BillingOrder workflow.",
    ),
    (ProductType.ACADEMY, ProductOperation.GENERIC_SUBSCRIPTION): (
        "academy_subscription_not_supported",
        "Academy access is represented by an AcademyEnrollmentTerm, not a subscription.",
    ),
    (ProductType.LAB, ProductOperation.GENERIC_ENROLLMENT_STATUS): (
        "lab_membership_action_required",
        "Lab status is owned by paid membership periods and reconciliation.",
    ),
    (ProductType.LAB, ProductOperation.GENERIC_PAYMENT): (
        "lab_billing_order_required",
        "Use the trusted Lab initial or renewal BillingOrder workflow.",
    ),
    (ProductType.LAB, ProductOperation.GENERIC_SUBSCRIPTION): (
        "lab_membership_action_required",
        "Lab subscriptions are created and advanced only by paid membership orders.",
    ),
}


def policy_for(product_type: ProductType) -> ProductOperationPolicy:
    try:
        return PRODUCT_OPERATION_POLICIES[product_type]
    except KeyError as exc:
        raise HTTPException(409, {
            "reason_code": "unsupported_product_operation",
            "message": "This product type has no supported commercial lifecycle.",
        }) from exc


def require_operation(product_type: ProductType, operation: ProductOperation) -> ProductOperationPolicy:
    policy = policy_for(product_type)
    allowed = (
        operation == ProductOperation.ENROLLMENT and policy.enrollment_available
    ) or (
        operation == ProductOperation.ACTIVATION and policy.activation_owner is not None
    ) or (
        operation == ProductOperation.GENERIC_SUBSCRIPTION and policy.generic_subscription_available
    )
    # Generic status and generic payment writes are intentionally unsupported
    # for every current product. Academy and Lab each have narrow trusted APIs.
    if allowed:
        return policy
    reason_code, message = _ERRORS.get(
        (product_type, operation),
        ("unsupported_product_operation", "This operation is not supported for the product."),
    )
    raise HTTPException(409, {"reason_code": reason_code, "message": message})


def require_billing_purpose(product_type: ProductType, purpose: BillingOrderPurpose) -> None:
    policy = policy_for(product_type)
    if purpose in policy.billing_purposes:
        return
    if product_type == ProductType.WOLVS_FLOOR:
        reason_code = "floor_billing_not_available"
        message = "WOLVS Floor billing orders are not available."
    else:
        reason_code = "billing_order_purpose_product_mismatch"
        message = "The billing-order purpose does not belong to this product."
    raise HTTPException(409, {"reason_code": reason_code, "message": message})
