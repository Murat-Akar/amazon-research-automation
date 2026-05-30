"""
Kullanıcı ayarları endpoint'leri.
Filtre kuralları ve sistem parametreleri buradan yönetilir.
"""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from pydantic import BaseModel
from datetime import datetime
from typing import Optional

from backend.database import get_db
from backend.models.score import FilterSettings
from backend.config import settings
from backend.utils.logger import setup_logger

logger = setup_logger(__name__)
router = APIRouter()

# Varsayılan ayarlar — ilk kurulumda veritabanına yazılır
DEFAULT_SETTINGS = {
    "filter_min_price": ("15.0", "Minimum ürün fiyatı ($)"),
    "filter_max_price": ("70.0", "Maksimum ürün fiyatı ($)"),
    "filter_min_rating": ("3.5", "Minimum yıldız puanı"),
    "filter_min_reviews": ("0", "Minimum yorum sayısı"),
    "excluded_categories": ("food,chemical,hazmat,grocery", "Hariç tutulacak kategoriler (virgülle ayrılmış)"),
    "preferred_categories": ("mechanical,hardware,household,tools", "Tercih edilen kategoriler (virgülle ayrılmış)"),
    "filter_price_enabled": ("true", "Fiyat filtresini aktif et"),
    "filter_category_enabled": ("true", "Kategori filtresini aktif et"),
    "filter_rating_enabled": ("false", "Rating filtresini aktif et"),
}


class SettingUpdate(BaseModel):
    """Ayar güncelleme isteği."""
    value: str
    description: Optional[str] = None


class SettingResponse(BaseModel):
    """Ayar yanıtı."""
    key: str
    value: str
    description: Optional[str]
    updated_at: datetime

    model_config = {"from_attributes": True}


def _seed_defaults(db: Session) -> None:
    """Veritabanında olmayan varsayılan ayarları ekler."""
    for key, (value, description) in DEFAULT_SETTINGS.items():
        existing = db.query(FilterSettings).filter(FilterSettings.key == key).first()
        if not existing:
            db.add(FilterSettings(key=key, value=value, description=description))
    db.commit()


@router.get("/", summary="Tüm ayarları getir")
async def get_all_settings(db: Session = Depends(get_db)):
    """Tüm filtre ve sistem ayarlarını döner."""
    _seed_defaults(db)
    settings_list = db.query(FilterSettings).order_by(FilterSettings.key).all()
    return [SettingResponse.model_validate(s) for s in settings_list]


@router.get("/{key}", response_model=SettingResponse, summary="Tek ayar getir")
async def get_setting(key: str, db: Session = Depends(get_db)):
    """Belirli bir ayarın değerini döner."""
    _seed_defaults(db)
    setting = db.query(FilterSettings).filter(FilterSettings.key == key).first()
    if not setting:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail=f"Ayar bulunamadı: {key}")
    return setting


@router.put("/{key}", response_model=SettingResponse, summary="Ayar güncelle")
async def update_setting(key: str, update: SettingUpdate, db: Session = Depends(get_db)):
    """Bir ayarın değerini günceller."""
    setting = db.query(FilterSettings).filter(FilterSettings.key == key).first()
    if not setting:
        # Yeni ayar oluştur
        setting = FilterSettings(key=key, value=update.value, description=update.description)
        db.add(setting)
    else:
        setting.value = update.value
        if update.description:
            setting.description = update.description

    db.commit()
    db.refresh(setting)
    logger.info(f"Ayar güncellendi: {key} = {update.value}")
    return setting


@router.post("/reset", summary="Ayarları sıfırla")
async def reset_settings(db: Session = Depends(get_db)):
    """Tüm ayarları varsayılan değerlere döndürür."""
    for key, (value, description) in DEFAULT_SETTINGS.items():
        setting = db.query(FilterSettings).filter(FilterSettings.key == key).first()
        if setting:
            setting.value = value
        else:
            db.add(FilterSettings(key=key, value=value, description=description))
    db.commit()
    logger.info("Tüm ayarlar varsayılana döndürüldü.")
    return {"message": "Ayarlar sıfırlandı."}
