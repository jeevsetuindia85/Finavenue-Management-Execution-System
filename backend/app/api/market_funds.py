import os
import re
import uuid
from datetime import datetime, timezone
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile, File, Form
from sqlalchemy import select, and_, or_, func, desc
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import settings
from app.core.database import get_db
from app.core.security import get_current_user
from app.models.user import User
from app.models.product import MarketFund, FundDocument, FundSnapshotHistory
from app.schemas.market_fund import (
    MarketFundOut,
    MarketFundDetailOut,
    MarketFundCreate,
    MarketFundListResponse,
    FundDocumentOut,
)
from app.services.fund_sync_service import (
    sync_market_funds,
    enrich_pms_from_ia_insight,
    extract_fund_metrics_from_pdf,
)

router = APIRouter(prefix="/market-funds", tags=["India AIF & PMS Research Database"])

SORT_COLUMN_MAP = {
    "1m": MarketFund.return_1m,
    "3m": MarketFund.return_3m,
    "6m": MarketFund.return_6m,
    "12m": MarketFund.return_12m,
    "ytd": MarketFund.return_ytd,
    "1y": MarketFund.return_1y,
    "2y": MarketFund.return_2y,
    "3y": MarketFund.return_3y,
    "4y": MarketFund.return_4y,
    "5y": MarketFund.return_5y,
    "itd": MarketFund.return_itd,
    "aum": MarketFund.aum_cr,
    "vintage": MarketFund.vintage_years,
}


