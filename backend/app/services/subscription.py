import calendar
from datetime import date

from sqlmodel import Session, select

from app.models import Enrollment, Product, Subscription
from app.models.enums import BillingCycle, ProductType, SubscriptionStatus


def add_one_month(d: date) -> date:
    """Calendar-correct month addition using only the stdlib — no new
    dependency for something this small. Clamps to the last valid day
    of the target month (e.g. Jan 31 + 1 month -> Feb 28/29)."""
    month = d.month + 1
    year = d.year + (month - 1) // 12
    month = ((month - 1) % 12) + 1
    day = min(d.day, calendar.monthrange(year, month)[1])
    return date(year, month, day)


def advance_subscription_if_recurring(session: Session, enrollment_id) -> None:
    """Called after ANY payment (manual or webhook) succeeds for an
    enrollment. If that enrollment's product is a recurring one and it has
    an active subscription, push next_billing_date forward one cycle. A
    no-op for Academy (one_time) enrollments."""
    enrollment = session.get(Enrollment, enrollment_id)
    if enrollment is None:
        return

    product = session.get(Product, enrollment.product_id)
    # The only current monthly products are Lab (whose periods are advanced by
    # the purpose-aware Lab service) and planned Floor (lead-only). This legacy
    # helper must therefore never advance a current product subscription.
    if product is None or product.type in (ProductType.LAB, ProductType.WOLVS_FLOOR) or product.billing_cycle != BillingCycle.MONTHLY:
        return

    subscription = session.exec(
        select(Subscription).where(Subscription.enrollment_id == enrollment_id)
    ).first()
    if subscription is None:
        return

    subscription.next_billing_date = add_one_month(subscription.next_billing_date)
    # Terminal status: never reactivate a CANCELLED subscription.
    if subscription.status == SubscriptionStatus.CANCELLED:
        return
    if subscription.status != SubscriptionStatus.ACTIVE:
        subscription.status = SubscriptionStatus.ACTIVE
    session.add(subscription)
