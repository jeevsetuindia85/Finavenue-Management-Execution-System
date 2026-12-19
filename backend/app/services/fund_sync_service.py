import asyncio
import html
import io
import json
import re
from datetime import datetime, date, timezone
from typing import Dict, List, Optional, Tuple
import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.product import MarketFund, FundDocument, FundSnapshotHistory


APMI_REPORT_URL = "https://www.apmiindia.org/apmi/welcomeiaperformance.htm?action=loadIAReport"
APMI_INSIGHT_URL = "https://www.apmiindia.org/apmi/IaInsight.htm?IAID={iaid}"
SEBI_AIF_URL = "https://www.sebi.gov.in/sebiweb/other/OtherAction.do?doRecognisedFpi=yes&intmId=16"
ZFUNDS_AIF_SITEMAP = "https://zfunds.in/sitemaps/aif-schemes.xml"
ZFUNDS_PMS_SITEMAP = "https://zfunds.in/sitemaps/pms-schemes.xml"


def _clean_html_text(fragment: str) -> str:
    txt = re.sub(r"<[^>]+>", " ", fragment)
    txt = html.unescape(txt)
    return re.sub(r"\s+", " ", txt).strip()


def _parse_float(val: str) -> Optional[float]:
    if not val:
        return None
    s = val.replace(",", "").replace("₹", "").replace("%", "").strip()
    if s.upper() in ("NA", "N/A", "-", "--", ""):
        return None
    try:
        return round(float(s), 2)
    except ValueError:
        return None


def _latest_month_end_str() -> Tuple[str, str]:
    """Return previous completed month end as ('YYYY-MM-DD', 'Mon-YYYY')."""
    today = date.today()
    first_of_this_month = today.replace(day=1)
    from datetime import timedelta
    prev_end = first_of_this_month - timedelta(days=1)
    return prev_end.strftime("%Y-%m-%d"), prev_end.strftime("%b-%Y")


async def fetch_apmi_pms_schemes() -> Tuple[List[Dict], str]:
    """Fetch live PMS performance & benchmark TRI comparisons across all strategies from APMI India."""
    as_on_iso, reporting_label = _latest_month_end_str()
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        "Content-Type": "application/x-www-form-urlencoded",
        "Referer": "https://www.apmiindia.org/apmi/welcomeiaperformance.htm?action=PMSmenu",
    }
    strategies = ["Equity", "Debt", "Hybrid", "Multi Asset"]
    parsed_records: List[Dict] = []

    async with httpx.AsyncClient(timeout=35.0, follow_redirects=True) as client:
        for strat in strategies:
            try:
                resp = await client.post(
                    APMI_REPORT_URL,
                    data={
                        "strategyname": strat,
                        "servicetype": "D",
                        "benchmark": "benchmark",
                        "asOnDate": as_on_iso,
                    },
                    headers=headers,
                )
                if resp.status_code != 200 or len(resp.text) < 500:
                    continue

                trs = re.findall(r"<tr[^>]*>(.*?)</tr>", resp.text, re.S)
                # Skip header row (index 0); paired rows: (IA row, Benchmark row)
                i = 1
                while i < len(trs):
                    row_html = trs[i]
                    # Check if this row is an IA row (contains IaInsight link or rowspan="2")
                    ia_match = re.search(r"IaInsight\.htm\?IAID=(\d+)", row_html)
                    if not ia_match and 'rowspan="2"' not in row_html:
                        i += 1
                        continue

                    iaid = ia_match.group(1) if ia_match else None
                    tds = re.findall(r"<td[^>]*>(.*?)</td>", row_html, re.S)
                    if len(tds) < 12:
                        i += 1
                        continue

                    amc_name = _clean_html_text(tds[0])
                    # Second cell can contain commented old anchor + live anchor
                    live_anchor = re.search(r"<a[^>]*href=\"IaInsight\.htm\?IAID=\d+\"[^>]*>(.*?)</a>", tds[1], re.S)
                    scheme_name = _clean_html_text(live_anchor.group(1)) if live_anchor else _clean_html_text(tds[1])
                    aum_cr = _parse_float(_clean_html_text(tds[2]))
                    ret_1m = _parse_float(_clean_html_text(tds[3]))
                    ret_3m = _parse_float(_clean_html_text(tds[4]))
                    ret_6m = _parse_float(_clean_html_text(tds[5]))
                    ret_1y = _parse_float(_clean_html_text(tds[6]))
                    ret_2y = _parse_float(_clean_html_text(tds[7]))
                    ret_3y = _parse_float(_clean_html_text(tds[8]))
                    ret_4y = _parse_float(_clean_html_text(tds[9]))
                    ret_5y = _parse_float(_clean_html_text(tds[10]))
                    ret_itd = _parse_float(_clean_html_text(tds[11]))

                    # Paired Benchmark TRI row
                    bench_name = None
                    b_1m = b_3m = b_6m = b_1y = b_2y = b_3y = b_4y = b_5y = b_itd = None
                    if i + 1 < len(trs):
                        b_tds = re.findall(r"<td[^>]*>(.*?)</td>", trs[i + 1], re.S)
                        # Benchmark row omits rowspan td[0], so td[0] is Benchmark Name, td[1] is NA AUM, td[2..10] are returns
                        if len(b_tds) >= 11 and "IaInsight.htm" not in trs[i + 1]:
                            bench_name = _clean_html_text(b_tds[0])
                            b_1m = _parse_float(_clean_html_text(b_tds[2]))
                            b_3m = _parse_float(_clean_html_text(b_tds[3]))
                            b_6m = _parse_float(_clean_html_text(b_tds[4]))
                            b_1y = _parse_float(_clean_html_text(b_tds[5]))
                            b_2y = _parse_float(_clean_html_text(b_tds[6]))
                            b_3y = _parse_float(_clean_html_text(b_tds[7]))
                            b_4y = _parse_float(_clean_html_text(b_tds[8]))
                            b_5y = _parse_float(_clean_html_text(b_tds[9]))
                            b_itd = _parse_float(_clean_html_text(b_tds[10]))
                            i += 2
                        else:
                            i += 1
                    else:
                        i += 1

                    ext_id = f"APMI-{iaid}" if iaid else f"APMI-{re.sub(r'[^A-Za-z0-9]', '', scheme_name)[:40]}"
                    parsed_records.append({
                        "fund_type": "PMS",
                        "external_id": ext_id,
                        "name": scheme_name,
                        "amc_name": amc_name,
                        "category": "Discretionary PMS",
                        "strategy": strat,
                        "aum_cr": aum_cr,
                        "min_investment": "₹50 Lakhs (SEBI Min.)",
                        "benchmark_name": bench_name,
                        "return_1m": ret_1m,
                        "return_3m": ret_3m,
                        "return_6m": ret_6m,
                        "return_12m": ret_1y,
                        "return_1y": ret_1y,
                        "return_2y": ret_2y,
                        "return_3y": ret_3y,
                        "return_4y": ret_4y,
                        "return_5y": ret_5y,
                        "return_itd": ret_itd,
                        "benchmark_1m": b_1m,
                        "benchmark_3m": b_3m,
                        "benchmark_6m": b_6m,
                        "benchmark_1y": b_1y,
                        "benchmark_2y": b_2y,
                        "benchmark_3y": b_3y,
                        "benchmark_4y": b_4y,
                        "benchmark_5y": b_5y,
                        "benchmark_itd": b_itd,
                        "reporting_period": reporting_label,
                        "data_source_name": "APMI India Official Portal",
                        "data_source_url": APMI_INSIGHT_URL.format(iaid=iaid) if iaid else "https://www.apmiindia.org/apmi/welcomeiaperformance.htm?action=PMSmenu",
                    })
            except Exception as e:
                print(f"APMI sync warning for strategy={strat}: {e}", flush=True)

    return parsed_records, reporting_label


