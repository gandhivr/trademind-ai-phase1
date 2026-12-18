from decimal import Decimal
import logging
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.config import settings
from app.core.security import get_password_hash
from app.models.base import Base
from app.models.user import User, UserProfile
from app.models.stock import Stock
from app.models.watchlist import Watchlist, WatchlistItem
from app.models.portfolio import Portfolio, Holding

logger = logging.getLogger(__name__)

# Development/test-only credentials. These are public (they are in the source code), so they
# are NEVER used when ENVIRONMENT is anything other than development/test.
_DEV_DEMO_PASSWORD = "TradeMind2026!"
_DEV_ADMIN_PASSWORD = "TradeMindAdmin2026!"

# Indian Blue-chip & High-volume demo equities for Phase 2
INITIAL_INDIAN_STOCKS = [
    {
        "symbol": "COCHINSHIP",
        "name": "Cochin Shipyard Limited",
        "exchange": "NSE",
        "sector": "Defense & Shipbuilding",
        "industry": "Shipbuilding & Ship Repair",
        "isin": "INE704P01025",
        "demo_ltp": Decimal("1147.00"),
        "prev_close": Decimal("1158.00"),
        "fifty_two_week_high": Decimal("1450.00"),
        "fifty_two_week_low": Decimal("780.00"),
        "market_cap": "₹30,180 Cr",
        "pe_ratio": Decimal("38.40"),
        "pb_ratio": Decimal("5.85"),
    },
    {
        "symbol": "RELIANCE",
        "name": "Reliance Industries Ltd",
        "exchange": "NSE",
        "sector": "Energy & Conglomerate",
        "industry": "Oil & Gas Refining",
        "isin": "INE002A01018",
        "demo_ltp": Decimal("1367.00"),
        "prev_close": Decimal("1344.80"),
        "fifty_two_week_high": Decimal("1608.95"),
        "fifty_two_week_low": Decimal("1110.15"),
        "market_cap": "₹18.50 L Cr",
        "pe_ratio": Decimal("24.40"),
        "pb_ratio": Decimal("2.15"),
    },
    {
        "symbol": "TCS",
        "name": "Tata Consultancy Services Ltd",
        "exchange": "NSE",
        "sector": "Information Technology",
        "industry": "IT Services & Consulting",
        "isin": "INE467B01029",
        "demo_ltp": Decimal("2406.60"),
        "prev_close": Decimal("2405.00"),
        "fifty_two_week_high": Decimal("2850.00"),
        "fifty_two_week_low": Decimal("2100.00"),
        "market_cap": "₹14.20 L Cr",
        "pe_ratio": Decimal("28.20"),
        "pb_ratio": Decimal("12.20"),
    },
    {
        "symbol": "HDFCBANK",
        "name": "HDFC Bank Ltd",
        "exchange": "NSE",
        "sector": "Banking & Financial Services",
        "industry": "Private Sector Bank",
        "isin": "INE040A01034",
        "demo_ltp": Decimal("816.50"),
        "prev_close": Decimal("815.00"),
        "fifty_two_week_high": Decimal("920.00"),
        "fifty_two_week_low": Decimal("720.00"),
        "market_cap": "₹12.40 L Cr",
        "pe_ratio": Decimal("18.50"),
        "pb_ratio": Decimal("2.65"),
    },
    {
        "symbol": "INFY",
        "name": "Infosys Ltd",
        "exchange": "NSE",
        "sector": "Information Technology",
        "industry": "IT Consulting & Software",
        "isin": "INE009A01021",
        "demo_ltp": Decimal("1130.00"),
        "prev_close": Decimal("1145.10"),
        "fifty_two_week_high": Decimal("1350.00"),
        "fifty_two_week_low": Decimal("950.00"),
        "market_cap": "₹7.10 L Cr",
        "pe_ratio": Decimal("25.10"),
        "pb_ratio": Decimal("8.90"),
    },
    {
        "symbol": "ICICIBANK",
        "name": "ICICI Bank Ltd",
        "exchange": "NSE",
        "sector": "Banking & Financial Services",
        "industry": "Private Sector Bank",
        "isin": "INE090A01021",
        "demo_ltp": Decimal("1264.80"),
        "prev_close": Decimal("1248.50"),
        "fifty_two_week_high": Decimal("1332.00"),
        "fifty_two_week_low": Decimal("914.00"),
        "market_cap": "₹8.91 L Cr",
        "pe_ratio": Decimal("18.20"),
        "pb_ratio": Decimal("3.10"),
    },
    {
        "symbol": "TATAMOTORS",
        "name": "Tata Motors Ltd",
        "exchange": "NSE",
        "sector": "Automobile & EV",
        "industry": "Commercial & Passenger Vehicles",
        "isin": "INE155A01022",
        "demo_ltp": Decimal("984.60"),
        "prev_close": Decimal("968.00"),
        "fifty_two_week_high": Decimal("1179.00"),
        "fifty_two_week_low": Decimal("644.00"),
        "market_cap": "₹3.62 L Cr",
        "pe_ratio": Decimal("10.80"),
        "pb_ratio": Decimal("3.80"),
    },
    {
        "symbol": "BHARTIARTL",
        "name": "Bharti Airtel Ltd",
        "exchange": "NSE",
        "sector": "Telecommunications",
        "industry": "Telecom Services",
        "isin": "INE397D01024",
        "demo_ltp": Decimal("1632.50"),
        "prev_close": Decimal("1645.00"),
        "fifty_two_week_high": Decimal("1779.00"),
        "fifty_two_week_low": Decimal("900.00"),
        "market_cap": "₹9.82 L Cr",
        "pe_ratio": Decimal("65.40"),
        "pb_ratio": Decimal("8.90"),
    },
    {
        "symbol": "SBIN",
        "name": "State Bank of India",
        "exchange": "NSE",
        "sector": "Banking - PSU",
        "industry": "Public Sector Bank",
        "isin": "INE062A01020",
        "demo_ltp": Decimal("842.10"),
        "prev_close": Decimal("831.50"),
        "fifty_two_week_high": Decimal("912.00"),
        "fifty_two_week_low": Decimal("555.00"),
        "market_cap": "₹7.51 L Cr",
        "pe_ratio": Decimal("11.20"),
        "pb_ratio": Decimal("1.80"),
    },
    {
        "symbol": "ITC",
        "name": "ITC Ltd",
        "exchange": "NSE",
        "sector": "FMCG & Diversified",
        "industry": "Tobacco & Cigarettes",
        "isin": "INE154A01025",
        "demo_ltp": Decimal("486.30"),
        "prev_close": Decimal("489.20"),
        "fifty_two_week_high": Decimal("528.50"),
        "fifty_two_week_low": Decimal("399.30"),
        "market_cap": "₹6.08 L Cr",
        "pe_ratio": Decimal("29.50"),
        "pb_ratio": Decimal("8.10"),
    },
    {
        "symbol": "LT",
        "name": "Larsen & Toubro Ltd",
        "exchange": "NSE",
        "sector": "Infrastructure & Engineering",
        "industry": "Civil Engineering & EPC",
        "isin": "INE018A01030",
        "demo_ltp": Decimal("3678.00"),
        "prev_close": Decimal("3620.00"),
        "fifty_two_week_high": Decimal("3919.00"),
        "fifty_two_week_low": Decimal("2850.00"),
        "market_cap": "₹5.05 L Cr",
        "pe_ratio": Decimal("34.10"),
        "pb_ratio": Decimal("5.60"),
    },
    {
        "symbol": "BAJFINANCE",
        "name": "Bajaj Finance Ltd",
        "exchange": "NSE",
        "sector": "Non-Banking Financial",
        "industry": "Consumer Finance NBFC",
        "isin": "INE296A01024",
        "demo_ltp": Decimal("6890.00"),
        "prev_close": Decimal("6780.00"),
        "fifty_two_week_high": Decimal("7850.00"),
        "fifty_two_week_low": Decimal("6365.00"),
        "market_cap": "₹4.26 L Cr",
        "pe_ratio": Decimal("28.90"),
        "pb_ratio": Decimal("5.40"),
    },
    {
        "symbol": "ZOMATO",
        "name": "Eternal Ltd (Zomato)",
        "exchange": "NSE",
        "sector": "Consumer Tech & Quick Commerce",
        "industry": "Online Food & Quick Commerce",
        "isin": "INE758T01015",
        "demo_ltp": Decimal("268.40"),
        "prev_close": Decimal("257.20"),
        "fifty_two_week_high": Decimal("298.20"),
        "fifty_two_week_low": Decimal("112.50"),
        "market_cap": "₹2.37 L Cr",
        "pe_ratio": Decimal("88.50"),
        "pb_ratio": Decimal("9.80"),
    },
    # BSE Listings
    {
        "symbol": "500325",
        "name": "Reliance Industries Ltd",
        "exchange": "BSE",
        "sector": "Energy & Conglomerate",
        "industry": "Oil & Gas Refining",
        "isin": "INE002A01018",
        "demo_ltp": Decimal("2947.80"),
        "prev_close": Decimal("2907.90"),
        "fifty_two_week_high": Decimal("3217.00"),
        "fifty_two_week_low": Decimal("2220.00"),
        "market_cap": "₹19.94 L Cr",
        "pe_ratio": Decimal("28.40"),
        "pb_ratio": Decimal("2.35"),
    },
    {
        "symbol": "532540",
        "name": "Tata Consultancy Services Ltd",
        "exchange": "BSE",
        "sector": "Information Technology",
        "industry": "IT Services & Consulting",
        "isin": "INE467B01029",
        "demo_ltp": Decimal("4184.20"),
        "prev_close": Decimal("4141.90"),
        "fifty_two_week_high": Decimal("4584.00"),
        "fifty_two_week_low": Decimal("3312.50"),
        "market_cap": "₹15.14 L Cr",
        "pe_ratio": Decimal("31.20"),
        "pb_ratio": Decimal("14.20"),
    },
]


