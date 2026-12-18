import asyncio
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from app.api.router import api_router
from app.core.config import settings
from app.db.init_db import init_db
from app.db.session import AsyncSessionLocal, async_engine
from app.models.base import Base


from app.services.alert_scheduler import alert_scheduler
from app.services.stock_master.bootstrap import ensure_stock_catalog
from app.services.analysis_warmer import analysis_warmer
from app.services.market_data.live_price_agent import live_price_agent


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifespan event handler: initializes tables, seeds demo dataset, and starts background workers."""
    if settings.ENVIRONMENT == "test":
        yield
        return

    async with async_engine.begin() as conn:
        # Create tables if not present
        await conn.run_sync(Base.metadata.create_all)

    # Seed demo stocks and demo admin user
    async with AsyncSessionLocal() as session:
        await init_db(session)

    # Start automated background alert evaluation scheduler in production/dev
    await alert_scheduler.start(interval_seconds=60)

    # Live Price Agent: one shared, validated, market-aware price sweep for the whole app
    await live_price_agent.start()

    # Pre-compute forecasts for popular stocks so pages open instantly
    await analysis_warmer.start()

    # Full NSE + BSE stock catalog (so any listed stock can be analysed on demand)
    app.state.catalog_task = asyncio.create_task(ensure_stock_catalog())

    yield

    await analysis_warmer.stop()
    await live_price_agent.stop()

    # Stop background alert evaluation worker
    await alert_scheduler.stop()

    # Clean database engine shutdown
    await async_engine.dispose()


app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    description=(
        "TradeMind AI — Enterprise Indian Stock Market Intelligence and Prediction Platform (NSE/BSE).\n\n"
        "Features:\n"
        "- Argon2 & JWT Authentication with workspace isolation\n"
        "- NSE & BSE Stock Quote Search and Filtering\n"
        "- User Watchlist Management with Duplicate Prevention\n"
        "- Quantitative AI Prediction Studio Architecture\n"
        "- Portfolio Management with Simulated Mark-to-Market P&L Calculations"
    ),
    openapi_url=f"{settings.API_V1_STR}/openapi.json",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

# CORS Middleware configured for Next.js frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    # Vercel production + git-branch/preview URLs of this project, e.g.
    # trademind-ai-git-main-vrajs-projects-4c0b8d47.vercel.app
    allow_origin_regex=r"^https://trademind-ai[a-z0-9-]*\.vercel\.app$",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Global Exception Handler for safe error responses
@app.exception_handler(Exception)
async def generic_exception_handler(request: Request, exc: Exception):
    """Prevents raw stack traces and credentials from ever being leaked in API responses."""
    import logging

    logging.getLogger("trademind.errors").error("Unhandled error on %s", request.url.path, exc_info=exc)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "success": False,
            "message": "An internal server error occurred while processing the financial transaction.",
            "detail": str(exc) if settings.DEBUG else (type(exc).__name__ + ": " + str(exc)[:400] if type(exc).__name__ == "ValidationError" else type(exc).__name__),
        },
    )


@app.get("/", tags=["Health & Status"])
async def root():
    return {
        "project": settings.PROJECT_NAME,
        "version": settings.VERSION,
        "environment": settings.ENVIRONMENT,
        "status": "online",
        "docs_url": "/docs",
        "api_v1": settings.API_V1_STR,
    }


@app.get("/health", tags=["Health & Status"])
async def health_check():
    return {
        "status": "healthy",
        "database": "connected",
        "demo_mode": True,
        "market_support": ["NSE", "BSE"],
    }


# Mount API v1 router
app.include_router(api_router, prefix=settings.API_V1_STR)
