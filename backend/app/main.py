from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
import asyncio
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, JSONResponse
import os

from app.core.config import settings
from app.core.database import init_db, AsyncSessionLocal
from app.api import (
    auth, users, goals, activities, dashboard, reviews,
    hiring, expansion, products, market_funds, calendar, notifications, reports, audit
)

async def _monthly_fund_sync_check():
    """Run monthly background refresh from APMI India & SEBI if data is >30 days old or empty."""
    try:
        from sqlalchemy import select
        from app.models.product import MarketFund
        from app.services.fund_sync_service import sync_market_funds

        async with AsyncSessionLocal() as db:
            row = (await db.execute(select(MarketFund.last_updated_at).order_by(MarketFund.last_updated_at.desc()).limit(1))).first()
            needs_sync = row is None or (
                row[0] is not None and (
                    (row[0].replace(tzinfo=timezone.utc) if row[0].tzinfo is None else row[0])
                    < datetime.now(timezone.utc) - timedelta(days=30)
                )
            )
            if needs_sync:
                await sync_market_funds(db, include_aifs=True)
    except Exception as e:
        print(f"Monthly market fund sync notice: {e}", flush=True)

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: Run safe SQLite schema migrations when using SQLite
    if settings.DATABASE_URL.startswith("sqlite"):
        try:
            from scripts.migrate_v2 import run_migration
            db_file = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "mes.db"))
            run_migration(db_file)
        except Exception as e:
            print(f"Startup migration notice: {e}")

    await init_db()
    os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
    try:
        from scripts.seed_demo_data import seed
        await seed()
    except Exception as e:
        print(f"Startup seed notice: {e}")
    asyncio.create_task(_monthly_fund_sync_check())
    yield
    # Shutdown
    pass

app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="ExecFlow — Management Execution & Goal Tracking SaaS Production API",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS + ["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# API Routers
app.include_router(auth.router, prefix=settings.API_V1_PREFIX)
app.include_router(users.router, prefix=settings.API_V1_PREFIX)
app.include_router(goals.router, prefix=settings.API_V1_PREFIX)
app.include_router(activities.router, prefix=settings.API_V1_PREFIX)
app.include_router(dashboard.router, prefix=settings.API_V1_PREFIX)
app.include_router(reviews.router, prefix=settings.API_V1_PREFIX)
app.include_router(hiring.router, prefix=settings.API_V1_PREFIX)
app.include_router(expansion.router, prefix=settings.API_V1_PREFIX)
app.include_router(products.router, prefix=settings.API_V1_PREFIX)
app.include_router(market_funds.router, prefix=settings.API_V1_PREFIX)
app.include_router(calendar.router, prefix=settings.API_V1_PREFIX)
app.include_router(notifications.router, prefix=settings.API_V1_PREFIX)
app.include_router(reports.router, prefix=settings.API_V1_PREFIX)
app.include_router(audit.router, prefix=settings.API_V1_PREFIX)

# Static file serving for uploads
os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
app.mount("/uploads", StaticFiles(directory=settings.UPLOAD_DIR), name="uploads")

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    import traceback
    error_trace = traceback.format_exc()
    print("UNHANDLED SERVER ERROR:", error_trace, flush=True)
    return JSONResponse(
        status_code=500,
        content={"detail": f"Internal Server Error: {str(exc)}"}
    )

@app.get("/health")
async def health():
    return {"status": "healthy", "service": "ExecFlow Backend API", "version": settings.APP_VERSION}

frontend_dist = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "frontend", "dist"))

@app.get("/")
async def root(request: Request):
    accept = request.headers.get("accept", "")
    # If request is from browser requesting HTML and frontend dist exists, serve the SPA index
    if "text/html" in accept and os.path.exists(os.path.join(frontend_dist, "index.html")):
        return FileResponse(os.path.join(frontend_dist, "index.html"))
    return {
        "app": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "status": "running",
        "docs": "/docs",
        "endpoints": [
            f"{settings.API_V1_PREFIX}/auth",
            f"{settings.API_V1_PREFIX}/users",
            f"{settings.API_V1_PREFIX}/goals",
            f"{settings.API_V1_PREFIX}/activities",
            f"{settings.API_V1_PREFIX}/dashboard",
            f"{settings.API_V1_PREFIX}/reviews",
            f"{settings.API_V1_PREFIX}/hiring",
            f"{settings.API_V1_PREFIX}/expansion",
            f"{settings.API_V1_PREFIX}/products",
            f"{settings.API_V1_PREFIX}/calendar",
            f"{settings.API_V1_PREFIX}/notifications",
            f"{settings.API_V1_PREFIX}/reports",
            f"{settings.API_V1_PREFIX}/audit",
        ]
    }

# Frontend static serving (SPA fallback)
if os.path.exists(frontend_dist):
    assets_dir = os.path.join(frontend_dist, "assets")
    if os.path.exists(assets_dir):
        app.mount("/assets", StaticFiles(directory=assets_dir), name="assets")

    @app.get("/{full_path:path}")
    async def serve_spa(full_path: str, request: Request):
        # Do not catch API or docs
        if full_path.startswith("api") or full_path.startswith("docs") or full_path.startswith("openapi.json"):
            return JSONResponse(status_code=404, content={"detail": "Not found"})
        
        file_path = os.path.join(frontend_dist, full_path)
        if full_path and os.path.exists(file_path) and os.path.isfile(file_path):
            return FileResponse(file_path)
        
        index_file = os.path.join(frontend_dist, "index.html")
        if os.path.exists(index_file):
            return FileResponse(index_file)
        return JSONResponse(status_code=404, content={"detail": "Frontend not found"})