async def enrich_pms_from_ia_insight(fund: MarketFund) -> bool:
    """Fetch individual IaInsight page for Manager, Inception Date, Fees, Min Investment & Purpose."""
    if not fund.external_id or not fund.external_id.startswith("APMI-"):
        return False
    iaid = fund.external_id.replace("APMI-", "")
    if not iaid.isdigit():
        return False

    url = APMI_INSIGHT_URL.format(iaid=iaid)
    try:
        async with httpx.AsyncClient(timeout=15.0, follow_redirects=True) as client:
            resp = await client.get(url, headers={"User-Agent": "Mozilla/5.0"})
            if resp.status_code != 200:
                return False
            txt = resp.text

        def extract_label_val(label: str) -> Optional[str]:
            pat = re.compile(
                rf"{re.escape(label)}\s*</[^>]+>\s*(?:<[^>]+>\s*)*([^<]+)",
                re.I | re.S,
            )
            m = pat.search(txt)
            if not m:
                # Fallback over clean pipe text
                clean = _clean_html_text(txt)
                m2 = re.search(rf"{re.escape(label)}\s+([^|\n]{{2,120}})", clean, re.I)
                return m2.group(1).strip() if m2 else None
            val = html.unescape(re.sub(r"\s+", " ", m.group(1))).strip()
            return None if val.upper() in ("NA", "N/A", "") else val

        clean_text = html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " | ", txt)))

        def pipe_val(label: str) -> Optional[str]:
            m = re.search(rf"\|\s*{re.escape(label)}\s*(?:\|\s*)+([^|]+)", clean_text, re.I)
            if not m:
                return None
            v = m.group(1).strip()
            return None if v.upper() in ("NA", "N/A", "") else v

        bm = pipe_val("Benchmark")
        if bm and not fund.benchmark_name:
            fund.benchmark_name = bm

        inc = pipe_val("Date Of Inception")
        if inc:
            fund.launch_date = inc

        age_str = pipe_val("Age")
        if age_str:
            m_age = re.search(r"(\d+(?:\.\d+)?)", age_str)
            if m_age:
                fund.vintage_years = float(m_age.group(1))

        min_inv = pipe_val("Min. Inv. Amount")
        if min_inv:
            digits = re.sub(r"[^\d]", "", min_inv)
            if digits:
                amt = int(digits)
                if amt >= 10000000:
                    fund.min_investment = f"₹{amt / 10000000:.2f} Cr"
                elif amt >= 100000:
                    fund.min_investment = f"₹{amt / 100000:.0f} Lakhs"
                else:
                    fund.min_investment = min_inv

        fixed_fee = pipe_val("Fixed Fees Structure")
        var_fee = pipe_val("Variable Fees Structure")
        exit_load = pipe_val("Exit Load")
        fee_parts = []
        if fixed_fee:
            fee_parts.append(f"Fixed: {fixed_fee}")
        if var_fee:
            fee_parts.append(f"Variable: {var_fee}")
        if exit_load:
            fee_parts.append(f"Exit Load: {exit_load}")
        if fee_parts:
            fund.fee_structure = " | ".join(fee_parts)

        purpose = pipe_val("Purpose")
        if purpose:
            fund.purpose_summary = purpose

        # Fund Manager section (skip HTML comment tokens like '-->')
        fm_idx = clean_text.find("Fund Manager Details")
        if fm_idx > -1:
            fm_slice = clean_text[fm_idx:fm_idx + 600]
            fm_tokens = [
                t.strip()
                for t in fm_slice.split("|")
                if t.strip() and "-->" not in t and t.strip().lower() not in ("fund manager details", "na", "work exp.", "email id", "mobile no", "details")
            ]
            for tok in fm_tokens:
                if re.match(r"^[A-Za-z][A-Za-z.\s]{2,70}$", tok):
                    fund.fund_manager = tok
                    break

        turnover_m = re.search(r"1 Year Turnover\s*(?:\|\s*)+([\d.]+)", clean_text)
        if turnover_m:
            fund.turnover_ratio_1y = f"{turnover_m.group(1)}%"

        as_on_m = re.search(r"Turnover Details As On\s+(\d{2}/\d{2}/\d{4})", clean_text)
        if as_on_m:
            fund.reporting_period = as_on_m.group(1)

        fund.details_enriched = 1
        fund.last_updated_at = datetime.now(timezone.utc)
        return True
    except Exception as e:
        print(f"IaInsight enrich notice for {fund.external_id}: {e}", flush=True)
        return False


