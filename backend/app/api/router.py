from fastapi import APIRouter
from app.api.routes import (
    admin,
    admin_ai,
    admin_market_data,
    ai,
    alerts,
    auth,
    market,
    news,
    notifications,
    portfolio,
    predictions,
    risk,
    stocks,
    watchlist,
)

api_router = APIRouter()

api_router.include_router(auth.router)
api_router.include_router(stocks.router)
api_router.include_router(watchlist.router)
api_router.include_router(predictions.router)
api_router.include_router(ai.router)
api_router.include_router(portfolio.router)
api_router.include_router(risk.router)
api_router.include_router(alerts.router)
api_router.include_router(notifications.router)
api_router.include_router(admin.router)
api_router.include_router(admin_ai.router)
api_router.include_router(market.router)
api_router.include_router(news.router)
api_router.include_router(admin_market_data.router)
