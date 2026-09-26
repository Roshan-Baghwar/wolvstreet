from typing import List
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import case, func
from sqlmodel import Session, select

from app.core.deps import get_current_admin, get_session
from app.models import UserAccount, Enrollment, EnrollmentStatus, Product
from app.models import EvaluationCycle, EvaluationRetryPayment
from app.models.enums import ProductType, BillingCycle
from app.core.lab_policy import LAB_LAUNCH_PRICE
from app.schemas.product import (
    ProductCreateRequest,
    ProductResponse,
    ProductSummaryResponse,
    ProductUpdateRequest,
)

router = APIRouter(prefix="/products", tags=["products"])


@router.post("", response_model=ProductResponse, status_code=status.HTTP_201_CREATED)
def create_product(
    payload: ProductCreateRequest,
    session: Session = Depends(get_session),
    _admin: UserAccount = Depends(get_current_admin),
) -> Product:
    product = Product(
        name=payload.name,
        type=payload.type,
        price=payload.price,
        billing_cycle=payload.billing_cycle,
        duration_months=payload.duration_months,
        is_active=payload.is_active,
    )
    session.add(product)
    session.commit()
    session.refresh(product)
    return product


@router.get("", response_model=List[ProductResponse])
def list_products(
    session: Session = Depends(get_session),
    _admin: UserAccount = Depends(get_current_admin),
) -> List[Product]:
    return list(session.exec(select(Product)))


@router.get("/management/summaries", response_model=List[ProductSummaryResponse])
def get_product_management_summaries(
    session: Session = Depends(get_session),
    _admin: UserAccount = Depends(get_current_admin),
) -> List[ProductSummaryResponse]:
    counts = {
        product_id: (int(total or 0), int(active or 0))
        for product_id, total, active in session.exec(
            select(
                Enrollment.product_id,
                func.count(Enrollment.id),
                func.sum(case((Enrollment.status == EnrollmentStatus.ACTIVE, 1), else_=0)),
            ).group_by(Enrollment.product_id)
        ).all()
    }
    return [
        ProductSummaryResponse(
            product_id=product_id,
            total_enrollment_count=counts.get(product_id, (0, 0))[0],
            active_enrollment_count=counts.get(product_id, (0, 0))[1],
        )
        for product_id in session.exec(select(Product.id)).all()
    ]


@router.get("/{product_id}", response_model=ProductResponse)
def get_product(
    product_id: UUID,
    session: Session = Depends(get_session),
    _admin: UserAccount = Depends(get_current_admin),
) -> Product:
    product = session.get(Product, product_id)
    if product is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found.")
    return product


@router.patch("/{product_id}", response_model=ProductResponse)
def update_product(
    product_id: UUID,
    payload: ProductUpdateRequest,
    session: Session = Depends(get_session),
    _admin: UserAccount = Depends(get_current_admin),
) -> Product:
    product = session.get(Product, product_id)
    if product is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found.")

    changes = payload.model_dump(exclude_unset=True)
    if product.type == ProductType.LAB:
        billing = changes.get("billing_cycle", product.billing_cycle)
        price = changes.get("price", product.price)
        duration = changes.get("duration_months", product.duration_months)
        if billing != BillingCycle.MONTHLY or price != LAB_LAUNCH_PRICE or duration is not None:
            raise HTTPException(409, "WOLVS Lab requires monthly INR 4,999.00 pricing and no course duration.")
    if product.type == ProductType.ACADEMY:
        # Lock enrollment rows in the same order used by lifecycle writes.
        list(session.exec(select(Enrollment).where(Enrollment.product_id == product_id).order_by(Enrollment.id).with_for_update()))
        billing = changes.get("billing_cycle", product.billing_cycle)
        duration = changes.get("duration_months", product.duration_months)
        configuration_changed = billing != product.billing_cycle or duration != product.duration_months
        if (configuration_changed or changes.get("is_active") is True) and (billing != BillingCycle.ONE_TIME or duration != 3):
            raise HTTPException(409, "Academy requires one-time billing and a three-month duration. Legacy products may be retired or renamed without changing their configuration.")
        if duration != product.duration_months:
            for model in (EvaluationCycle, EvaluationRetryPayment):
                highest = session.exec(select(func.max(model.opportunity_number)).join(Enrollment, Enrollment.id == model.enrollment_id).where(Enrollment.product_id == product_id)).one()
                if highest and (not duration or duration < highest):
                    raise HTTPException(409, "Duration cannot remove an existing paid or used evaluation milestone.")
    for field, value in changes.items():
        setattr(product, field, value)
    session.add(product)
    session.commit()
    session.refresh(product)
    return product


@router.get("/{product_id}/summary", response_model=ProductSummaryResponse)
def get_product_summary(
    product_id: UUID,
    session: Session = Depends(get_session),
    _admin: UserAccount = Depends(get_current_admin),
) -> ProductSummaryResponse:
    if session.get(Product, product_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found.")
    total, active = session.exec(
        select(
            func.count(Enrollment.id),
            func.sum(case((Enrollment.status == EnrollmentStatus.ACTIVE, 1), else_=0)),
        ).where(Enrollment.product_id == product_id)
    ).one()
    return ProductSummaryResponse(
        product_id=product_id,
        total_enrollment_count=int(total or 0),
        active_enrollment_count=int(active or 0),
    )
