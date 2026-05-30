"""
FastAPI uygulama giriş noktası.
Sunucuyu başlatmak için: uvicorn backend.main:app --reload
"""

from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.config import settings
from backend.database import create_tables
from backend.utils.logger import setup_logger

logger = setup_logger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Uygulama başlarken ve kapanırken çalışır."""
    # Başlangıç
    logger.info("Amazon Research System başlatılıyor...")
    create_tables()
    logger.info(f"Ortam: {settings.app_env}")
    yield
    # Kapanış
    logger.info("Uygulama kapatılıyor.")


app = FastAPI(
    title="Amazon Research API",
    description="AI-Powered Amazon Product Research System",
    version="0.1.0",
    lifespan=lifespan,
)

# CORS — React frontend'in API'ye erişebilmesi için
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# API route'larını ekle (Faz 1.4'te doldurulacak)
from backend.api import routes_scan, routes_products, routes_settings, routes_categories, routes_analysis  # noqa: E402
app.include_router(routes_scan.router, prefix="/api/scan", tags=["Scan"])
app.include_router(routes_products.router, prefix="/api/products", tags=["Products"])
app.include_router(routes_settings.router, prefix="/api/settings", tags=["Settings"])
app.include_router(routes_categories.router, prefix="/api/categories", tags=["Categories"])
app.include_router(routes_analysis.router, prefix="/api/analysis", tags=["Analysis"])


@app.get("/", tags=["Health"])
async def root():
    """Sağlık kontrolü endpoint'i."""
    return {"status": "ok", "app": "Amazon Research System", "version": "0.1.0"}


@app.get("/health", tags=["Health"])
async def health_check():
    """Detaylı sağlık kontrolü."""
    return {
        "status": "ok",
        "environment": settings.app_env,
        "database": settings.database_url,
        "keepa_configured": bool(settings.keepa_api_key),
        "anthropic_configured": bool(settings.anthropic_api_key),
    }
