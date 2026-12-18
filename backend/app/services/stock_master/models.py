from dataclasses import dataclass, field
from datetime import datetime
from typing import List, Optional


@dataclass
class ParsedSecurity:
    """Internal validated normalized representation of an equity security from an exchange source."""

    exchange: str  # NSE or BSE
    symbol: str  # Ticker symbol (e.g. RELIANCE, TCS, or BSE Scrip Code/ID)
    name: str  # Display company name
    company_name: str  # Full registered corporate name
    isin: Optional[str] = None  # 12-character International Securities Identification Number
    bse_scrip_code: Optional[str] = None  # Numeric BSE code (e.g. 500325)
    series: Optional[str] = None  # Trading series (EQ, BE, SM, ST, A, B, etc.)
    security_type: str = "EQUITY"  # EQUITY or SME_EQUITY
    sector: str = "Diversified"
    industry: Optional[str] = None
    listing_status: str = "ACTIVE"  # ACTIVE, SUSPENDED, DELISTED, REVIEW
    is_sme: bool = False
    is_active: bool = True
    source_name: str = "OFFICIAL_EXCHANGE"
    source_updated_at: Optional[datetime] = None


@dataclass
class AdapterResult:
    """Outcome of an exchange file download and parsing operation."""

    source_name: str
    source_url: Optional[str]
    file_name: Optional[str]
    file_checksum: Optional[str]  # SHA-256
    securities: List[ParsedSecurity] = field(default_factory=list)
    raw_count: int = 0
    valid_count: int = 0
    invalid_count: int = 0
    errors: List[str] = field(default_factory=list)
    is_fallback: bool = False