@router.get("/", response_model=MarketFundListResponse)
async def list_market_funds(
    fund_type: Optional[str] = None,
    category: Optional[str] = None,
    strategy: Optional[str] = None,
    min_aum: Optional[float] = None,
    max_aum: Optional[float] = None,
    min_vintage: Optional[float] = None,
    sort_period: str = Query("1y"),
    search: Optional[str] = None,
    limit: int = Query(150, ge=1, le=3000),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    filters = []
    if fund_type:
        filters.append(MarketFund.fund_type == fund_type.upper())
    if category:
        filters.append(MarketFund.category == category)
    if strategy:
        filters.append(MarketFund.strategy.ilike(f"%{strategy}%"))
    if min_aum is not None:
        filters.append(MarketFund.aum_cr >= min_aum)
    if max_aum is not None:
        filters.append(MarketFund.aum_cr <= max_aum)
    if min_vintage is not None:
        filters.append(MarketFund.vintage_years >= min_vintage)
    if search and search.strip():
        q = f"%{search.strip()}%"
        filters.append(
            or_(
                MarketFund.name.ilike(q),
                MarketFund.amc_name.ilike(q),
                MarketFund.fund_manager.ilike(q),
                MarketFund.registration_number.ilike(q),
                MarketFund.benchmark_name.ilike(q),
            )
        )

    base_q = select(MarketFund)
    count_q = select(func.count(MarketFund.id))
    if filters:
        base_q = base_q.where(and_(*filters))
        count_q = count_q.where(and_(*filters))

    total = (await db.execute(count_q)).scalar() or 0

    sort_col = SORT_COLUMN_MAP.get(sort_period.lower(), MarketFund.return_1y)
    ordered_q = (
        base_q.order_by(sort_col.desc().nulls_last(), MarketFund.aum_cr.desc().nulls_last(), MarketFund.name.asc())
        .offset(offset)
        .limit(limit)
    )
    items = (await db.execute(ordered_q)).scalars().all()

    pms_count = (await db.execute(select(func.count(MarketFund.id)).where(MarketFund.fund_type == "PMS"))).scalar() or 0
    aif_count = (await db.execute(select(func.count(MarketFund.id)).where(MarketFund.fund_type == "AIF"))).scalar() or 0
    latest_row = (
        await db.execute(
            select(MarketFund.last_updated_at, MarketFund.reporting_period)
            .order_by(MarketFund.last_updated_at.desc())
            .limit(1)
        )
    ).first()

    return MarketFundListResponse(
        items=items,
        total=total,
        pms_count=pms_count,
        aif_count=aif_count,
        last_sync_at=latest_row[0] if latest_row else None,
        latest_reporting_period=latest_row[1] if latest_row else None,
    )


@router.get("/compare/batch", response_model=List[MarketFundOut])
async def compare_market_funds(
    ids: str = Query(..., description="Comma-separated fund IDs"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    id_list = [x.strip() for x in ids.split(",") if x.strip()][:5]
    if not id_list:
        return []
    res = await db.execute(select(MarketFund).where(MarketFund.id.in_(id_list)))
    return res.scalars().all()


@router.post("/sync")
async def trigger_market_funds_sync(
    include_aifs: bool = True,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Fetch latest verified PMS performance from APMI India and registered AIFs from SEBI."""
    result = await sync_market_funds(db, include_aifs=include_aifs)
    return {
        "message": "Monthly regulatory sync completed successfully.",
        **result,
        "synced_at": datetime.now(timezone.utc).isoformat(),
    }


@router.post("/", response_model=MarketFundOut, status_code=201)
async def create_market_fund(
    fund_in: MarketFundCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    fund = MarketFund(**fund_in.model_dump())
    db.add(fund)
    await db.commit()
    await db.refresh(fund)
    return fund


@router.get("/{fund_id}", response_model=MarketFundDetailOut)
async def get_market_fund_detail(
    fund_id: str,
    enrich: bool = True,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    res = await db.execute(
        select(MarketFund)
        .options(selectinload(MarketFund.documents), selectinload(MarketFund.history_snapshots))
        .where(MarketFund.id == fund_id)
    )
    fund = res.scalar_one_or_none()
    if not fund:
        raise HTTPException(status_code=404, detail="Fund not found")

    if enrich and fund.fund_type == "PMS" and not fund.details_enriched:
        updated = await enrich_pms_from_ia_insight(fund)
        if updated:
            await db.commit()
            res = await db.execute(
                select(MarketFund)
                .options(selectinload(MarketFund.documents), selectinload(MarketFund.history_snapshots))
                .where(MarketFund.id == fund_id)
            )
            fund = res.scalar_one()

    return fund


@router.post("/{fund_id}/documents", response_model=FundDocumentOut, status_code=201)
async def upload_fund_document(
    fund_id: str,
    file: UploadFile = File(...),
    doc_type: str = Form("Factsheet"),
    title: Optional[str] = Form(None),
    reporting_date: Optional[str] = Form(None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Upload official PPM, Factsheet, Portfolio Disclosure, or Document to any AIF/PMS profile and auto-parse metrics."""
    res = await db.execute(select(MarketFund).where(MarketFund.id == fund_id))
    fund = res.scalar_one_or_none()
    if not fund:
        raise HTTPException(status_code=404, detail="Fund not found")

    orig_name = file.filename or "official_document.pdf"
    content = await file.read()
    max_bytes = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
    if len(content) > max_bytes:
        raise HTTPException(status_code=400, detail=f"File exceeds {settings.MAX_UPLOAD_SIZE_MB}MB limit.")

    safe_name = re.sub(r"[^A-Za-z0-9._\-]", "_", os.path.basename(orig_name))
    stored_name = f"{uuid.uuid4()}_{safe_name}"
    docs_dir = os.path.join(settings.UPLOAD_DIR, "fund_docs")
    os.makedirs(docs_dir, exist_ok=True)
    with open(os.path.join(docs_dir, stored_name), "wb") as f:
        f.write(content)

    file_url = f"/uploads/fund_docs/{stored_name}"

    doc = FundDocument(
        fund_id=fund.id,
        doc_type=doc_type,
        title=(title or "").strip() or f"{doc_type} — {orig_name}",
        file_name=orig_name,
        file_url=file_url,
        reporting_date=reporting_date or datetime.now(timezone.utc).strftime("%b-%Y"),
        uploaded_by=current_user.id,
    )
    db.add(doc)

    # Extract any disclosed figures from uploaded PDF (never fabricating missing values)
    parsed = extract_fund_metrics_from_pdf(content, orig_name)
    if parsed:
        for k, v in parsed.items():
            if v is not None:
                setattr(fund, k, v)
        fund.data_source_name = f"Official Uploaded {doc_type}"
        fund.reporting_period = reporting_date or fund.reporting_period or datetime.now(timezone.utc).strftime("%b-%Y")
        fund.last_updated_at = datetime.now(timezone.utc)

        db.add(FundSnapshotHistory(
            fund_id=fund.id,
            reporting_period=fund.reporting_period,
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
            sector_allocation_json=fund.sector_allocation_json,
            market_cap_json=fund.market_cap_json,
            top_holdings_json=fund.top_holdings_json,
            source_name=f"Uploaded {doc_type} ({orig_name})",
        ))

    await db.commit()
    await db.refresh(doc)
    return doc
