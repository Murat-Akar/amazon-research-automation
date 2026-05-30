"""
Ürün listeleme ve detay endpoint'leri.
"""

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import desc
from pydantic import BaseModel
from datetime import datetime
from typing import Optional

from backend.database import get_db
from backend.models.product import Product, ProductStatus
from backend.utils.logger import setup_logger

logger = setup_logger(__name__)
router = APIRouter()


class ProductResponse(BaseModel):
    """Ürün listesi için özet bilgi."""
    id: int
    asin: str
    title: str
    price: Optional[float]
    category: Optional[str]
    rating: Optional[float]
    review_count: Optional[int]
    bsr: Optional[int]
    status: str
    discovered_at: datetime

    model_config = {"from_attributes": True}


class ProductDetailResponse(ProductResponse):
    """Tek ürün detay bilgisi."""
    image_url: Optional[str]
    amazon_url: Optional[str]
    product_type: Optional[str]
    complexity: Optional[str]
    pl_suitability: Optional[str]
    rejection_reason: Optional[str]
    scan_id: Optional[int]
    updated_at: datetime


@router.get("/", summary="Ürün listesi")
async def list_products(
    db: Session = Depends(get_db),
    status: Optional[str] = Query(None, description="Durum filtresi: new, filtered, analyzed, scored, rejected"),
    min_price: Optional[float] = Query(None),
    max_price: Optional[float] = Query(None),
    category: Optional[str] = Query(None),
    sort_by: str = Query("discovered_at", description="Sıralama alanı"),
    order: str = Query("desc", description="asc veya desc"),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
):
    """
    Ürünleri listeler. Filtreleme, sıralama ve sayfalama destekler.
    """
    query = db.query(Product)

    # Filtreler
    if status:
        query = query.filter(Product.status == status)
    if min_price is not None:
        query = query.filter(Product.price >= min_price)
    if max_price is not None:
        query = query.filter(Product.price <= max_price)
    if category:
        query = query.filter(Product.category.ilike(f"%{category}%"))

    # Sıralama
    sort_column = getattr(Product, sort_by, Product.discovered_at)
    if order == "desc":
        query = query.order_by(desc(sort_column))
    else:
        query = query.order_by(sort_column)

    # Toplam kayıt sayısı
    total = query.count()

    # Sayfalama
    offset = (page - 1) * page_size
    products = query.offset(offset).limit(page_size).all()

    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "products": [ProductResponse.model_validate(p) for p in products],
    }


@router.get("/{asin}", response_model=ProductDetailResponse, summary="Ürün detayı")
async def get_product(asin: str, db: Session = Depends(get_db)):
    """ASIN ile tek ürünün tüm detaylarını döner."""
    product = db.query(Product).filter(Product.asin == asin).first()
    if not product:
        raise HTTPException(status_code=404, detail=f"Ürün bulunamadı: ASIN={asin}")
    return product


@router.get("/stats/summary", summary="Özet istatistikler")
async def get_stats(db: Session = Depends(get_db)):
    """Pipeline boyunca ürün sayılarının özeti."""
    total = db.query(Product).count()
    by_status = {}
    for status in ProductStatus:
        count = db.query(Product).filter(Product.status == status).count()
        by_status[status.value] = count

    return {"total": total, "by_status": by_status}
