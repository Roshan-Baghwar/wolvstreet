"""One Academy course-fee obligation; evaluation fees are separate records."""
from fastapi import HTTPException
from sqlmodel import select

from app.models import Payment, Product
from app.models.enums import PaymentStatus, ProductType


def is_academy(session, enrollment):
    return session.get(Product, enrollment.product_id).type == ProductType.ACADEMY


def require_unpaid_course(session, enrollment, payment_id=None):
    if not is_academy(session, enrollment):
        return
    query = select(Payment).where(Payment.enrollment_id == enrollment.id, Payment.status == PaymentStatus.PAID)
    if payment_id is not None:
        query = query.where(Payment.id != payment_id)
    if session.exec(query).first():
        raise HTTPException(409, "Academy course fee is already paid. Another course payment cannot be collected.")


def pending_course_attempts(session, enrollment):
    if not is_academy(session, enrollment):
        return []
    return list(session.exec(select(Payment).where(Payment.enrollment_id == enrollment.id,
                                                  Payment.status == PaymentStatus.PENDING).order_by(Payment.id)))
