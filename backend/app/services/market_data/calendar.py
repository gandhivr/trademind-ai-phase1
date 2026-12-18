"""Indian Stock Market Calendar and Timezone Engine (Asia/Kolkata).

Accurately models NSE & BSE trading sessions, pre-open, regular trading,
post-closing, weekends, official exchange holidays, and special sessions (Muhurat trading).
"""
from datetime import date, datetime, time, timedelta, timezone
from enum import Enum
from typing import Dict, Optional, Tuple

# Indian Standard Time (IST) is UTC+05:30 year-round with no DST
IST = timezone(timedelta(hours=5, minutes=30), name="Asia/Kolkata")


class MarketSession(str, Enum):
    PRE_OPEN = "PRE_OPEN"
    OPEN = "OPEN"
    POST_CLOSE = "POST_CLOSE"
    CLOSED = "CLOSED"
    WEEKEND = "WEEKEND"
    HOLIDAY = "HOLIDAY"
    MUHURAT = "MUHURAT"


# Standard NSE/BSE Trading Timings in IST
PRE_OPEN_START = time(9, 0, 0)
PRE_OPEN_END = time(9, 15, 0)
MARKET_OPEN = time(9, 15, 0)
MARKET_CLOSE = time(15, 30, 0)
POST_CLOSE_START = time(15, 40, 0)
POST_CLOSE_END = time(16, 0, 0)

# Official NSE & BSE Holidays (2024 - 2027)
# Maps date to holiday name
EXCHANGE_HOLIDAYS: Dict[date, str] = {
    # 2024
    date(2024, 1, 26): "Republic Day",
    date(2024, 3, 8): "Mahashivratri",
    date(2024, 3, 25): "Holi",
    date(2024, 3, 29): "Good Friday",
    date(2024, 4, 11): "Id-Ul-Fitr (Ramzan Id)",
    date(2024, 4, 17): "Ram Navami",
    date(2024, 5, 1): "Maharashtra Day",
    date(2024, 5, 20): "General Elections",
    date(2024, 6, 17): "Bakri Id",
    date(2024, 7, 17): "Muharram",
    date(2024, 8, 15): "Independence Day",
    date(2024, 10, 2): "Mahatma Gandhi Jayanti",
    date(2024, 11, 1): "Diwali Laxmi Pujan (Muhurat Trading)",
    date(2024, 11, 15): "Gurunanak Jayanti",
    date(2024, 12, 25): "Christmas",

    # 2025
    date(2025, 2, 26): "Mahashivratri",
    date(2025, 3, 14): "Holi",
    date(2025, 3, 31): "Id-Ul-Fitr",
    date(2025, 4, 10): "Mahavir Jayanti",
    date(2025, 4, 14): "Dr. Baba Saheb Ambedkar Jayanti",
    date(2025, 4, 18): "Good Friday",
    date(2025, 5, 1): "Maharashtra Day",
    date(2025, 6, 7): "Bakri Id",
    date(2025, 8, 15): "Independence Day",
    date(2025, 8, 27): "Ganesh Chaturthi",
    date(2025, 10, 2): "Mahatma Gandhi Jayanti / Dussehra",
    date(2025, 10, 21): "Diwali Laxmi Pujan (Muhurat Trading)",
    date(2025, 10, 22): "Diwali Balipratipada",
    date(2025, 11, 5): "Prakash Gurpurb Sri Guru Nanak Dev",
    date(2025, 12, 25): "Christmas",

    # 2026
    date(2026, 1, 26): "Republic Day",
    date(2026, 2, 16): "Mahashivratri",
    date(2026, 3, 3): "Holi",
    date(2026, 3, 20): "Id-Ul-Fitr",
    date(2026, 4, 3): "Good Friday",
    date(2026, 4, 14): "Dr. B.R. Ambedkar Jayanti",
    date(2026, 5, 1): "Maharashtra Day",
    date(2026, 5, 27): "Bakri Id",
    date(2026, 6, 26): "Muharram",
    date(2026, 8, 15): "Independence Day",
    date(2026, 10, 2): "Mahatma Gandhi Jayanti",
    date(2026, 10, 20): "Dussehra",
    date(2026, 11, 8): "Diwali Laxmi Pujan (Muhurat Trading)",
    date(2026, 11, 9): "Diwali Balipratipada",
    date(2026, 11, 24): "Gurunanak Jayanti",
    date(2026, 12, 25): "Christmas",

    # 2027
    date(2027, 1, 26): "Republic Day",
    date(2027, 3, 22): "Holi",
    date(2027, 3, 26): "Good Friday",
    date(2027, 4, 14): "Dr. B.R. Ambedkar Jayanti",
    date(2027, 8, 15): "Independence Day",
    date(2027, 10, 2): "Mahatma Gandhi Jayanti",
    date(2027, 12, 25): "Christmas",
}

