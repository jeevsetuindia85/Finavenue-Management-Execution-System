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


async def sync_market_funds(db: AsyncSession, include_aifs: bool = True) -> Dict[str, int]:
    """Upsert official APMI PMS schemes and SEBI AIF registry records and save historical snapshots."""
    pms_records, reporting_label = await fetch_apmi_pms_schemes()
    aif_records = await fetch_sebi_aif_registry() if include_aifs else []

    all_records = pms_records + aif_records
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

        # Link official regulatory source document if not yet attached
        src_url = rec.get("data_source_url")
        if src_url and (fund.id, src_url) not in existing_doc_keys:
            doc_type = "Factsheet / IA Insight" if rec["fund_type"] == "PMS" else "SEBI Registry"
            doc_title = f"APMI Official Insight — {fund.name}" if rec["fund_type"] == "PMS" else f"SEBI AIF Registration — {fund.registration_number or fund.name}"
            db.add(FundDocument(
                fund_id=fund.id,
                doc_type=doc_type,
                title=doc_title,
                source_url=src_url,
                reporting_date=rec.get("reporting_period"),
            ))
            existing_doc_keys.add((fund.id, src_url))

        # Capture historical monthly snapshot if not already recorded for this reporting_period
        rep_period = rec.get("reporting_period") or reporting_label
        if rec["fund_type"] == "PMS" and (fund.id, rep_period) not in existing_snap_keys:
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

    await db.commit()
    return {"pms_synced": pms_count, "aif_synced": aif_count, "snapshots_created": snap_count}
