"""
Kategori yönetimi endpoint'leri.
"""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel
from datetime import datetime
from typing import Optional

from backend.database import get_db
from backend.models.category import Category
from backend.scrapers.scan_service import get_next_category
from backend.utils.logger import setup_logger

logger = setup_logger(__name__)
router = APIRouter()


class CategoryResponse(BaseModel):
    id: int
    slug: str
    display_name: str
    url: str
    parent_id: Optional[int]
    priority: int
    is_active: bool
    cooldown_days: int
    last_scanned_at: Optional[datetime]
    total_products_found: int
    scan_count: int

    model_config = {"from_attributes": True}


class CategoryUpdate(BaseModel):
    is_active: Optional[bool] = None
    priority: Optional[int] = None
    cooldown_days: Optional[int] = None


@router.get("/", summary="Tum kategoriler")
async def list_categories(db: Session = Depends(get_db)):
    """Tüm kategorileri döner — üst kategoriler önce, sonra alt kategoriler."""
    cats = db.query(Category).order_by(Category.priority, Category.slug).all()
    return [CategoryResponse.model_validate(c) for c in cats]


@router.get("/next", response_model=CategoryResponse, summary="Siradaki taranacak kategori")
async def next_category(db: Session = Depends(get_db)):
    """Cooldown süresi geçmiş, en yüksek öncelikli kategoriyi döner."""
    cat = get_next_category(db)
    if not cat:
        raise HTTPException(status_code=404, detail="Taranacak kategori yok — tüm kategoriler cooldown'da.")
    return cat


@router.patch("/{slug}", response_model=CategoryResponse, summary="Kategori guncelle")
async def update_category(slug: str, update: CategoryUpdate, db: Session = Depends(get_db)):
    """Bir kategorinin priority, is_active veya cooldown_days değerini günceller."""
    cat = db.query(Category).filter(Category.slug == slug).first()
    if not cat:
        raise HTTPException(status_code=404, detail=f"Kategori bulunamadi: {slug}")

    if update.is_active is not None:
        cat.is_active = update.is_active
    if update.priority is not None:
        cat.priority = update.priority
    if update.cooldown_days is not None:
        cat.cooldown_days = update.cooldown_days

    db.commit()
    db.refresh(cat)
    logger.info(f"Kategori guncellendi: {slug}")
    return cat