# Special Muhurat trading dates and hours (e.g., Diwali evening session)
MUHURAT_SESSIONS: Dict[date, Tuple[time, time]] = {
    date(2024, 11, 1): (time(18, 15, 0), time(19, 15, 0)),
    date(2025, 10, 21): (time(18, 15, 0), time(19, 15, 0)),
    date(2026, 11, 8): (time(18, 15, 0), time(19, 15, 0)),
}


def get_ist_now() -> datetime:
    """Return the current time localized to Asia/Kolkata."""
    return datetime.now(IST)


def to_ist(dt: datetime) -> datetime:
    """Ensure datetime is timezone-aware and converted to IST."""
    if dt.tzinfo is None:
        return dt.replace(tzinfo=IST)
    return dt.astimezone(IST)


def is_weekend(d: date) -> bool:
    """Saturday (5) and Sunday (6) are regular market closures."""
    return d.weekday() >= 5


def get_holiday_name(d: date) -> Optional[str]:
    """Return holiday name if date is an exchange holiday, else None."""
    return EXCHANGE_HOLIDAYS.get(d)


def is_trading_day(d: date) -> bool:
    """Check if date is an active equity trading day (not a weekend or non-muhurat holiday)."""
    if is_weekend(d):
        return False
    if d in EXCHANGE_HOLIDAYS and d not in MUHURAT_SESSIONS:
        return False
    return True


def get_market_session(dt: Optional[datetime] = None) -> MarketSession:
    """Determine the current trading session in IST."""
    now_ist = to_ist(dt or get_ist_now())
    d = now_ist.date()
    t = now_ist.time()

    # Check Muhurat session first
    if d in MUHURAT_SESSIONS:
        m_start, m_end = MUHURAT_SESSIONS[d]
        if m_start <= t <= m_end:
            return MarketSession.MUHURAT

    # Check weekend
    if is_weekend(d):
        return MarketSession.WEEKEND

    # Check holiday
    if d in EXCHANGE_HOLIDAYS:
        return MarketSession.HOLIDAY

    # Regular trading day checks
    if PRE_OPEN_START <= t < PRE_OPEN_END:
        return MarketSession.PRE_OPEN
    elif MARKET_OPEN <= t <= MARKET_CLOSE:
        return MarketSession.OPEN
    elif POST_CLOSE_START <= t <= POST_CLOSE_END:
        return MarketSession.POST_CLOSE
    else:
        return MarketSession.CLOSED


def is_market_open(dt: Optional[datetime] = None) -> bool:
    """Return True if regular continuous trading or Muhurat trading is currently active."""
    session = get_market_session(dt)
    return session in (MarketSession.OPEN, MarketSession.MUHURAT)


def get_next_market_open(dt: Optional[datetime] = None) -> datetime:
    """Calculate the exact next market open timestamp in IST."""
    now_ist = to_ist(dt or get_ist_now())
    candidate_date = now_ist.date()
    candidate_time = now_ist.time()

    # If today is a trading day and it's before 9:15 AM
    if is_trading_day(candidate_date) and candidate_time < MARKET_OPEN:
        return datetime.combine(candidate_date, MARKET_OPEN, tzinfo=IST)

    # Otherwise, move to the next valid trading day
    candidate_date += timedelta(days=1)
    while not is_trading_day(candidate_date):
        candidate_date += timedelta(days=1)

    return datetime.combine(candidate_date, MARKET_OPEN, tzinfo=IST)


def get_previous_trading_day(d: Optional[date] = None) -> date:
    """Return the most recent completed or active trading date prior to given date."""
    if d is None:
        d = get_ist_now().date()
    candidate = d - timedelta(days=1)
    while not is_trading_day(candidate):
        candidate -= timedelta(days=1)
    return candidate


def get_market_status(dt: Optional[datetime] = None) -> dict:
    """Comprehensive dictionary describing the current market state."""
    now_ist = to_ist(dt or get_ist_now())
    current_date = now_ist.date()
    session = get_market_session(now_ist)
    active = is_market_open(now_ist)
    holiday = get_holiday_name(current_date)
    next_open = get_next_market_open(now_ist)

    next_close: Optional[datetime] = None
    if active:
        if session == MarketSession.MUHURAT:
            m_start, m_end = MUHURAT_SESSIONS[current_date]
            next_close = datetime.combine(current_date, m_end, tzinfo=IST)
        else:
            next_close = datetime.combine(current_date, MARKET_CLOSE, tzinfo=IST)

    return {
        "exchange": "NSE/BSE",
        "timezone": "Asia/Kolkata",
        "current_time": now_ist.isoformat(),
        "is_open": active,
        "session": session.value,
        "is_trading_day": is_trading_day(current_date),
        "holiday_name": holiday,
        "next_open": next_open.isoformat(),
        "next_close": next_close.isoformat() if next_close else None,
        "trading_hours": {
            "pre_open": "09:00 - 09:15 IST",
            "regular": "09:15 - 15:30 IST",
            "post_market": "15:40 - 16:00 IST",
        },
    }