def _parse_sebi_aif_cards(html_text: str) -> List[Dict]:
    records: List[Dict] = []
    # Split by card-table blocks (each page holds 25 SEBI AIF registration cards)
    blocks = re.split(r'<div class="fixed-table-body card-table">', html_text)[1:]
    for blk in blocks:
        pairs = re.findall(
            r'<div class="title[^"]*">\s*<span>(.*?)</span>\s*</div>\s*<div class="value[^"]*">\s*<span>(.*?)</span>',
            blk,
            re.S,
        )
        kv = {_clean_html_text(k).rstrip(":"): _clean_html_text(v) for k, v in pairs}
        reg_no = kv.get("Registration No.") or kv.get("Registration No")
        name = kv.get("Name")
        if not reg_no and not name:
            continue
        if not reg_no or "AIF" not in reg_no.upper():
            continue

        reg_upper = reg_no.upper()
        if "AIF1" in reg_upper:
            cat = "CAT I AIF"
            strat = "Venture Capital / Impact / SME"
        elif "AIF2" in reg_upper:
            cat = "CAT II AIF"
            strat = "Private Equity / Debt / Structured Credit"
        elif "AIF3" in reg_upper:
            cat = "CAT III AIF"
            strat = "Long-Only / Long-Short Hedge"
        else:
            cat = "CAT II AIF"
            strat = "Alternative Investment Fund"

        contact = kv.get("Contact Person")
        validity = kv.get("Validity")
        address = kv.get("Address")
        launch_dt = validity.split("-")[0].strip() if validity and "-" in validity else validity

        records.append({
            "fund_type": "AIF",
            "external_id": f"SEBI-{reg_no}",
            "registration_number": reg_no,
            "name": name or reg_no,
            "amc_name": name or reg_no,
            "fund_manager": contact or None,
            "launch_date": launch_dt,
            "category": cat,
            "strategy": strat,
            "min_investment": "₹1 Crore (SEBI Reg.)",
            "purpose_summary": f"SEBI Registered AIF ({reg_no}). Location: {address}" if address else f"SEBI Registered AIF ({reg_no})",
            "reporting_period": date.today().strftime("%b-%Y"),
            "data_source_name": "SEBI Registered AIF Directory",
            "data_source_url": SEBI_AIF_URL,
        })
    return records


SEBI_AIF_AJAX_URL = "https://www.sebi.gov.in/sebiweb/ajax/other/getintmfpiinfo.jsp"


