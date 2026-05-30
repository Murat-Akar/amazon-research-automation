"""
Analiz tetikleme endpoint'leri.
Filtreleme, pazar analizi ve puanlama burada başlatılır.
"""

from fastapi import APIRouter, Depends, BackgroundTasks
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import Optional

from backend.database import get_db
from backend.engines.filter_engine import FilterEngine
from backend.utils.logger import setup_logger

logger = setup_logger(__name__)
router = APIRouter()


class FilterResponse(BaseModel):
    """Filtreleme sonucu."""
    total_processed: int
    hard_rejected: int
    soft_filtered: int
    already_processed: int
    message: str


@router.post("/filter", response_model=FilterResponse, summary="Filtrelemeyi calistir")
async def run_filter(
    scan_id: Optional[int] = None,
    db: Session = Depends(get_db),
):
    """
    Status=NEW ürünlere filtre uygular.
    scan_id verilirse sadece o taramanın ürünleri filtrelenir.
    """
    engine = FilterEngine(db=db)
    summary = engine.run(scan_id=scan_id)

    return FilterResponse(
        total_processed=summary.total_processed,
        hard_rejected=summary.hard_rejected,
        soft_filtered=summary.soft_filtered,
        already_processed=summary.already_processed,
        message=str(summary),
    )
