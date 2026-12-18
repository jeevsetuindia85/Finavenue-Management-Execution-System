from datetime import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel


class FundDocumentOut(BaseModel):
    id: str
    fund_id: str
    doc_type: str
    title: str
    file_name: Optional[str] = None
    file_url: Optional[str] = None
    source_url: Optional[str] = None
    reporting_date: Optional[str] = None
    uploaded_by: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True


class FundSnapshotHistoryOut(BaseModel):
    id: str
    fund_id: str
    reporting_period: str
    aum_cr: Optional[float] = None
    return_1m: Optional[float] = None
    return_3m: Optional[float] = None
    return_6m: Optional[float] = None
    return_1y: Optional[float] = None
    return_3y: Optional[float] = None
    return_5y: Optional[float] = None
    return_itd: Optional[float] = None
    benchmark_1y: Optional[float] = None
    benchmark_3y: Optional[float] = None
    benchmark_5y: Optional[float] = None
    source_name: Optional[str] = None
    captured_at: datetime

    class Config:
        from_attributes = True


class MarketFundOut(BaseModel):
    id: str
    fund_type: str
    external_id: Optional[str] = None
    name: str
    amc_name: str
    fund_manager: Optional[str] = None
    launch_date: Optional[str] = None
    vintage_years: Optional[float] = None
    category: str
    strategy: Optional[str] = None
    aum_cr: Optional[float] = None
    min_investment: Optional[str] = None
    fee_structure: Optional[str] = None
    benchmark_name: Optional[str] = None
    purpose_summary: Optional[str] = None
    registration_number: Optional[str] = None

    return_1m: Optional[float] = None
    return_3m: Optional[float] = None
    return_6m: Optional[float] = None
    return_12m: Optional[float] = None
    return_ytd: Optional[float] = None
    return_1y: Optional[float] = None
    return_2y: Optional[float] = None
    return_3y: Optional[float] = None
    return_4y: Optional[float] = None
    return_5y: Optional[float] = None
    return_itd: Optional[float] = None

    post_tax_1y: Optional[float] = None
    post_tax_3y: Optional[float] = None
    post_tax_5y: Optional[float] = None
    post_tax_itd: Optional[float] = None

    benchmark_1m: Optional[float] = None
    benchmark_3m: Optional[float] = None
    benchmark_6m: Optional[float] = None
    benchmark_1y: Optional[float] = None
    benchmark_2y: Optional[float] = None
    benchmark_3y: Optional[float] = None
    benchmark_4y: Optional[float] = None
    benchmark_5y: Optional[float] = None
    benchmark_itd: Optional[float] = None

    sector_allocation_json: Optional[str] = None
    market_cap_json: Optional[str] = None
    top_holdings_json: Optional[str] = None
    cash_position_pct: Optional[float] = None
    top10_concentration_pct: Optional[float] = None
    turnover_ratio_1y: Optional[str] = None

    reporting_period: Optional[str] = None
    data_source_name: Optional[str] = None
    data_source_url: Optional[str] = None
    details_enriched: int = 0
    last_updated_at: datetime

    class Config:
        from_attributes = True


class MarketFundDetailOut(MarketFundOut):
    documents: List[FundDocumentOut] = []
    history_snapshots: List[FundSnapshotHistoryOut] = []


class MarketFundCreate(BaseModel):
    fund_type: str = "AIF"
    name: str
    amc_name: str
    fund_manager: Optional[str] = None
    launch_date: Optional[str] = None
    vintage_years: Optional[float] = None
    category: str = "CAT II AIF"
    strategy: Optional[str] = None
    aum_cr: Optional[float] = None
    min_investment: Optional[str] = None
    fee_structure: Optional[str] = None
    benchmark_name: Optional[str] = None
    purpose_summary: Optional[str] = None
    registration_number: Optional[str] = None
    reporting_period: Optional[str] = None
    data_source_name: Optional[str] = "Manual Entry"
    data_source_url: Optional[str] = None


class MarketFundListResponse(BaseModel):
    items: List[MarketFundOut]
    total: int
    pms_count: int
    aif_count: int
    last_sync_at: Optional[datetime] = None
    latest_reporting_period: Optional[str] = None