async def fetch_sebi_aif_registry(max_pages: int = 85) -> List[Dict]:
    """Fetch SEBI-registered AIFs from sebi.gov.in (handles AJAX pagination safely)."""
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
    all_records: List[Dict] = []
    seen_ids = set()

    try:
        async with httpx.AsyncClient(timeout=20.0, follow_redirects=True) as client:
            r0 = await client.get(SEBI_AIF_URL, headers=headers)
            if r0.status_code == 200:
                for rec in _parse_sebi_aif_cards(r0.text):
                    if rec["external_id"] not in seen_ids:
                        seen_ids.add(rec["external_id"])
                        all_records.append(rec)

                ajax_headers = {
                    **headers,
                    "Referer": SEBI_AIF_URL,
                    "Origin": "https://www.sebi.gov.in",
                    "Content-Type": "application/x-www-form-urlencoded",
                    "X-Requested-With": "XMLHttpRequest",
                }
                for page in range(1, max_pages):
                    try:
                        rp = await client.post(
                            SEBI_AIF_AJAX_URL,
                            data={
                                "nextValue": "1",
                                "next": "n",
                                "intmId": "16",
                                "contPer": "",
                                "name": "",
                                "regNo": "",
                                "email": "",
                                "location": "",
                                "exchange": "",
                                "affiliate": "",
                                "alp": "",
                                "doDirect": str(page),
                                "intmIds": "",
                            },
                            headers=ajax_headers,
                        )
                        if rp.status_code != 200:
                            break
                        page_recs = _parse_sebi_aif_cards(rp.text)
                        if not page_recs:
                            break
                        added = 0
                        for rec in page_recs:
                            if rec["external_id"] not in seen_ids:
                                seen_ids.add(rec["external_id"])
                                all_records.append(rec)
                                added += 1
                        if added == 0:
                            break
                    except Exception:
                        break
    except Exception as e:
        print(f"SEBI AIF fetch notice: {e}", flush=True)

    return all_records


def extract_fund_metrics_from_pdf(file_bytes: bytes, filename: str) -> Dict:
    """Extract disclosed performance, sector, market-cap, and holdings metrics from an uploaded Factsheet/PPM PDF."""
    if not filename.lower().endswith(".pdf"):
        return {}
    try:
        from pypdf import PdfReader
        reader = PdfReader(io.BytesIO(file_bytes))
        text = "\n".join((p.extract_text() or "") for p in reader.pages[:15])
    except Exception as e:
        print(f"Fund PDF parse warning: {e}", flush=True)
        return {}

    if not text.strip():
        return {}

    extracted: Dict = {}

    # AUM (Cr)
    aum_m = re.search(r"(?i)(?:AUM|Assets\s+Under\s+Management|Fund\s+Size)\s*[:\-]?\s*(?:₹|Rs\.?|INR)?\s*([\d,]+(?:\.\d+)?)\s*(?:Cr|Crore)", text)
    if aum_m:
        val = _parse_float(aum_m.group(1))
        if val is not None:
            extracted["aum_cr"] = val

    # Benchmark
    bm_m = re.search(r"(?i)Benchmark\s*[:\-]\s*([A-Za-z0-9\s\-&]+TRI|[A-Za-z0-9\s\-&]{4,40})", text)
    if bm_m:
        extracted["benchmark_name"] = bm_m.group(1).strip()

    # Fund Manager
    fm_m = re.search(r"(?i)Fund\s+Manager\s*[:\-]\s*([A-Za-z.\s]{3,60})", text)
    if fm_m:
        extracted["fund_manager"] = fm_m.group(1).strip()

    # Returns by horizon label
    period_patterns = {
        "return_1m": r"(?i)(?:1\s*Month|1M)\s*[:\-]?\s*(-?\d+(?:\.\d+)?)\s*%",
        "return_3m": r"(?i)(?:3\s*Months?|3M)\s*[:\-]?\s*(-?\d+(?:\.\d+)?)\s*%",
        "return_6m": r"(?i)(?:6\s*Months?|6M)\s*[:\-]?\s*(-?\d+(?:\.\d+)?)\s*%",
        "return_ytd": r"(?i)(?:YTD)\s*[:\-]?\s*(-?\d+(?:\.\d+)?)\s*%",
        "return_1y": r"(?i)(?:1\s*Year|12\s*Months?|1Y)\s*[:\-]?\s*(-?\d+(?:\.\d+)?)\s*%",
        "return_3y": r"(?i)(?:3\s*Years?|3Y)\s*[:\-]?\s*(-?\d+(?:\.\d+)?)\s*%",
        "return_5y": r"(?i)(?:5\s*Years?|5Y)\s*[:\-]?\s*(-?\d+(?:\.\d+)?)\s*%",
        "return_itd": r"(?i)(?:Since\s+Inception|ITD|SI)\s*[:\-]?\s*(-?\d+(?:\.\d+)?)\s*%",
    }
    for key, pat in period_patterns.items():
        m = re.search(pat, text)
        if m:
            v = _parse_float(m.group(1))
            if v is not None:
                extracted[key] = v
                if key == "return_1y":
                    extracted["return_12m"] = v

    # Market Cap Split
    mcap = {}
    for label, pat in [
        ("large_cap", r"(?i)Large[\s\-]*Cap\s*[:\-]?\s*(\d+(?:\.\d+)?)\s*%"),
        ("mid_cap", r"(?i)Mid[\s\-]*Cap\s*[:\-]?\s*(\d+(?:\.\d+)?)\s*%"),
        ("small_cap", r"(?i)Small[\s\-]*Cap\s*[:\-]?\s*(\d+(?:\.\d+)?)\s*%"),
        ("unlisted", r"(?i)Unlisted\s*[:\-]?\s*(\d+(?:\.\d+)?)\s*%"),
        ("cash", r"(?i)(?:Cash|Cash\s*&\s*Equivalents)\s*[:\-]?\s*(\d+(?:\.\d+)?)\s*%"),
    ]:
        m = re.search(pat, text)
        if m:
            v = _parse_float(m.group(1))
            if v is not None and 0 <= v <= 100:
                mcap[label] = v
    if mcap:
        extracted["market_cap_json"] = json.dumps(mcap)
        if "cash" in mcap:
            extracted["cash_position_pct"] = mcap["cash"]

    # Sector Exposure (matching common Indian equity sectors + percentage)
    known_sectors = [
        "Financial Services", "Financials", "Banking", "Information Technology", "IT",
        "Healthcare", "Pharma", "Consumer", "FMCG", "Industrials", "Capital Goods",
        "Automobile", "Auto", "Energy", "Oil & Gas", "Materials", "Chemicals",
        "Telecom", "Utilities", "Real Estate", "Metals", "Infrastructure",
    ]
    sectors_found = []
    for sec in known_sectors:
        m = re.search(rf"(?i)\b{re.escape(sec)}\b\s*[:\-]?\s*(\d{{1,2}}(?:\.\d{{1,2}})?)\s*%", text)
        if m:
            pct = _parse_float(m.group(1))
            if pct is not None and 0 < pct <= 100:
                sectors_found.append({"sector": sec, "pct": pct})
    if sectors_found:
        extracted["sector_allocation_json"] = json.dumps(sectors_found[:12])

    return extracted


