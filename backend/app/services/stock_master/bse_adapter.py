import csv
import hashlib
import io
import os
import re
from datetime import datetime, timezone
from typing import Dict, Optional
import httpx
from app.services.stock_master.models import AdapterResult, ParsedSecurity


class BseMasterAdapter:
    """Official Bombay Stock Exchange (BSE) Security Master Adapter."""

    API_URL = "https://api.bseindia.com/BseIndiaAPI/api/ListofScripData/w?Group=&Scripcode=&industry=&segment=Equity&status=Active"
    LOCAL_FALLBACK_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "data", "bse_security_master.csv"))

    @classmethod
    async def fetch_and_parse(cls, custom_content: Optional[bytes] = None, file_name: Optional[str] = None) -> AdapterResult:
        """Retrieves and parses the official BSE equity scrip master."""
        if custom_content:
            checksum = hashlib.sha256(custom_content).hexdigest()
            return cls.parse_csv_content(
                content=custom_content,
                source_name="BSE_MANUAL_UPLOAD",
                source_url=None,
                file_name=file_name or "uploaded_bse_master.csv",
                checksum=checksum,
            )

        content = None
        source_url = None
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Accept": "application/json, text/plain, */*",
            "Referer": "https://www.bseindia.com/",
        }

        # Attempt to reach official BSE scrip endpoint
        try:
            async with httpx.AsyncClient(timeout=10.0, follow_redirects=True, headers=headers) as client:
                resp = await client.get(cls.API_URL)
                # Verify that response is valid data and not an HTML anti-bot challenge
                if resp.status_code == 200 and not resp.text.strip().startswith("<!DOCTYPE"):
                    content = resp.content
                    source_url = cls.API_URL
        except Exception:
            pass

        is_fallback = False
        if not content:
            # Gracefully fall back to local verified security master
            if os.path.exists(cls.LOCAL_FALLBACK_PATH):
                with open(cls.LOCAL_FALLBACK_PATH, "rb") as f:
                    content = f.read()
                source_url = "LOCAL_BUNDLED_BSE_SNAPSHOT"
                is_fallback = True
            else:
                return AdapterResult(
                    source_name="BSE_SCRIP_MASTER",
                    source_url=cls.API_URL,
                    file_name="bse_security_master.csv",
                    file_checksum=None,
                    errors=["BSE live endpoint protected by anti-bot challenge and local fallback file is missing."],
                )

        checksum = hashlib.sha256(content).hexdigest()
        result = cls.parse_csv_content(
            content=content,
            source_name="BSE_SCRIP_MASTER",
            source_url=source_url,
            file_name="bse_security_master.csv",
            checksum=checksum,
        )
        result.is_fallback = is_fallback
        return result

    @classmethod
    def load_security_ids(cls, path: Optional[str] = None) -> Dict[str, str]:
        """Map BSE scrip code -> BSE Security Id (the exchange trading symbol, 531119 -> CEENIK).

        BSE rows are stored by numeric scrip code, but the quote feed only knows BSE listings by
        Security Id (``CEENIK.BO``); numeric tickers (``531119.BO``) are 404 or frozen in 2024.
        Companies listed only on BSE have no ISIN to borrow an NSE symbol from, so this map is
        the only way to price them.
        """
        path = path or cls.LOCAL_FALLBACK_PATH
        mapping: Dict[str, str] = {}
        if not os.path.exists(path):
            return mapping
        with open(path, encoding="utf-8-sig", errors="replace", newline="") as f:
            reader = csv.reader(f)
            headers = [h.strip().upper() for h in next(reader, [])]
            code_idx = next((headers.index(k) for k in ("SECURITY CODE", "SCRIPCODE", "SCRIP CODE", "CODE") if k in headers), None)
            id_idx = next((headers.index(k) for k in ("SECURITY ID", "SCRIP ID", "SYMBOL", "TRADINGSYMBOL") if k in headers), None)
            if code_idx is None or id_idx is None:
                return mapping
            for row in reader:
                if len(row) <= max(code_idx, id_idx):
                    continue
                code = row[code_idx].strip()
                sec_id = row[id_idx].strip().upper()
                if code and sec_id and not sec_id.isdigit():
                    mapping[code] = sec_id
        return mapping

    @classmethod
    def parse_csv_content(
        cls,
        content: bytes,
        source_name: str,
        source_url: Optional[str],
        file_name: str,
        checksum: str,
    ) -> AdapterResult:
        """Parses CSV bytes into validated ParsedSecurity records for BSE."""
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

            # Normalize headers
            headers = [h.strip().upper() for h in raw_headers]
            header_map = {name: idx for idx, name in enumerate(headers)}

            def get_col_idx(*keys):
                for k in keys:
                    if k in header_map:
                        return header_map[k]
                return None

            # Column detection
            code_idx = get_col_idx("SECURITY CODE", "SCRIPCODE", "SCRIP CODE", "CODE")
            id_idx = get_col_idx("SECURITY ID", "SCRIP ID", "SYMBOL", "TRADINGSYMBOL")
            name_idx = get_col_idx("SECURITY NAME", "COMPANY NAME", "NAME")
            isin_idx = get_col_idx("ISIN NO", "ISIN", "ISIN NUMBER")
            group_idx = get_col_idx("GROUP")
            status_idx = get_col_idx("STATUS")
            ind_idx = get_col_idx("INDUSTRY", "SECTOR")

            if code_idx is None or id_idx is None:
                result.errors.append(f"Missing mandatory columns (Security Code / Security Id) in BSE CSV. Headers: {headers}")
                return result

            seen_codes = set()
            now = datetime.now(timezone.utc)

            for line_no, row in enumerate(reader, start=2):
                result.raw_count += 1
                if not row or len(row) <= max(code_idx, id_idx):
                    result.invalid_count += 1
                    result.errors.append(f"Row {line_no}: Truncated row.")
                    continue

                scrip_code = row[code_idx].strip()
                scrip_id = row[id_idx].strip().upper()
                name = row[name_idx].strip() if name_idx is not None and len(row) > name_idx else scrip_id
                isin = row[isin_idx].strip().upper() if isin_idx is not None and len(row) > isin_idx else None
                group = row[group_idx].strip().upper() if group_idx is not None and len(row) > group_idx else "B"
                raw_status = row[status_idx].strip().upper() if status_idx is not None and len(row) > status_idx else "ACTIVE"
                industry = row[ind_idx].strip() if ind_idx is not None and len(row) > ind_idx else "Diversified"

                # Validate numeric BSE code
                if not scrip_code or not re.match(r"^\d{4,8}$", scrip_code):
                    result.invalid_count += 1
                    result.errors.append(f"Row {line_no}: Invalid BSE scrip code '{scrip_code}'.")
                    continue

                # Use Security Code as primary symbol on BSE (with scrip ID as secondary/fallback)
                symbol = scrip_code

                if scrip_code in seen_codes:
                    result.invalid_count += 1
                    result.errors.append(f"Row {line_no}: Duplicate BSE code '{scrip_code}'.")
                    continue
                seen_codes.add(scrip_code)

                # SME Classification: BSE SME platform uses group M or MT
                is_sme = group in ["M", "MT"]
                sec_type = "SME_EQUITY" if is_sme else "EQUITY"

                # Status mapping
                listing_status = "ACTIVE"
                if "SUSP" in raw_status:
                    listing_status = "SUSPENDED"
                elif "DELIST" in raw_status:
                    listing_status = "DELISTED"

                # Clean ISIN if present
                if isin and not re.match(r"^[A-Z]{2}[A-Z0-9]{9}[0-9]$", isin):
                    isin = None

                sec = ParsedSecurity(
                    exchange="BSE",
                    symbol=symbol,
                    name=name,
                    company_name=name,
                    isin=isin if isin else None,
                    bse_scrip_code=scrip_code,
                    series=group,
                    security_type=sec_type,
                    sector=industry if industry else "Diversified",
                    industry=industry if industry else None,
                    listing_status=listing_status,
                    is_sme=is_sme,
                    is_active=(listing_status == "ACTIVE"),
                    source_name=source_name,
                    source_updated_at=now,
                )
                result.securities.append(sec)
                result.valid_count += 1

        except Exception as e:
            result.errors.append(f"BSE parser exception: {str(e)}")

        return result
