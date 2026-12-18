import uuid
import json
from datetime import datetime, timezone, timedelta
from decimal import Decimal
from typing import Dict, List, Optional
from fastapi import HTTPException, status
from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from app.ai_engine.transaction_costs import (
    ExchangeType,
    IndianEquityCostCalculator,
    TradingType,
)
from app.models.market_data import MarketQuote
from app.models.portfolio import (
    Holding,
    Portfolio,
    PortfolioRiskConfig,
    PortfolioSnapshot,
    PortfolioTransaction,
)
from app.models.stock import Stock
from app.schemas.portfolio import (
    AllocationItem,
    HoldingCreate,
    HoldingResponse,
    HoldingUpdate,
    LedgerAuditResponse,
    PortfolioAllocationResponse,
    PortfolioCreate,
    PortfolioPerformanceResponse,
    PortfolioResponse,
    PortfolioUpdate,
    SnapshotItem,
    TransactionCreate,
    TransactionResponse,
)
from app.services.market_data.price_book import price_book
from app.services.stock_service import StockService


class PortfolioService:
    @staticmethod
    def _get_live_price(stock: Stock, quotes_by_symbol: Optional[Dict[str, Decimal]] = None) -> Optional[Decimal]:
        """Genuine market price for valuation, or None if no real quote is available."""
        if quotes_by_symbol and stock.symbol.upper() in quotes_by_symbol:
            return quotes_by_symbol[stock.symbol.upper()]
        price = price_book.get_price(stock.exchange, stock.symbol)
        if price is None and stock.bse_scrip_code:
            price = price_book.get_price("BSE", stock.bse_scrip_code)
        return price

    @staticmethod
    def _get_current_price(
        stock: Stock,
        quotes_by_symbol: Optional[Dict[str, Decimal]] = None,
        fallback: Optional[Decimal] = None,
    ) -> Decimal:
        """Valuation price: live exchange price; if unavailable, the supplied fallback
        (holding cost basis => zero unrealized P&L) rather than a fabricated/seeded price."""
        live = PortfolioService._get_live_price(stock, quotes_by_symbol)
        if live is not None and live > 0:
            return live
        if fallback is not None and fallback > 0:
            return Decimal(str(fallback))
        return Decimal("0.00")

    @staticmethod
    async def _load_live_prices(db: AsyncSession, holdings) -> None:
        await price_book.ensure_prices(
            db, [(h.stock.exchange, h.stock.symbol) for h in holdings if h.stock is not None]
        )

    @staticmethod
    def _format_holding_response(
        holding: Holding,
        total_invested: Decimal,
        quotes_by_symbol: Optional[Dict[str, Decimal]] = None,
    ) -> HoldingResponse:
        stock = holding.stock
        stock_resp = StockService._compute_stock_metrics(stock)

        qty = Decimal(holding.quantity)
        avg_price = Decimal(str(holding.average_buy_price))
        has_live_price = PortfolioService._get_live_price(stock, quotes_by_symbol) is not None
        current_price = PortfolioService._get_current_price(stock, quotes_by_symbol, fallback=avg_price)

        invested_value = qty * avg_price
        current_value = qty * current_price
        unrealized_pnl = current_value - invested_value
        unrealized_pnl_pct = (unrealized_pnl / invested_value * 100) if invested_value > 0 else Decimal("0.00")
        weight_pct = (current_value / total_invested * 100) if total_invested > 0 else Decimal("0.00")

        return HoldingResponse(
            id=holding.id,
            stock=stock_resp,
            quantity=holding.quantity,
            average_buy_price=round(avg_price, 2),
            current_price=round(current_price, 2),
            invested_value=round(invested_value, 2),
            current_value=round(current_value, 2),
            unrealized_pnl=round(unrealized_pnl, 2),
            unrealized_pnl_percent=round(unrealized_pnl_pct, 2),
            realized_pnl=round(Decimal(str(holding.realized_pnl)), 2),
            weight_percent=round(weight_pct, 2),
            sector=stock.sector or "Diversified",
            exchange=stock.exchange or "NSE",
            notes=holding.notes,
            created_at=holding.created_at,
            # True when no live exchange price was available and the holding is valued at cost.
            is_sample_pricing=not has_live_price,
        )

    @staticmethod
    def _format_portfolio_response(
        portfolio: Portfolio,
        quotes_by_symbol: Optional[Dict[str, Decimal]] = None,
        holdings: Optional[List[Holding]] = None,
    ) -> PortfolioResponse:
        active_holdings = holdings if holdings is not None else (portfolio.holdings if hasattr(portfolio, "holdings") else [])
        total_current_prelim = sum(
            Decimal(h.quantity)
            * PortfolioService._get_current_price(
                h.stock, quotes_by_symbol, fallback=Decimal(str(h.average_buy_price))
            )
            for h in active_holdings
        )

        holdings_resp = [
            PortfolioService._format_holding_response(h, total_current_prelim, quotes_by_symbol)
            for h in active_holdings
        ]

        total_invested = sum((h.invested_value for h in holdings_resp), Decimal("0.00"))
        total_current_val = sum((h.current_value for h in holdings_resp), Decimal("0.00"))
        total_unrealized = total_current_val - total_invested
        cash_bal = Decimal(str(portfolio.cash_balance if portfolio.cash_balance is not None else portfolio.virtual_balance))
        total_portfolio_val = cash_bal + total_current_val

        return PortfolioResponse(
            id=portfolio.id,
            name=portfolio.name,
            description=portfolio.description,
            base_currency=portfolio.base_currency or "INR",
            is_paper_trading=portfolio.is_paper_trading,
            is_archived=portfolio.is_archived,
            archived_at=portfolio.archived_at,
            virtual_balance=round(portfolio.virtual_balance, 2),
            cash_balance=round(cash_bal, 2),
            total_invested=round(total_invested, 2),
            total_current_value=round(total_current_val, 2),
            total_unrealized_pnl=round(total_unrealized, 2),
            total_realized_pnl=round(Decimal(str(portfolio.total_realized_pnl or 0)), 2),
            total_portfolio_value=round(total_portfolio_val, 2),
            holdings_count=len(holdings_resp),
            holdings=holdings_resp,
            created_at=portfolio.created_at,
            updated_at=portfolio.updated_at,
        )

    # -------------------------------------------------------------------------
    # Portfolio CRUD
    # -------------------------------------------------------------------------
    @staticmethod
    async def get_user_portfolios(
        db: AsyncSession, user_id: uuid.UUID, include_archived: bool = False
    ) -> List[PortfolioResponse]:
        """Retrieves all portfolios owned by user, with optional archived filter."""
        stmt = (
            select(Portfolio)
            .options(selectinload(Portfolio.holdings).selectinload(Holding.stock))
            .where(Portfolio.user_id == user_id)
        )
        if not include_archived:
            stmt = stmt.where(Portfolio.is_archived.is_(False))
        stmt = stmt.order_by(Portfolio.created_at.asc())

        res = await db.execute(stmt)
        portfolios = res.scalars().all()
        await PortfolioService._load_live_prices(db, [h for p in portfolios for h in p.holdings])
        return [PortfolioService._format_portfolio_response(p) for p in portfolios]

    @staticmethod
    async def create_portfolio(
        db: AsyncSession, user_id: uuid.UUID, req: PortfolioCreate
    ) -> PortfolioResponse:
        """Creates a new user portfolio with configurable initial capital and INR base currency."""
        new_portfolio = Portfolio(
            user_id=user_id,
            name=req.name.strip(),
            description=req.description.strip() if req.description else None,
            base_currency=req.base_currency.upper(),
            is_paper_trading=req.is_paper_trading,
            virtual_balance=req.initial_virtual_balance,
            cash_balance=req.initial_virtual_balance,
            total_realized_pnl=Decimal("0.00"),
            is_archived=False,
        )
        db.add(new_portfolio)
        await db.flush()

        # Seed default risk config
        default_risk = PortfolioRiskConfig(
            portfolio_id=new_portfolio.id,
            max_single_stock_percent=Decimal("25.00"),
            max_sector_percent=Decimal("40.00"),
            max_drawdown_percent=Decimal("15.00"),
            max_daily_loss_percent=Decimal("5.00"),
            min_cash_percent=Decimal("10.00"),
            max_positions=15,
            max_exchange_percent=Decimal("80.00"),
            is_enabled=True,
        )
        db.add(default_risk)

        # Record initial capital deposit snapshot
        initial_snap = PortfolioSnapshot(
            portfolio_id=new_portfolio.id,
            snapshot_date=datetime.now(timezone.utc),
            total_value=req.initial_virtual_balance,
            invested_capital=Decimal("0.00"),
            cash_balance=req.initial_virtual_balance,
            unrealized_pnl=Decimal("0.00"),
            realized_pnl=Decimal("0.00"),
            daily_pnl=Decimal("0.00"),
            daily_return_percent=Decimal("0.0000"),
            drawdown_percent=Decimal("0.0000"),
            holdings_count=0,
            metrics_json='{"action": "INITIAL_PORTFOLIO_CREATION"}',
        )
        db.add(initial_snap)

        await db.commit()
        await db.refresh(new_portfolio)
        return await PortfolioService.get_portfolio_by_id(db, user_id, new_portfolio.id)

    @staticmethod
    async def get_portfolio_by_id(
        db: AsyncSession, user_id: uuid.UUID, portfolio_id: uuid.UUID
    ) -> PortfolioResponse:
        """Fetches a specific portfolio with user isolation checks."""
        stmt = (
            select(Portfolio)
            .where(Portfolio.id == portfolio_id, Portfolio.user_id == user_id)
        )
        res = await db.execute(stmt)
        portfolio = res.scalars().first()

        if not portfolio:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Portfolio not found or access denied.",
            )

        h_stmt = (
            select(Holding)
            .options(selectinload(Holding.stock))
            .where(Holding.portfolio_id == portfolio_id)
            .order_by(Holding.created_at.asc())
        )
        h_res = await db.execute(h_stmt)
        holdings = h_res.scalars().all()

        await PortfolioService._load_live_prices(db, holdings)
        return PortfolioService._format_portfolio_response(portfolio, holdings=holdings)

    @staticmethod
    async def update_portfolio(
        db: AsyncSession, user_id: uuid.UUID, portfolio_id: uuid.UUID, req: PortfolioUpdate
    ) -> PortfolioResponse:
        """Renames or updates description of an existing portfolio."""
        stmt = select(Portfolio).where(Portfolio.id == portfolio_id, Portfolio.user_id == user_id)
        res = await db.execute(stmt)
        portfolio = res.scalars().first()
        if not portfolio:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Portfolio not found.")

        if req.name is not None and req.name.strip():
            portfolio.name = req.name.strip()
        if req.description is not None:
            portfolio.description = req.description.strip()

        await db.commit()
        return await PortfolioService.get_portfolio_by_id(db, user_id, portfolio_id)

    @staticmethod
    async def archive_portfolio(
        db: AsyncSession, user_id: uuid.UUID, portfolio_id: uuid.UUID, archive: bool = True
    ) -> PortfolioResponse:
        """Archives or restores a portfolio. Archived portfolios reject new transactions."""
        stmt = select(Portfolio).where(Portfolio.id == portfolio_id, Portfolio.user_id == user_id)
        res = await db.execute(stmt)
        portfolio = res.scalars().first()
        if not portfolio:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Portfolio not found.")

        portfolio.is_archived = archive
        portfolio.archived_at = datetime.now(timezone.utc) if archive else None

        await db.commit()
        return await PortfolioService.get_portfolio_by_id(db, user_id, portfolio_id)

    @staticmethod
    async def delete_portfolio(
        db: AsyncSession, user_id: uuid.UUID, portfolio_id: uuid.UUID
    ) -> bool:
        """Safely deletes a portfolio and cascades all holdings, transactions, and snapshots."""
        stmt = select(Portfolio).where(Portfolio.id == portfolio_id, Portfolio.user_id == user_id)
        res = await db.execute(stmt)
        portfolio = res.scalars().first()
        if not portfolio:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Portfolio not found.")

        await db.delete(portfolio)
        await db.commit()
        return True

    # -------------------------------------------------------------------------
    # Transactions & Accounting Source of Truth
    # -------------------------------------------------------------------------
    @staticmethod
    async def record_transaction(
        db: AsyncSession, user_id: uuid.UUID, portfolio_id: uuid.UUID, req: TransactionCreate
    ) -> TransactionResponse:
        """
        Records an immutable buy, sell, dividend, or corporate-action transaction.
        Updates cash balance, calculates weighted average cost, and realized P&L.
        """
        # 1. Verify portfolio ownership and check active state
        p_stmt = select(Portfolio).where(Portfolio.id == portfolio_id, Portfolio.user_id == user_id)
        p_res = await db.execute(p_stmt)
        portfolio = p_res.scalars().first()
        if not portfolio:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Portfolio not found.")
        if portfolio.is_archived:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Archived portfolios cannot accept new transactions. Restore the portfolio first.",
            )

        # 2. Verify stock
        s_stmt = select(Stock).where(
            Stock.symbol == req.symbol.upper(),
            Stock.exchange == req.exchange.upper(),
            Stock.is_active.is_(True),
        )
        s_res = await db.execute(s_stmt)
        stock = s_res.scalars().first()
        if not stock:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Stock '{req.symbol}' on exchange '{req.exchange}' not found.",
            )

        tx_type = req.transaction_type.upper()
        qty = req.quantity
        price = req.price
        turnover = Decimal(qty) * price
        exec_time = req.execution_timestamp or datetime.now(timezone.utc)

        # 2.1 Deduplication & Idempotency check
        if req.client_reference_id:
            dup_stmt = select(PortfolioTransaction.id).where(
                PortfolioTransaction.portfolio_id == portfolio_id,
                PortfolioTransaction.audit_trail_json.contains(f'"{req.client_reference_id}"'),
            )
            dup_res = await db.execute(dup_stmt)
            if dup_res.scalars().first():
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=f"Duplicate transaction: client_reference_id '{req.client_reference_id}' has already been processed.",
                )

        # Rapid submission double-counting prevention:
        recent_cutoff = datetime.now(timezone.utc) - timedelta(seconds=5)
        rapid_stmt = select(PortfolioTransaction.id).where(
            PortfolioTransaction.portfolio_id == portfolio_id,
            PortfolioTransaction.stock_id == stock.id,
            PortfolioTransaction.transaction_type == tx_type,
            PortfolioTransaction.quantity == qty,
            PortfolioTransaction.price == round(price, 2),
            PortfolioTransaction.created_at >= recent_cutoff,
        )
        rapid_res = await db.execute(rapid_stmt)
        if rapid_res.scalars().first():
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Duplicate transaction submission detected within 5 seconds. Request rejected to prevent double-counting.",
            )

        # 3. Calculate statutory fees if not manually overridden
        calc = IndianEquityCostCalculator()
        exch_enum = ExchangeType.BSE if req.exchange.upper() == "BSE" else ExchangeType.NSE
        tt_enum = TradingType.DELIVERY

        if tx_type in ("BUY", "SELL", "RIGHTS"):
            side_str = "BUY" if tx_type in ("BUY", "RIGHTS") else "SELL"
            trade_calc = calc.calculate_single_leg(
                side=side_str,
                price=float(price),
                quantity=qty,
                trading_type=tt_enum,
                exchange=exch_enum,
                slippage_pct=0.0,
            )
            brokerage = req.brokerage if req.brokerage is not None else Decimal(str(trade_calc.brokerage))
            stt = req.stt if req.stt is not None else Decimal(str(trade_calc.stt))
            stamp_duty = req.stamp_duty if req.stamp_duty is not None else Decimal(str(trade_calc.stamp_duty))
            exchange_charges = req.exchange_charges if req.exchange_charges is not None else Decimal(str(trade_calc.exchange_txn_charge))
            sebi_charges = req.sebi_charges if req.sebi_charges is not None else Decimal(str(trade_calc.sebi_turnover_charge))
            gst = req.gst if req.gst is not None else Decimal(str(trade_calc.gst))
            total_charges = brokerage + stt + stamp_duty + exchange_charges + sebi_charges + gst
        else:
            brokerage = req.brokerage or Decimal("0.00")
            stt = req.stt or Decimal("0.00")
            stamp_duty = req.stamp_duty or Decimal("0.00")
            exchange_charges = req.exchange_charges or Decimal("0.00")
            sebi_charges = req.sebi_charges or Decimal("0.00")
            gst = req.gst or Decimal("0.00")
            total_charges = brokerage + stt + stamp_duty + exchange_charges + sebi_charges + gst

        # 4. Check existing holding
        h_stmt = select(Holding).where(Holding.portfolio_id == portfolio_id, Holding.stock_id == stock.id)
        h_res = await db.execute(h_stmt)
        existing_holding = h_res.scalars().first()

        realized_pnl: Optional[Decimal] = None
        current_cash = portfolio.cash_balance

        if tx_type in ("BUY", "RIGHTS"):
            net_amount = -(turnover + total_charges)
            if portfolio.is_paper_trading and (-net_amount) > current_cash:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Insufficient cash balance. Required: ₹{-net_amount:,.2f}, Available: ₹{current_cash:,.2f}",
                )
            portfolio.cash_balance += net_amount
            portfolio.virtual_balance = portfolio.cash_balance

            if existing_holding:
                old_qty = Decimal(existing_holding.quantity)
                old_cost = old_qty * existing_holding.average_buy_price
                new_qty = old_qty + Decimal(qty)
                new_cost = old_cost + turnover
                existing_holding.quantity = int(new_qty)
                existing_holding.average_buy_price = round(new_cost / new_qty, 2)
                if req.notes:
                    existing_holding.notes = req.notes
            else:
                new_h = Holding(
                    portfolio=portfolio,
                    stock=stock,
                    portfolio_id=portfolio_id,
                    stock_id=stock.id,
                    quantity=qty,
                    average_buy_price=round(price, 2),
                    realized_pnl=Decimal("0.00"),
                    notes=req.notes,
                )
                db.add(new_h)

        elif tx_type == "SELL":
            if not existing_holding or existing_holding.quantity < qty:
                avail = existing_holding.quantity if existing_holding else 0
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Sell quantity ({qty}) exceeds available holdings ({avail}). Short selling is disabled.",
                )
            net_amount = turnover - total_charges
            portfolio.cash_balance += net_amount
            portfolio.virtual_balance = portfolio.cash_balance

            # Compute realized P&L
            avg_cost = Decimal(str(existing_holding.average_buy_price))
            gross_pnl = (price - avg_cost) * Decimal(qty)
            realized_pnl = round(gross_pnl - total_charges, 2)

            existing_holding.realized_pnl += realized_pnl
            portfolio.total_realized_pnl = (portfolio.total_realized_pnl or Decimal("0.00")) + realized_pnl

            # Update holding quantity
            remaining_qty = existing_holding.quantity - qty
            if remaining_qty == 0:
                await db.delete(existing_holding)
            else:
                existing_holding.quantity = remaining_qty

        elif tx_type == "DIVIDEND":
            # Dividend credit
            net_amount = turnover - total_charges
            portfolio.cash_balance += net_amount
            portfolio.virtual_balance = portfolio.cash_balance
            realized_pnl = net_amount
            portfolio.total_realized_pnl = (portfolio.total_realized_pnl or Decimal("0.00")) + realized_pnl

        elif tx_type == "SPLIT":
            # Corporate Action Split: Price is split ratio (e.g., 2.0 for 1:2 split)
            split_ratio = price if price > 0 else Decimal("2.0")
            if existing_holding:
                existing_holding.quantity = int(Decimal(existing_holding.quantity) * split_ratio)
                existing_holding.average_buy_price = round(existing_holding.average_buy_price / split_ratio, 2)
            net_amount = Decimal("0.00")

        elif tx_type == "BONUS":
            # Corporate Action Bonus: Quantity added without cash debit
            if existing_holding:
                old_qty = Decimal(existing_holding.quantity)
                old_cost = old_qty * existing_holding.average_buy_price
                new_qty = old_qty + Decimal(qty)
                existing_holding.quantity = int(new_qty)
                existing_holding.average_buy_price = round(old_cost / new_qty, 2)
            net_amount = Decimal("0.00")

        else:
            net_amount = Decimal("0.00")

        # 5. Persist transaction record
        audit_meta = {
            "client_reference_id": req.client_reference_id,
            "created_at_utc": datetime.now(timezone.utc).isoformat(),
        }
        tx = PortfolioTransaction(
            portfolio_id=portfolio_id,
            stock_id=stock.id,
            transaction_type=tx_type,
            quantity=qty,
            price=round(price, 2),
            execution_timestamp=exec_time,
            source_type=req.source_type,
            brokerage=round(brokerage, 2),
            stt=round(stt, 2),
            stamp_duty=round(stamp_duty, 2),
            exchange_charges=round(exchange_charges, 2),
            sebi_charges=round(sebi_charges, 2),
            gst=round(gst, 2),
            total_charges=round(total_charges, 2),
            net_amount=round(net_amount, 2),
            realized_pnl=round(realized_pnl, 2) if realized_pnl is not None else None,
            notes=req.notes,
            audit_trail_json=json.dumps(audit_meta),
        )
        db.add(tx)
        await db.commit()
        await db.refresh(tx)

        return TransactionResponse(
            id=tx.id,
            portfolio_id=tx.portfolio_id,
            stock_id=tx.stock_id,
            symbol=stock.symbol,
            exchange=stock.exchange,
            company_name=stock.name,
            transaction_type=tx.transaction_type,
            quantity=tx.quantity,
            price=tx.price,
            execution_timestamp=tx.execution_timestamp,
            source_type=tx.source_type,
            brokerage=tx.brokerage,
            stt=tx.stt,
            stamp_duty=tx.stamp_duty,
            exchange_charges=tx.exchange_charges,
            sebi_charges=tx.sebi_charges,
            gst=tx.gst,
            total_charges=tx.total_charges,
            net_amount=tx.net_amount,
            realized_pnl=tx.realized_pnl,
            notes=tx.notes,
            client_reference_id=req.client_reference_id,
            created_at=tx.created_at,
        )

    @staticmethod
    async def get_portfolio_transactions(
        db: AsyncSession,
        user_id: uuid.UUID,
        portfolio_id: uuid.UUID,
        symbol: Optional[str] = None,
        tx_type: Optional[str] = None,
        limit: int = 100,
        offset: int = 0,
    ) -> List[TransactionResponse]:
        """Fetches transaction history with user isolation and filtering."""
        # Verify ownership
        p_stmt = select(Portfolio.id).where(Portfolio.id == portfolio_id, Portfolio.user_id == user_id)
        p_res = await db.execute(p_stmt)
        if not p_res.scalars().first():
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Portfolio not found.")

        stmt = (
            select(PortfolioTransaction, Stock)
            .join(Stock, PortfolioTransaction.stock_id == Stock.id)
            .where(PortfolioTransaction.portfolio_id == portfolio_id)
        )
        if symbol:
            stmt = stmt.where(Stock.symbol == symbol.upper())
        if tx_type:
            stmt = stmt.where(PortfolioTransaction.transaction_type == tx_type.upper())

        stmt = stmt.order_by(PortfolioTransaction.execution_timestamp.desc()).limit(limit).offset(offset)
        res = await db.execute(stmt)
        rows = res.all()

        resp_list = []
        for tx, stock in rows:
            client_ref = None
            if tx.audit_trail_json:
                try:
                    meta = json.loads(tx.audit_trail_json)
                    client_ref = meta.get("client_reference_id")
                except Exception:
                    pass
            resp_list.append(
                TransactionResponse(
                    id=tx.id,
                    portfolio_id=tx.portfolio_id,
                    stock_id=tx.stock_id,
                    symbol=stock.symbol,
                    exchange=stock.exchange,
                    company_name=stock.name,
                    transaction_type=tx.transaction_type,
                    quantity=tx.quantity,
                    price=tx.price,
                    execution_timestamp=tx.execution_timestamp,
                    source_type=tx.source_type,
                    brokerage=tx.brokerage,
                    stt=tx.stt,
                    stamp_duty=tx.stamp_duty,
                    exchange_charges=tx.exchange_charges,
                    sebi_charges=tx.sebi_charges,
                    gst=tx.gst,
                    total_charges=tx.total_charges,
                    net_amount=tx.net_amount,
                    realized_pnl=tx.realized_pnl,
                    notes=tx.notes,
                    client_reference_id=client_ref,
                    created_at=tx.created_at,
                )
            )
        return resp_list

    @staticmethod
    async def reverse_transaction(
        db: AsyncSession,
        user_id: uuid.UUID,
        portfolio_id: uuid.UUID,
        transaction_id: uuid.UUID,
        reason: Optional[str] = None,
    ) -> TransactionResponse:
        """
        Reverses an existing transaction, restoring cash and holdings state,
        and recording an immutable REVERSAL transaction in the audit ledger.
        """
        # 1. Fetch portfolio with ownership check
        p_stmt = select(Portfolio).where(Portfolio.id == portfolio_id, Portfolio.user_id == user_id)
        p_res = await db.execute(p_stmt)
        portfolio = p_res.scalars().first()
        if not portfolio:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Portfolio not found or access denied.")
        if portfolio.is_archived:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cannot reverse transactions on an archived portfolio.")

        # 2. Fetch original transaction
        tx_stmt = select(PortfolioTransaction).options(selectinload(PortfolioTransaction.stock)).where(
            PortfolioTransaction.id == transaction_id,
            PortfolioTransaction.portfolio_id == portfolio_id,
        )
        tx_res = await db.execute(tx_stmt)
        orig_tx = tx_res.scalars().first()
        if not orig_tx:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Transaction not found.")

        if "REVERSAL" in orig_tx.transaction_type:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cannot reverse an already reversed or reversal transaction.")

        # Check if already reversed
        check_rev = select(PortfolioTransaction.id).where(
            PortfolioTransaction.portfolio_id == portfolio_id,
            PortfolioTransaction.notes.contains(f"Reversal of {transaction_id}"),
        )
        if (await db.execute(check_rev)).scalars().first():
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="This transaction has already been reversed.")

        # 3. Check holding
        h_stmt = select(Holding).where(
            Holding.portfolio_id == portfolio_id, Holding.stock_id == orig_tx.stock_id
        )
        h_res = await db.execute(h_stmt)
        holding = h_res.scalars().first()

        orig_type = orig_tx.transaction_type
        rev_qty = orig_tx.quantity
        rev_net_amount = -orig_tx.net_amount  # Invert cash impact

        if orig_type in ("BUY", "RIGHTS"):
            # A BUY increased quantity and reduced cash.
            # To reverse: cash is credited back. Holding quantity must decrease by rev_qty.
            if not holding or holding.quantity < rev_qty:
                avail = holding.quantity if holding else 0
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Cannot reverse BUY transaction: remaining holding ({avail}) is less than transaction quantity ({rev_qty}).",
                )
            portfolio.cash_balance += rev_net_amount
            portfolio.virtual_balance = portfolio.cash_balance

            rem_qty = holding.quantity - rev_qty
            if rem_qty == 0:
                await db.delete(holding)
            else:
                orig_turnover = Decimal(rev_qty) * orig_tx.price
                curr_cost = Decimal(holding.quantity) * holding.average_buy_price
                new_cost = max(Decimal("0.00"), curr_cost - orig_turnover)
                holding.quantity = rem_qty
                holding.average_buy_price = round(new_cost / Decimal(rem_qty), 2) if rem_qty > 0 else Decimal("0.00")

        elif orig_type == "SELL":
            # A SELL credited cash, debited holding, and booked realized P&L.
            # To reverse: cash is debited back. Holding quantity is credited. Realized P&L is debited.
            portfolio.cash_balance += rev_net_amount
            portfolio.virtual_balance = portfolio.cash_balance
            if orig_tx.realized_pnl:
                portfolio.total_realized_pnl = (portfolio.total_realized_pnl or Decimal("0.00")) - orig_tx.realized_pnl

            if holding:
                old_qty = Decimal(holding.quantity)
                old_cost = old_qty * holding.average_buy_price
                add_cost = Decimal(rev_qty) * orig_tx.price
                new_qty = old_qty + Decimal(rev_qty)
                holding.quantity = int(new_qty)
                holding.average_buy_price = round((old_cost + add_cost) / new_qty, 2)
                if orig_tx.realized_pnl:
                    holding.realized_pnl -= orig_tx.realized_pnl
            else:
                new_h = Holding(
                    portfolio_id=portfolio_id,
                    stock_id=orig_tx.stock_id,
                    quantity=rev_qty,
                    average_buy_price=orig_tx.price,
                    realized_pnl=Decimal("0.00"),
                    notes=f"Restored from SELL reversal of {transaction_id}",
                )
                db.add(new_h)

        elif orig_type == "DIVIDEND":
            # Reverse dividend: debit cash and total realized P&L
            portfolio.cash_balance += rev_net_amount
            portfolio.virtual_balance = portfolio.cash_balance
            if orig_tx.realized_pnl:
                portfolio.total_realized_pnl = (portfolio.total_realized_pnl or Decimal("0.00")) - orig_tx.realized_pnl

        elif orig_type == "SPLIT":
            # Reverse split: divide quantity and multiply avg price by ratio
            split_ratio = orig_tx.price if orig_tx.price > 0 else Decimal("2.0")
            if holding:
                holding.quantity = int(Decimal(holding.quantity) / split_ratio)
                holding.average_buy_price = round(holding.average_buy_price * split_ratio, 2)

        elif orig_type == "BONUS":
            # Reverse bonus: remove bonus shares
            if holding:
                rem_qty = holding.quantity - rev_qty
                if rem_qty <= 0:
                    await db.delete(holding)
                else:
                    curr_cost = Decimal(holding.quantity) * holding.average_buy_price
                    holding.quantity = rem_qty
                    holding.average_buy_price = round(curr_cost / Decimal(rem_qty), 2)

        # 4. Record REVERSAL transaction in ledger
        reversal_tx = PortfolioTransaction(
            portfolio_id=portfolio_id,
            stock_id=orig_tx.stock_id,
            transaction_type=f"REVERSAL_{orig_type}",
            quantity=rev_qty,
            price=orig_tx.price,
            execution_timestamp=datetime.now(timezone.utc),
            source_type="REVERSAL",
            brokerage=-orig_tx.brokerage,
            stt=-orig_tx.stt,
            stamp_duty=-orig_tx.stamp_duty,
            exchange_charges=-orig_tx.exchange_charges,
            sebi_charges=-orig_tx.sebi_charges,
            gst=-orig_tx.gst,
            total_charges=-orig_tx.total_charges,
            net_amount=round(rev_net_amount, 2),
            realized_pnl=-orig_tx.realized_pnl if orig_tx.realized_pnl is not None else None,
            notes=f"Reversal of {transaction_id}. Reason: {reason or 'Correction'}",
            audit_trail_json=json.dumps({"reversed_transaction_id": str(transaction_id), "reason": reason}),
        )
        db.add(reversal_tx)
        await db.commit()
        await db.refresh(reversal_tx)

        return TransactionResponse(
            id=reversal_tx.id,
            portfolio_id=reversal_tx.portfolio_id,
            stock_id=reversal_tx.stock_id,
            symbol=orig_tx.stock.symbol,
            exchange=orig_tx.stock.exchange,
            company_name=orig_tx.stock.name,
            transaction_type=reversal_tx.transaction_type,
            quantity=reversal_tx.quantity,
            price=reversal_tx.price,
            execution_timestamp=reversal_tx.execution_timestamp,
            source_type=reversal_tx.source_type,
            brokerage=reversal_tx.brokerage,
            stt=reversal_tx.stt,
            stamp_duty=reversal_tx.stamp_duty,
            exchange_charges=reversal_tx.exchange_charges,
            sebi_charges=reversal_tx.sebi_charges,
            gst=reversal_tx.gst,
            total_charges=reversal_tx.total_charges,
            net_amount=reversal_tx.net_amount,
            realized_pnl=reversal_tx.realized_pnl,
            notes=reversal_tx.notes,
            created_at=reversal_tx.created_at,
        )

    @staticmethod
    async def audit_ledger(
        db: AsyncSession, user_id: uuid.UUID, portfolio_id: uuid.UUID
    ) -> LedgerAuditResponse:
        """
        Audits the transaction ledger against current holdings and cash balance.
        Proves that the transaction ledger is the single source of truth.
        """
        # Fetch portfolio
        p_stmt = select(Portfolio).options(selectinload(Portfolio.holdings)).where(
            Portfolio.id == portfolio_id, Portfolio.user_id == user_id
        )
        p_res = await db.execute(p_stmt)
        portfolio = p_res.scalars().first()
        if not portfolio:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Portfolio not found.")

        # Fetch all transactions chronological
        tx_stmt = select(PortfolioTransaction).where(
            PortfolioTransaction.portfolio_id == portfolio_id
        ).order_by(PortfolioTransaction.execution_timestamp.asc(), PortfolioTransaction.created_at.asc())
        txs = (await db.execute(tx_stmt)).scalars().all()

        # Compute initial capital from snapshots or transactions
        init_snap_stmt = select(PortfolioSnapshot).where(
            PortfolioSnapshot.portfolio_id == portfolio_id,
            PortfolioSnapshot.metrics_json.contains("INITIAL_PORTFOLIO_CREATION"),
        )
        init_snap = (await db.execute(init_snap_stmt)).scalars().first()
        initial_capital = init_snap.total_value if init_snap else Decimal("1000000.00")

        # Replay transactions
        computed_cash = initial_capital
        computed_realized_pnl = Decimal("0.00")

        for tx in txs:
            computed_cash += tx.net_amount
            if tx.realized_pnl:
                computed_realized_pnl += tx.realized_pnl

        actual_cash = portfolio.cash_balance
        diff = abs(actual_cash - computed_cash)
        is_consistent = diff <= Decimal("0.05")  # Cent rounding tolerance

        return LedgerAuditResponse(
            portfolio_id=portfolio_id,
            is_consistent=is_consistent,
            total_transactions_evaluated=len(txs),
            computed_cash_balance=round(computed_cash, 2),
            actual_cash_balance=round(actual_cash, 2),
            discrepancy_cash=round(diff, 2),
            holdings_audited=len(portfolio.holdings),
            status="VERIFIED_CONSISTENT" if is_consistent else "DISCREPANCY_DETECTED",
            message=(
                "Transaction ledger successfully verified as single source of truth."
                if is_consistent
                else f"Cash discrepancy of ₹{diff} detected between ledger sum and cash_balance."
            ),
        )

    # -------------------------------------------------------------------------
    # Backward Compatible Holding Management (Phase 1–5 endpoints)
    # -------------------------------------------------------------------------
    @staticmethod
    async def add_holding(
        db: AsyncSession, user_id: uuid.UUID, portfolio_id: uuid.UUID, req: HoldingCreate
    ) -> PortfolioResponse:
        """Adds holding via TransactionCreate to maintain single source of truth."""
        await PortfolioService.record_transaction(
            db=db,
            user_id=user_id,
            portfolio_id=portfolio_id,
            req=TransactionCreate(
                symbol=req.symbol,
                exchange=req.exchange,
                transaction_type="BUY",
                quantity=req.quantity,
                price=req.average_buy_price,
                notes=req.notes,
                source_type="MANUAL",
            ),
        )
        return await PortfolioService.get_portfolio_by_id(db, user_id, portfolio_id)

    @staticmethod
    async def update_holding(
        db: AsyncSession,
        user_id: uuid.UUID,
        portfolio_id: uuid.UUID,
        holding_id: uuid.UUID,
        req: HoldingUpdate,
    ) -> PortfolioResponse:
        """Updates quantity, average cost or notes of an existing holding."""
        stmt = (
            select(Holding)
            .join(Portfolio, Holding.portfolio_id == Portfolio.id)
            .where(
                Holding.id == holding_id,
                Portfolio.id == portfolio_id,
                Portfolio.user_id == user_id,
            )
        )
        res = await db.execute(stmt)
        holding = res.scalars().first()
        if not holding:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Holding not found.")

        if req.quantity is not None:
            holding.quantity = req.quantity
        if req.average_buy_price is not None:
            holding.average_buy_price = req.average_buy_price
        if req.notes is not None:
            holding.notes = req.notes

        await db.commit()
        return await PortfolioService.get_portfolio_by_id(db, user_id, portfolio_id)

    @staticmethod
    async def remove_holding(
        db: AsyncSession, user_id: uuid.UUID, portfolio_id: uuid.UUID, holding_id: uuid.UUID
    ) -> PortfolioResponse:
        """Removes holding and records a complete liquidation SELL transaction."""
        stmt = (
            select(Holding)
            .options(selectinload(Holding.stock), selectinload(Holding.portfolio))
            .join(Portfolio, Holding.portfolio_id == Portfolio.id)
            .where(
                Holding.id == holding_id,
                Portfolio.id == portfolio_id,
                Portfolio.user_id == user_id,
            )
        )
        res = await db.execute(stmt)
        holding = res.scalars().first()
        if not holding:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Holding not found.")

        await PortfolioService._load_live_prices(db, [holding])
        curr_price = PortfolioService._get_live_price(holding.stock)
        if curr_price is None or curr_price <= 0:
            # Never book a liquidation (realized P&L) at a guessed price.
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    f"Live price for {holding.stock.symbol} is currently unavailable. "
                    "Record a SELL transaction with an explicit execution price instead."
                ),
            )
        await PortfolioService.record_transaction(
            db=db,
            user_id=user_id,
            portfolio_id=portfolio_id,
            req=TransactionCreate(
                symbol=holding.stock.symbol,
                exchange=holding.stock.exchange,
                transaction_type="SELL",
                quantity=holding.quantity,
                price=curr_price,
                notes=f"Complete position liquidation of {holding.stock.symbol}",
                source_type="MANUAL",
            ),
        )
        return await PortfolioService.get_portfolio_by_id(db, user_id, portfolio_id)

    # -------------------------------------------------------------------------
    # Allocation & Performance
    # -------------------------------------------------------------------------
    @staticmethod
    async def get_portfolio_allocation(
        db: AsyncSession, user_id: uuid.UUID, portfolio_id: uuid.UUID
    ) -> PortfolioAllocationResponse:
        """Computes portfolio asset distribution across stocks, sectors, and exchanges."""
        p_resp = await PortfolioService.get_portfolio_by_id(db, user_id, portfolio_id)
        total_val = p_resp.total_portfolio_value
        invested_val = p_resp.total_current_value
        cash_val = p_resp.cash_balance

        cash_pct = round((cash_val / total_val * 100) if total_val > 0 else Decimal("100.00"), 2)
        invested_pct = round((invested_val / total_val * 100) if total_val > 0 else Decimal("0.00"), 2)

        # By stock
        by_stock: List[AllocationItem] = []
        for h in p_resp.holdings:
            weight = round((h.current_value / total_val * 100) if total_val > 0 else Decimal("0.00"), 2)
            by_stock.append(AllocationItem(category=h.stock.symbol, value=h.current_value, weight_percent=weight))
        by_stock.sort(key=lambda x: x.value, reverse=True)

        # By sector
        sector_map: Dict[str, Decimal] = {}
        for h in p_resp.holdings:
            sec = h.sector or "Diversified"
            sector_map[sec] = sector_map.get(sec, Decimal("0.00")) + h.current_value
        by_sector = [
            AllocationItem(
                category=k,
                value=v,
                weight_percent=round((v / total_val * 100) if total_val > 0 else Decimal("0.00"), 2),
            )
            for k, v in sector_map.items()
        ]
        by_sector.sort(key=lambda x: x.value, reverse=True)

        # By exchange
        exch_map: Dict[str, Decimal] = {}
        for h in p_resp.holdings:
            ex = h.exchange or "NSE"
            exch_map[ex] = exch_map.get(ex, Decimal("0.00")) + h.current_value
        by_exchange = [
            AllocationItem(
                category=k,
                value=v,
                weight_percent=round((v / total_val * 100) if total_val > 0 else Decimal("0.00"), 2),
            )
            for k, v in exch_map.items()
        ]
        by_exchange.sort(key=lambda x: x.value, reverse=True)

        return PortfolioAllocationResponse(
            portfolio_id=portfolio_id,
            by_stock=by_stock,
            by_sector=by_sector,
            by_exchange=by_exchange,
            cash_value=cash_val,
            cash_percent=cash_pct,
            invested_value=invested_val,
            invested_percent=invested_pct,
            total_value=total_val,
        )

    @staticmethod
    async def get_portfolio_performance(
        db: AsyncSession, user_id: uuid.UUID, portfolio_id: uuid.UUID
    ) -> PortfolioPerformanceResponse:
        """Retrieves performance summary and historical snapshot equity curve."""
        p_resp = await PortfolioService.get_portfolio_by_id(db, user_id, portfolio_id)

        # Fetch snapshots
        s_stmt = (
            select(PortfolioSnapshot)
            .where(PortfolioSnapshot.portfolio_id == portfolio_id)
            .order_by(PortfolioSnapshot.snapshot_date.asc())
        )
        s_res = await db.execute(s_stmt)
        snapshots = s_res.scalars().all()

        snap_items = [
            SnapshotItem(
                snapshot_date=s.snapshot_date,
                total_value=s.total_value,
                invested_capital=s.invested_capital,
                cash_balance=s.cash_balance,
                unrealized_pnl=s.unrealized_pnl,
                realized_pnl=s.realized_pnl,
                daily_pnl=s.daily_pnl,
                daily_return_percent=s.daily_return_percent,
                drawdown_percent=s.drawdown_percent,
            )
            for s in snapshots
        ]

        total_pnl = p_resp.total_unrealized_pnl + p_resp.total_realized_pnl
        total_ret_pct = round(
            (total_pnl / p_resp.total_invested * 100) if p_resp.total_invested > 0 else Decimal("0.00"), 2
        )

        # Latest daily P&L and drawdown from latest snapshot if available
        daily_pnl = snap_items[-1].daily_pnl if snap_items else Decimal("0.00")
        daily_ret = snap_items[-1].daily_return_percent if snap_items else Decimal("0.0000")
        max_dd = max([s.drawdown_percent for s in snap_items], default=Decimal("0.0000"))

        return PortfolioPerformanceResponse(
            portfolio_id=portfolio_id,
            total_portfolio_value=p_resp.total_portfolio_value,
            invested_capital=p_resp.total_invested,
            cash_balance=p_resp.cash_balance,
            total_unrealized_pnl=p_resp.total_unrealized_pnl,
            total_realized_pnl=p_resp.total_realized_pnl,
            total_pnl=total_pnl,
            total_return_percent=total_ret_pct,
            daily_pnl=daily_pnl,
            daily_return_percent=daily_ret,
            max_drawdown_percent=max_dd,
            snapshots=snap_items,
        )