def _num(val) -> Optional[float]:
    if val is None or isinstance(val, bool):
        return None
    try:
        return round(float(val), 2)
    except (TypeError, ValueError):
        return None


def _format_inr_amount(val) -> Optional[str]:
    v = _num(val)
    if v is None or v <= 0:
        return None
    if v >= 10000000:
        cr = v / 10000000.0
        return f"₹{cr:g} Cr" if abs(cr - round(cr)) < 1e-6 else f"₹{cr:.2f} Cr"
    if v >= 100000:
        lk = v / 100000.0
        return f"₹{lk:.0f} Lakhs"
    return f"₹{v:,.0f}"


def _norm_fund_key(text: Optional[str]) -> str:
    if not text:
        return ""
    s = text.lower()
    for stop in ("pms", "fund", "plan", "scheme", "strategy", "portfolio", "approach", "asset management", "amc", "private limited", "pvt", "ltd", "llp", "india"):
        s = re.sub(rf"\b{re.escape(stop)}\b", " ", s)
    return re.sub(r"[^a-z0-9]", "", s)


def _derive_aif_category(sub_cat: str, asset_cat: str) -> Tuple[str, str]:
    up = f"{sub_cat} {asset_cat}".upper()
    if "CAT III" in up or "CATEGORY III" in up:
        cat = "CAT III AIF"
    elif "CAT II" in up or "CATEGORY II" in up:
        cat = "CAT II AIF"
    elif "CAT I" in up or "CATEGORY I" in up:
        cat = "CAT I AIF"
    else:
        cat = "CAT II AIF"

    parts = [p.strip() for p in (asset_cat, sub_cat) if p and p.strip()]
    strat = " - ".join(parts) if parts else "Alternative Investment Fund"
    return cat, strat[:255]


