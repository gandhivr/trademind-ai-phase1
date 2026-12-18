import json
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from typing import List, Optional
from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from app.models.prediction import Prediction, PredictionFeature
from app.models.stock import Stock
from app.schemas.prediction import (
    PredictionAnalyzeRequest,
    PredictionContractResponse,
    PredictionFeatureSchema,
)


class PredictionService:
    @staticmethod
    async def analyze_stock(
        db: AsyncSession,
        user_id: Optional[uuid.UUID],
        req: PredictionAnalyzeRequest,
    ) -> PredictionContractResponse:
        """Validates the stock and returns an explicit not-implemented response contract.
        
        Per Phase 2 specification:
        'Do not generate fabricated AI predictions. Until the actual ML engine is connected,
        return an explicit not-implemented response.'
        """
        # 1. Verify stock exists
        stock_stmt = select(Stock).where(
            Stock.symbol == req.symbol.upper(),
            Stock.exchange == req.exchange.upper(),
            Stock.is_active.is_(True),
        )
        stock_res = await db.execute(stock_stmt)
        stock = stock_res.scalars().first()

        if not stock:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Stock '{req.symbol.upper()}' on exchange '{req.exchange.upper()}' was not found.",
            )

        # 2. Record the analysis audit query in the database with PENDING_MODEL_INTEGRATION status
        prediction_record = Prediction(
            stock_id=stock.id,
            user_id=user_id,
            horizon=req.horizon.upper(),
            forecast_range_low=stock.demo_ltp,
            forecast_range_high=stock.demo_ltp,
            forecast_target=stock.demo_ltp,
            up_probability=Decimal("0.00"),
            down_probability=Decimal("0.00"),
            neutral_probability=Decimal("100.00"),
            confidence_score=Decimal("0.00"),
            signal="NEUTRAL",
            model_version="TradeMind-Alpha-Ensemble-v4.2-STUB",
            risk_classification="NOT_EVALUATED",
            status="PENDING_MODEL_INTEGRATION",
            is_simulated=True,
            raw_parameters=json.dumps(req.parameters) if req.parameters else None,
        )
        db.add(prediction_record)
        await db.commit()
        await db.refresh(prediction_record)

        # 3. Return explicit structured contract matching schema requirements
        return PredictionContractResponse(
            id=prediction_record.id,
            symbol=stock.symbol,
            exchange=stock.exchange,
            current_price=stock.demo_ltp,
            price_timestamp=datetime.now(timezone.utc),
            forecast_horizon=req.horizon.upper(),
            expected_return=None,
            forecast_price_range=None,
            probabilities=None,
            confidence_score=None,
            signal=None,
            model_version="TradeMind-Alpha-v4.2-LSTM-Transformer (Pending ML Engine)",
            risk_classification=None,
            feature_explanations=[],
            data_freshness="Simulated Demo Data",
            status="PENDING_MODEL_INTEGRATION",
            message=(
                f"Prediction analysis request for {stock.symbol} ({stock.exchange}) on {req.horizon} horizon received. "
                "The quantitative ML prediction pipeline is pending backend model weights integration. "
                "Fabricated forecasts are strictly disabled."
            ),
        )

    @staticmethod
    async def get_prediction_history(
        db: AsyncSession,
        user_id: Optional[uuid.UUID] = None,
        symbol: Optional[str] = None,
        skip: int = 0,
        limit: int = 20,
    ) -> List[PredictionContractResponse]:
        """Lists historical prediction queries."""
        stmt = (
            select(Prediction)
            .options(selectinload(Prediction.stock), selectinload(Prediction.features))
            .order_by(Prediction.created_at.desc())
            .offset(skip)
            .limit(limit)
        )

        if user_id:
            stmt = stmt.where(Prediction.user_id == user_id)
        if symbol:
            stmt = stmt.join(Stock).where(Stock.symbol == symbol.upper())

        res = await db.execute(stmt)
        predictions = res.scalars().all()

        results = []
        for p in predictions:
            features = [
                PredictionFeatureSchema(
                    feature_name=f.feature_name,
                    feature_value=f.feature_value,
                    attribution_score=f.attribution_score,
                    category=f.category,
                )
                for f in p.features
            ]

            results.append(
                PredictionContractResponse(
                    id=p.id,
                    symbol=p.stock.symbol if p.stock else "UNKNOWN",
                    exchange=p.stock.exchange if p.stock else "NSE",
                    current_price=p.stock.demo_ltp if p.stock else Decimal("0.00"),
                    price_timestamp=p.created_at,
                    forecast_horizon=p.horizon,
                    expected_return=None,
                    forecast_price_range=None,
                    probabilities=None,
                    confidence_score=p.confidence_score,
                    signal=p.signal,
                    model_version=p.model_version,
                    risk_classification=p.risk_classification,
                    feature_explanations=features,
                    data_freshness="Simulated Historical",
                    status=p.status,
                    message="Historical inference query record.",
                )
            )

        return results

    @staticmethod
    async def get_prediction_by_id(
        db: AsyncSession,
        prediction_id: uuid.UUID,
    ) -> PredictionContractResponse:
        """Fetches a specific prediction query by ID."""
        stmt = (
            select(Prediction)
            .options(selectinload(Prediction.stock), selectinload(Prediction.features))
            .where(Prediction.id == prediction_id)
        )
        res = await db.execute(stmt)
        p = res.scalars().first()

        if not p:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Prediction with ID '{prediction_id}' was not found.",
            )

        features = [
            PredictionFeatureSchema(
                feature_name=f.feature_name,
                feature_value=f.feature_value,
                attribution_score=f.attribution_score,
                category=f.category,
            )
            for f in p.features
        ]

        return PredictionContractResponse(
            id=p.id,
            symbol=p.stock.symbol if p.stock else "UNKNOWN",
            exchange=p.stock.exchange if p.stock else "NSE",
            current_price=p.stock.demo_ltp if p.stock else Decimal("0.00"),
            price_timestamp=p.created_at,
            forecast_horizon=p.horizon,
            expected_return=None,
            forecast_price_range=None,
            probabilities=None,
            confidence_score=p.confidence_score,
            signal=p.signal,
            model_version=p.model_version,
            risk_classification=p.risk_classification,
            feature_explanations=features,
            data_freshness="Simulated Historical",
            status=p.status,
            message="Historical inference query record.",
        )