async def init_db(db: AsyncSession) -> None:
    """Seeds default demo stocks and demo user accounts on initial startup."""
    # 1. Seed Stocks
    for stock_data in INITIAL_INDIAN_STOCKS:
        stmt = select(Stock).where(
            Stock.symbol == stock_data["symbol"],
            Stock.exchange == stock_data["exchange"],
        )
        result = await db.execute(stmt)
        existing_stock = result.scalars().first()

        if not existing_stock:
            data = dict(stock_data)
            if "company_name" not in data:
                data["company_name"] = data["name"]
            data["listing_status"] = "ACTIVE"
            data["security_type"] = "EQUITY"
            data["is_sme"] = False
            data["is_sample_data"] = True
            data["source_name"] = "DEMO_SEED"
            stock = Stock(**data)
            db.add(stock)

    # 2. Seed Demo User Account (development/test ONLY - never in production)
    demo_email = "demo@trademind.ai"
    demo_user = None
    if settings.is_dev_or_test:
        user_stmt = select(User).where(User.email == demo_email)
        user_res = await db.execute(user_stmt)
        demo_user = user_res.scalars().first()

    if settings.is_dev_or_test and not demo_user:
        demo_user = User(
            email=demo_email,
            hashed_password=get_password_hash(settings.DEMO_USER_PASSWORD or _DEV_DEMO_PASSWORD),
            full_name="Institutional Demo Trader",
            role="PRO",
            is_active=True,
            is_verified=True,
            workspace_type="PERSONAL",
        )
        db.add(demo_user)
        await db.flush()

        profile = UserProfile(
            user_id=demo_user.id,
            risk_tolerance="MODERATE",
            default_exchange="NSE",
            bio="Lead Quant Trader testing TradeMind AI Phase 2",
        )
        db.add(profile)

        # Default Watchlist
        watchlist = Watchlist(
            user_id=demo_user.id,
            name="Primary Watchlist",
            description="Core NIFTY large caps",
            is_default=True,
        )
        db.add(watchlist)

        # Default Virtual Portfolio
        portfolio = Portfolio(
            user_id=demo_user.id,
            name="Main Paper Portfolio",
            is_paper_trading=True,
            virtual_balance=Decimal("1000000.00"),
        )
        db.add(portfolio)

    # 3. Seed Admin User Account
    # - development/test: well-known dev password (or ADMIN_INITIAL_PASSWORD if set)
    # - any other environment: ONLY if ADMIN_INITIAL_PASSWORD is explicitly provided
    admin_email = settings.ADMIN_INITIAL_EMAIL.lower()
    admin_password = settings.ADMIN_INITIAL_PASSWORD or (_DEV_ADMIN_PASSWORD if settings.is_dev_or_test else None)
    admin_user = None
    if admin_password:
        admin_stmt = select(User).where(User.email == admin_email)
        admin_res = await db.execute(admin_stmt)
        admin_user = admin_res.scalars().first()
    elif not settings.is_dev_or_test:
        logger.warning("No ADMIN_INITIAL_PASSWORD set - skipping admin bootstrap in %s.", settings.ENVIRONMENT)

    if admin_password and not admin_user:
        admin_user = User(
            email=admin_email,
            hashed_password=get_password_hash(admin_password),
            full_name="Lead Data Architect",
            role="ADMIN",
            is_active=True,
            is_verified=True,
            workspace_type="ADMIN_WORKSPACE",
        )
        db.add(admin_user)
        await db.flush()

        admin_profile = UserProfile(
            user_id=admin_user.id,
            risk_tolerance="AGGRESSIVE",
            default_exchange="NSE",
            bio="TradeMind Platform Administrator",
        )
        db.add(admin_profile)

    await db.commit()


async def _standalone_init():
    from app.db.session import async_engine, AsyncSessionLocal
    print("Creating tables if not exists...")
    async with async_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    print("Seeding Indian stocks and demo user...")
    async with AsyncSessionLocal() as session:
        await init_db(session)
    print("Database initialized and seeded successfully!")
    await async_engine.dispose()


if __name__ == "__main__":
    import asyncio
    asyncio.run(_standalone_init())