def _parse_zfunds_next_data(html_text: str, page_url: str, fund_type: str) -> Optional[Dict]:
    """Parse Next.js __NEXT_DATA__ public factsheet metrics from ZFunds AIF/PMS scheme pages."""
    m = re.search(r'<script id="__NEXT_DATA__" type="application/json">(.*?)</script>', html_text, re.S)
    if not m:
        return None
    try:
        payload = json.loads(m.group(1))
        d = payload.get("props", {}).get("pageProps", {}).get("data")
    except Exception:
        return None

    if not isinstance(d, dict) or not d.get("scheme_name"):
        return None

    slug = page_url.rstrip("/").split("/")[-1]
    el = d.get("elite") or {}
    secs = el.get("sections") or {}
    tiles = (secs.get("hero") or {}).get("tiles") or {}

    scheme_name = str(d.get("scheme_name") or "").strip()
    amc_name = str(d.get("fund_house") or "").strip() or scheme_name
    sub_cat = str(d.get("asset_sub_category") or "").strip()
    asset_cat = str(d.get("asset_category") or "").strip()

    if fund_type == "AIF":
        category, strategy = _derive_aif_category(sub_cat, asset_cat)
    else:
        category = "Discretionary PMS"
        strategy = sub_cat or asset_cat or "Equity"

    # AUM (Cr) - treat 0 or negative as undisclosed (None)
    aum_cr = _num(d.get("fund_size"))
    if aum_cr is None or aum_cr <= 0:
        aum_cr = _num(((tiles.get("fundSize") or {}).get("value") or {}).get("raw"))
    if aum_cr is not None and aum_cr <= 0:
        aum_cr = None

    # Min Investment & Launch Date & Vintage
    min_inv = _format_inr_amount(d.get("min_invest"))
    if not min_inv and fund_type == "AIF":
        min_inv = "₹1 Crore (SEBI Min.)"
    launch_dt = str(d.get("date_of_inception") or "").strip() or None

    vintage_years = None
    months_raw = ((tiles.get("fundAge") or {}).get("months") or {}).get("raw")
    if months_raw is not None:
        m_num = _num(months_raw)
        if m_num is not None and m_num > 0:
            vintage_years = round(m_num / 12.0, 1)

    # Fund Manager(s)
    mgr_list = (secs.get("managers") or {}).get("managers") or []
    mgr_names = [str(x.get("name")).strip() for x in mgr_list if isinstance(x, dict) and x.get("name")]
    fund_manager = ", ".join(mgr_names[:2]) if mgr_names else None

    # Fee Structure
    fee_raw = str((secs.get("feePlans") or {}).get("raw") or "").strip()
    exit_raw = str(d.get("exit_load_rate") or "").strip()
    fee_parts = []
    if fee_raw and "NO OPTION" not in fee_raw.upper():
        fee_parts.append(fee_raw)
    elif fee_raw:
        # Keep non-trivial parts if partially disclosed
        kept = [seg.strip() for seg in fee_raw.split(",") if "NO OPTION" not in seg.upper() and ":" in seg]
        if kept:
            fee_parts.append(", ".join(kept))
    if exit_raw and "NO OPTION" not in exit_raw.upper():
        fee_parts.append(exit_raw)
    fee_structure = " | ".join(fee_parts)[:500] if fee_parts else None

    # Trailing Returns & Benchmark TRI
    ret_map: Dict[str, Optional[float]] = {}
    bench_map: Dict[str, Optional[float]] = {}
    for row in ((secs.get("trailingReturns") or {}).get("rows") or []):
        if not isinstance(row, dict):
            continue
        p = str(row.get("period") or "").strip().upper()
        f_val = _num((row.get("fund") or {}).get("raw"))
        b_val = _num((row.get("benchmark") or {}).get("raw"))
        if p == "1M":
            ret_map["return_1m"] = f_val
            bench_map["benchmark_1m"] = b_val
        elif p == "3M":
            ret_map["return_3m"] = f_val
            bench_map["benchmark_3m"] = b_val
        elif p == "6M":
            ret_map["return_6m"] = f_val
            bench_map["benchmark_6m"] = b_val
        elif p == "YTD":
            ret_map["return_ytd"] = f_val
        elif p == "1Y":
            ret_map["return_1y"] = f_val
            ret_map["return_12m"] = f_val
            bench_map["benchmark_1y"] = b_val
        elif p == "2Y":
            ret_map["return_2y"] = f_val
            bench_map["benchmark_2y"] = b_val
        elif p == "3Y":
            ret_map["return_3y"] = f_val
            bench_map["benchmark_3y"] = b_val
        elif p == "5Y":
            ret_map["return_5y"] = f_val
            bench_map["benchmark_5y"] = b_val
        elif p == "SI":
            ret_map["return_itd"] = f_val
            bench_map["benchmark_itd"] = b_val

    # Market Cap Split
    port = secs.get("portfolio") or {}
    mcap: Dict[str, float] = {}
    cash_pct = None
    for bar in (((port.get("allocation") or {}).get("marketCap") or {}).get("bars") or []):
        if not isinstance(bar, dict):
            continue
        lbl = str(bar.get("label") or "").lower()
        v = _num((bar.get("value") or {}).get("raw"))
        if v is None:
            continue
        if "large" in lbl:
            mcap["large_cap"] = v
        elif "mid" in lbl:
            mcap["mid_cap"] = v
        elif "small" in lbl:
            mcap["small_cap"] = v
        elif "cash" in lbl or "other" in lbl:
            mcap["cash"] = v
            cash_pct = v

    # Sector Allocation
    sectors_out = []
    for row in ((port.get("sectors") or {}).get("rows") or []):
        if not isinstance(row, dict) or not row.get("name"):
            continue
        pct = _num((row.get("weight") or {}).get("raw"))
        if pct is not None and pct > 0:
            sectors_out.append({"sector": str(row["name"]).strip(), "pct": pct})

    # Top Holdings + Cash + Top 10 Concentration
    holdings_out = []
    for row in ((secs.get("holdings") or {}).get("rows") or []):
        if not isinstance(row, dict) or not row.get("name"):
            continue
        hname = str(row["name"]).strip()
        w = _num((row.get("weight") or {}).get("raw"))
        if "cash" in hname.lower() and "equivalent" in hname.lower():
            if cash_pct is None and w is not None:
                cash_pct = w
            continue
        if w is not None and w > 0:
            holdings_out.append({
                "company": hname,
                "sector": str(row.get("sector") or "Equity").strip(),
                "pct": w,
            })

    top10 = holdings_out[:10]
    top10_conc = round(sum(h["pct"] for h in top10), 2) if top10 else None
    raw_rep = str(el.get("asOn") or "").strip()
    rep_period = None if raw_rep in ("", "-", "–", "Not Disclosed", "NA") else raw_rep
    if rep_period is None:
        rep_period = _latest_month_end_str()[1]

    raw_bm = str(d.get("benchmark") or "").strip()
    bench_name = None if raw_bm in ("", "-", "–", "Not Disclosed", "NA", "N/A") else raw_bm

    rec: Dict = {
        "fund_type": fund_type,
        "external_id": f"ZFUNDS-{fund_type}-{slug[:60]}",
        "name": scheme_name,
        "amc_name": amc_name,
        "fund_manager": fund_manager,
        "launch_date": launch_dt,
        "vintage_years": vintage_years,
        "category": category,
        "strategy": strategy,
        "aum_cr": aum_cr,
        "min_investment": min_inv,
        "fee_structure": fee_structure,
        "benchmark_name": bench_name,
        "purpose_summary": (
            f"{sub_cat} managed by {amc_name}."
            if sub_cat else f"Public factsheet disclosure via ZFunds / Finalyca for {amc_name}."
        ),
        "sector_allocation_json": json.dumps(sectors_out[:15]) if sectors_out else None,
        "market_cap_json": json.dumps(mcap) if mcap else None,
        "top_holdings_json": json.dumps(top10) if top10 else None,
        "cash_position_pct": cash_pct,
        "top10_concentration_pct": top10_conc,
        "reporting_period": rep_period,
        "data_source_name": "ZFunds / Finalyca Public Disclosure",
        "data_source_url": page_url,
    }
    rec.update(ret_map)
    rec.update(bench_map)
    return rec


