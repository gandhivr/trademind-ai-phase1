import csv
import hashlib
import io
import os
import re
from datetime import datetime, timezone
from typing import Optional
import httpx
from app.services.stock_master.models import AdapterResult, ParsedSecurity


class NseMasterAdapter:
    """Official National Stock Exchange (NSE) Equity Security Master Adapter."""

    PRIMARY_URL = "https://archives.nseindia.com/content/equities/EQUITY_L.csv"
    SECONDARY_URL = "https://nsearchives.nseindia.com/content/equities/EQUITY_L.csv"
    SME_URL = "https://archives.nseindia.com/content/equities/SME_EQUITY_L.csv"
    LOCAL_FALLBACK_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "data", "nse_equity_master.csv"))

    @classmethod
    async def fetch_and_parse(cls, custom_content: Optional[bytes] = None, file_name: Optional[str] = None) -> AdapterResult:
        """Retrieves and parses the official NSE equity master file."""
        if custom_content:
            checksum = hashlib.sha256(custom_content).hexdigest()
            return cls.parse_csv_content(
                content=custom_content,
                source_name="NSE_MANUAL_UPLOAD",
                source_url=None,
                file_name=file_name or "uploaded_nse_master.csv",
                checksum=checksum,
            )

        # Attempt download from official NSE archive endpoints
        content = None
        source_url = None
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,text/csv,*/*",
        }

        for url in [cls.PRIMARY_URL, cls.SECONDARY_URL]:
            try:
                async with httpx.AsyncClient(timeout=15.0, follow_redirects=True, headers=headers) as client:
                    resp = await client.get(url)
                    if resp.status_code == 200 and len(resp.content) > 1000 and b"SYMBOL" in resp.content:
                        content = resp.content
                        source_url = url
                        break
            except Exception:
                continue

        is_fallback = False
        if not content:
            # Graceful fallback to verified local snapshot if available
            if os.path.exists(cls.LOCAL_FALLBACK_PATH):
                with open(cls.LOCAL_FALLBACK_PATH, "rb") as f:
                    content = f.read()
                source_url = "LOCAL_BUNDLED_NSE_SNAPSHOT"
                is_fallback = True
            else:
                return AdapterResult(
                    source_name="NSE_EQUITY_L",
                    source_url=cls.PRIMARY_URL,
                    file_name="EQUITY_L.csv",
                    file_checksum=None,
                    errors=["Unable to download official NSE security master and local fallback is not available."],
                )

        checksum = hashlib.sha256(content).hexdigest()
        result = cls.parse_csv_content(
            content=content,
            source_name="NSE_EQUITY_L",
            source_url=source_url,
            file_name="EQUITY_L.csv",
            checksum=checksum,
        )
        result.is_fallback = is_fallback
        return result

    @classmethod
    def parse_csv_content(
        cls,
        content: bytes,
        source_name: str,
        source_url: Optional[str],
        file_name: str,
        checksum: str,
    ) -> AdapterResult:
        """Parses CSV bytes into validated ParsedSecurity records."""
        result = AdapterResult(
            source_name=source_name,
            source_url=source_url,
            file_name=file_name,
            file_checksum=checksum,
        )

        try:
            text = content.decode("utf-8-sig", errors="replace")
            reader = csv.reader(io.StringIO(text))
            
            raw_headers = next(reader, None)
            if not raw_headers:
                result.errors.append("File is empty or contains no header row.")
                return result

            # Normalize header names (strip spaces, uppercase)
            headers = [h.strip().upper() for h in raw_headers]
            header_map = {name: idx for idx, name in enumerate(headers)}

            def get_col_idx(*keys):
                for k in keys:
                    if k in header_map:
                        return header_map[k]
                return None

            # Validate mandatory columns
            sym_idx = get_col_idx("SYMBOL")
            name_idx = get_col_idx("NAME OF COMPANY", "COMPANY NAME", "NAME")
            isin_idx = get_col_idx("ISIN NUMBER", "ISIN")
            series_idx = get_col_idx("SERIES")

            if sym_idx is None or name_idx is None:
                result.errors.append(f"Missing mandatory columns in NSE CSV. Found headers: {headers}")
                return result

            seen_symbols = set()
            now = datetime.now(timezone.utc)

            for line_no, row in enumerate(reader, start=2):
                result.raw_count += 1
                if not row or len(row) <= max(sym_idx, name_idx):
                    result.invalid_count += 1
                    result.errors.append(f"Row {line_no}: Truncated or empty row.")
                    continue

                symbol = row[sym_idx].strip().upper()
                name = row[name_idx].strip()
                series = row[series_idx].strip().upper() if series_idx is not None and len(row) > series_idx else "EQ"
                isin = row[isin_idx].strip().upper() if isin_idx is not None and len(row) > isin_idx else None

                # Clean symbol
                if not symbol or not re.match(r"^[A-Z0-9\-&]+$", symbol):
                    result.invalid_count += 1
                    result.errors.append(f"Row {line_no}: Invalid symbol format '{symbol}'.")
                    continue

                if not name:
                    result.invalid_count += 1
                    result.errors.append(f"Row {line_no}: Missing company name for symbol '{symbol}'.")
                    continue

                # Check duplicate within file
                if symbol in seen_symbols:
                    result.invalid_count += 1
                    result.errors.append(f"Row {line_no}: Duplicate symbol '{symbol}' detected in source file.")
                    continue
                seen_symbols.add(symbol)

                # Validate ISIN (Standard 12 alphanumeric characters, typically starts with IN)
                if isin and not re.match(r"^[A-Z]{2}[A-Z0-9]{9}[0-9]$", isin):
                    result.errors.append(f"Row {line_no} ({symbol}): Non-standard ISIN format '{isin}'.")

                # SME Classification: NSE Emerge platform uses SM or ST series
                is_sme = series in ["SM", "ST"]
                sec_type = "SME_EQUITY" if is_sme else "EQUITY"

                sec = ParsedSecurity(
                    exchange="NSE",
                    symbol=symbol,
                    name=name,
                    company_name=name,
                    isin=isin,
                    series=series,
                    security_type=sec_type,
                    sector="Diversified",
                    listing_status="ACTIVE",
                    is_sme=is_sme,
                    is_active=True,
                    source_name=source_name,
                    source_updated_at=now,
                )
                result.securities.append(sec)
                result.valid_count += 1

        except Exception as e:
            result.errors.append(f"NSE parser exception: {str(e)}")

        return result
