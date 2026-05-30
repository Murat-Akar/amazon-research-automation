"""
Tarama başlatma ve durum takibi endpoint'leri.
"""

from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from sqlalchemy.orm import Session
from pydantic import BaseModel
from datetime import datetime
from backend.database import get_db
from backend.models.product import Scan
from backend.utils.logger import setup_logger

logger = setup_logger(__name__)
router = APIRouter()


class ScanStartRequest(BaseModel):
    """Tarama başlatma isteği."""
    category: str
    max_pages: int = 5

    model_config = {
        "json_schema_extra": {
            "examples": [{"category": "tools", "max_pages": 3}]
        }
    }


class ScanResponse(BaseModel):
    """Tarama yanıtı."""
    id: int
    category: str
    status: str
    started_at: datetime
    completed_at: datetime | None
    products_found: int
    products_filtered: int
    products_rejected: int
    error_message: str | None

    model_config = {"from_attributes": True}


@router.post("/start", response_model=ScanResponse, summary="Yeni tarama başlat")
async def start_scan(
    request: ScanStartRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
):
    """
    Verilen kategori için yeni bir Amazon New Releases taraması başlatır.
    Tarama arka planda çalışır, anında scan ID döner.
    """
    scan = Scan(category=request.category, status="running")
    db.add(scan)
    db.commit()
    db.refresh(scan)

    logger.info(f"Tarama başlatıldı: ID={scan.id}, Kategori={request.category}")

    from backend.scrapers.scan_service import run_scan
    background_tasks.add_task(run_scan, scan_id=scan.id, category=request.category, max_pages=request.max_pages)

    return scan


@router.get("/{scan_id}/status", response_model=ScanResponse, summary="Tarama durumu")
async def get_scan_status(scan_id: int, db: Session = Depends(get_db)):
    """Belirli bir taramanın güncel durumunu döner."""
    scan = db.query(Scan).filter(Scan.id == scan_id).first()
    if not scan:
        raise HTTPException(status_code=404, detail=f"Tarama bulunamadı: ID={scan_id}")
    return scan


@router.get("/", summary="Tüm taramalar")
async def list_scans(db: Session = Depends(get_db)):
    """Tüm taramaları listeler (en yeni önce)."""
    scans = db.query(Scan).order_by(Scan.started_at.desc()).limit(50).all()
    return scans