async def fetch_zfunds_sitemap_schemes(
    sitemap_url: str,
    fund_type: str,
    max_concurrent: int = 16,
    limit: Optional[int] = None,
) -> List[Dict]:
    """Fetch and parse live public AIF or PMS factsheet data from ZFunds XML sitemaps."""
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
    results: List[Dict] = []

    try:
        async with httpx.AsyncClient(timeout=20.0, follow_redirects=True, headers=headers) as client:
            sm_resp = await client.get(sitemap_url)
            if sm_resp.status_code != 200:
                print(f"ZFunds sitemap {sitemap_url} HTTP {sm_resp.status_code}", flush=True)
                return []
            urls = re.findall(r"<loc>(https?://[^<]+)</loc>", sm_resp.text)
            if limit:
                urls = urls[:limit]

            sem = asyncio.Semaphore(max_concurrent)

            async def _fetch_one(u: str) -> Optional[Dict]:
                async with sem:
                    try:
                        r = await client.get(u)
                        if r.status_code == 200:
                            return _parse_zfunds_next_data(r.text, u, fund_type)
                    except Exception:
                        return None
                return None

            parsed = await asyncio.gather(*(_fetch_one(u) for u in urls), return_exceptions=True)
            for item in parsed:
                if isinstance(item, dict):
                    results.append(item)
    except Exception as e:
        print(f"ZFunds {fund_type} sync notice: {e}", flush=True)

    return results


