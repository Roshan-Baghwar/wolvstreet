from typing import List
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlmodel import Session, select

from app.core.deps import get_current_admin, get_session
from app.models import AdminUser, Product
from app.schemas.product import ProductCreateRequest, ProductResponse

router = APIRouter(prefix="/products", tags=["products"])


@router.post("", response_model=ProductResponse, status_code=status.HTTP_201_CREATED)
def create_product(
    payload: ProductCreateRequest,
    session: Session = Depends(get_session),
    _admin: AdminUser = Depends(get_current_admin),
) -> Product:
    product = Product(
        name=payload.name,
        type=payload.type,
        price=payload.price,
        billing_cycle=payload.billing_cycle,
        duration_months=payload.duration_months,
    )
    session.add(product)
    session.commit()
    session.refresh(product)
    return product


@router.get("", response_model=List[ProductResponse])
def list_products(
    session: Session = Depends(get_session),
    _admin: AdminUser = Depends(get_current_admin),
) -> List[Product]:
    return list(session.exec(select(Product)))


@router.get("/{product_id}", response_model=ProductResponse)
def get_product(
    product_id: UUID,
    session: Session = Depends(get_session),
    _admin: AdminUser = Depends(get_current_admin),
) -> Product:
    product = session.get(Product, product_id)
    if product is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found.")
    return product