async def sync_market_funds(db: AsyncSession, include_aifs: bool = True) -> Dict[str, int]:
    """Upsert official APMI PMS, SEBI AIF registry, and live ZFunds/Finalyca AIF & PMS data."""
    apmi_task = fetch_apmi_pms_schemes()
    zf_pms_task = fetch_zfunds_sitemap_schemes(ZFUNDS_PMS_SITEMAP, "PMS", max_concurrent=16)
    zf_aif_task = fetch_zfunds_sitemap_schemes(ZFUNDS_AIF_SITEMAP, "AIF", max_concurrent=16) if include_aifs else asyncio.sleep(0, result=[])
    sebi_aif_task = fetch_sebi_aif_registry() if include_aifs else asyncio.sleep(0, result=[])

    (pms_records, reporting_label), zf_pms_records, zf_aif_records, sebi_aif_records = await asyncio.gather(
        apmi_task, zf_pms_task, zf_aif_task, sebi_aif_task
    )

    # Enrich APMI PMS rows with ZFunds Sector, Market Cap, Holdings, Cash, YTD, Manager, Launch Date
    apmi_by_key: Dict[str, Dict] = {}
    for rec in pms_records:
        k = _norm_fund_key(rec.get("name"))
        if k:
            apmi_by_key[k] = rec
        k_amc = _norm_fund_key(f"{rec.get('amc_name', '')} {rec.get('name', '')}")
        if k_amc:
            apmi_by_key[k_amc] = rec

    extra_pms_records: List[Dict] = []
    pms_enrich_docs: List[Tuple[str, str, Optional[str]]] = []
    for zrec in zf_pms_records:
        zk = _norm_fund_key(zrec.get("name"))
        match = apmi_by_key.get(zk)
        if not match and len(zk) >= 8:
            # Fuzzy substring check over normalized keys
            for ak, arec in apmi_by_key.items():
                if zk in ak or ak in zk:
                    match = arec
                    break
        if match:
            for field in (
                "fund_manager", "launch_date", "vintage_years", "fee_structure",
                "return_ytd", "sector_allocation_json", "market_cap_json",
                "top_holdings_json", "cash_position_pct", "top10_concentration_pct",
            ):
                if match.get(field) is None and zrec.get(field) is not None:
                    match[field] = zrec[field]
            # Fill any missing trailing return gaps from ZFunds without overwriting APMI numbers
            for rf in (
                "return_1m", "return_3m", "return_6m", "return_12m", "return_1y",
                "return_2y", "return_3y", "return_5y", "return_itd",
                "benchmark_1m", "benchmark_3m", "benchmark_6m", "benchmark_1y",
                "benchmark_2y", "benchmark_3y", "benchmark_5y", "benchmark_itd",
            ):
                if match.get(rf) is None and zrec.get(rf) is not None:
                    match[rf] = zrec[rf]
            if zrec.get("data_source_url"):
                pms_enrich_docs.append((match["external_id"], zrec["data_source_url"], zrec.get("reporting_period")))
        else:
            extra_pms_records.append(zrec)

    all_records = pms_records + extra_pms_records + zf_aif_records + sebi_aif_records
    if not all_records:
        return {"pms_synced": 0, "aif_synced": 0, "snapshots_created": 0}

    existing_res = await db.execute(select(MarketFund))
    existing_by_ext = {f.external_id: f for f in existing_res.scalars().all() if f.external_id}

    existing_docs_res = await db.execute(select(FundDocument.fund_id, FundDocument.source_url))
    existing_doc_keys = set(existing_docs_res.all())

    existing_snaps_res = await db.execute(select(FundSnapshotHistory.fund_id, FundSnapshotHistory.reporting_period))
    existing_snap_keys = set(existing_snaps_res.all())

    now = datetime.now(timezone.utc)
    pms_count = 0
    aif_count = 0
    snap_count = 0

    for rec in all_records:
        ext_id = rec["external_id"]
        fund = existing_by_ext.get(ext_id)
        if fund is None:
            fund = MarketFund(**rec, last_updated_at=now)
            db.add(fund)
            await db.flush()
            existing_by_ext[ext_id] = fund
        else:
            for k, v in rec.items():
                if v is not None:
                    setattr(fund, k, v)
            fund.last_updated_at = now

        if rec["fund_type"] == "PMS":
            pms_count += 1
        else:
            aif_count += 1

        # Link official regulatory / public source document if not yet attached
        src_url = rec.get("data_source_url")
        if src_url and (fund.id, src_url) not in existing_doc_keys:
            if "zfunds.in" in src_url:
                doc_type = "Monthly Factsheet Disclosure"
                doc_title = f"ZFunds / Finalyca Disclosure — {fund.name}"
            elif rec["fund_type"] == "PMS":
                doc_type = "Factsheet / IA Insight"
                doc_title = f"APMI Official Insight — {fund.name}"
            else:
                doc_type = "SEBI Registry"
                doc_title = f"SEBI AIF Registration — {fund.registration_number or fund.name}"
            db.add(FundDocument(
                fund_id=fund.id,
                doc_type=doc_type,
                title=doc_title,
                source_url=src_url,
                reporting_date=rec.get("reporting_period"),
            ))
            existing_doc_keys.add((fund.id, src_url))

        # Capture historical monthly snapshot if performance or AUM data is disclosed
        rep_period = rec.get("reporting_period") or reporting_label
        has_metrics = any(x is not None for x in (fund.aum_cr, fund.return_1m, fund.return_3m, fund.return_1y, fund.return_3y, fund.return_itd))
        if has_metrics and (fund.id, rep_period) not in existing_snap_keys:
            db.add(FundSnapshotHistory(
                fund_id=fund.id,
                reporting_period=rep_period,
                aum_cr=fund.aum_cr,
                return_1m=fund.return_1m,
                return_3m=fund.return_3m,
                return_6m=fund.return_6m,
                return_1y=fund.return_1y,
                return_3y=fund.return_3y,
                return_5y=fund.return_5y,
                return_itd=fund.return_itd,
                benchmark_1y=fund.benchmark_1y,
                benchmark_3y=fund.benchmark_3y,
                benchmark_5y=fund.benchmark_5y,
                source_name=fund.data_source_name,
            ))
            existing_snap_keys.add((fund.id, rep_period))
            snap_count += 1

    # Also attach ZFunds portfolio disclosure document links onto enriched APMI PMS funds
    for apmi_ext_id, zurl, zrep in pms_enrich_docs:
        f_obj = existing_by_ext.get(apmi_ext_id)
        if f_obj and (f_obj.id, zurl) not in existing_doc_keys:
            db.add(FundDocument(
                fund_id=f_obj.id,
                doc_type="Portfolio & Sector Factsheet",
                title=f"ZFunds / Finalyca Portfolio Breakdown — {f_obj.name}",
                source_url=zurl,
                reporting_date=zrep,
            ))
            existing_doc_keys.add((f_obj.id, zurl))

    await db.commit()
    return {"pms_synced": pms_count, "aif_synced": aif_count, "snapshots_created": snap_count}
