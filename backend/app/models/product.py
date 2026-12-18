import uuid
from datetime import datetime, date, timezone
from sqlalchemy import String, Text, Date, DateTime, ForeignKey, Integer, Float
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.core.database import Base

class Product(Base):
    __tablename__ = "products"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    category: Mapped[str] = mapped_column(String(50), nullable=False)  # PMS / CAT_II_AIF / CAT_III_AIF / Other
    product_owner_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("users.id"), nullable=True)
    target_launch_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    actual_launch_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(String(40), default="concept")  # concept / research / development / compliance / ready / launched
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    milestones = relationship("ProductMilestone", back_populates="product", cascade="all, delete-orphan")

class ProductMilestone(Base):
    __tablename__ = "product_milestones"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    product_id: Mapped[str] = mapped_column(String(36), ForeignKey("products.id"), nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    target_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    actual_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="pending")
    owner_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("users.id"), nullable=True)
    evidence: Mapped[str | None] = mapped_column(Text, nullable=True)
    completion_percentage: Mapped[float] = mapped_column(Float, default=0.0)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    product = relationship("Product", back_populates="milestones")


class MarketFund(Base):
    """Comprehensive database of SEBI-registered India AIFs and PMS Investment Approaches."""
    __tablename__ = "market_funds"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    fund_type: Mapped[str] = mapped_column(String(20), nullable=False, index=True)  # "PMS" | "AIF"
    external_id: Mapped[str | None] = mapped_column(String(120), unique=True, index=True, nullable=True)  # APMI IAID or SEBI Reg No.
    name: Mapped[str] = mapped_column(String(300), nullable=False, index=True)
    amc_name: Mapped[str] = mapped_column(String(300), nullable=False, index=True)
    fund_manager: Mapped[str | None] = mapped_column(String(200), nullable=True)
    launch_date: Mapped[str | None] = mapped_column(String(80), nullable=True)
    vintage_years: Mapped[float | None] = mapped_column(Float, nullable=True)
    category: Mapped[str] = mapped_column(String(80), nullable=False, index=True)  # CAT I AIF / CAT II AIF / CAT III AIF / Discretionary PMS / Non-Discretionary PMS
    strategy: Mapped[str | None] = mapped_column(String(120), nullable=True, index=True)  # Equity / Debt / Hybrid / Multi Asset / VC / PE / Hedge
    aum_cr: Mapped[float | None] = mapped_column(Float, nullable=True)
    min_investment: Mapped[str | None] = mapped_column(String(100), nullable=True)
    fee_structure: Mapped[str | None] = mapped_column(Text, nullable=True)
    benchmark_name: Mapped[str | None] = mapped_column(String(180), nullable=True)
    purpose_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    registration_number: Mapped[str | None] = mapped_column(String(120), nullable=True)

    # Pre-tax Performance (%)
    return_1m: Mapped[float | None] = mapped_column(Float, nullable=True)
    return_3m: Mapped[float | None] = mapped_column(Float, nullable=True)
    return_6m: Mapped[float | None] = mapped_column(Float, nullable=True)
    return_12m: Mapped[float | None] = mapped_column(Float, nullable=True)
    return_ytd: Mapped[float | None] = mapped_column(Float, nullable=True)
    return_1y: Mapped[float | None] = mapped_column(Float, nullable=True)
    return_2y: Mapped[float | None] = mapped_column(Float, nullable=True)
    return_3y: Mapped[float | None] = mapped_column(Float, nullable=True)
    return_4y: Mapped[float | None] = mapped_column(Float, nullable=True)
    return_5y: Mapped[float | None] = mapped_column(Float, nullable=True)
    return_itd: Mapped[float | None] = mapped_column(Float, nullable=True)

    # Post-tax Performance (%) when disclosed
    post_tax_1y: Mapped[float | None] = mapped_column(Float, nullable=True)
    post_tax_3y: Mapped[float | None] = mapped_column(Float, nullable=True)
    post_tax_5y: Mapped[float | None] = mapped_column(Float, nullable=True)
    post_tax_itd: Mapped[float | None] = mapped_column(Float, nullable=True)

    # Benchmark TRI Comparison (%)
    benchmark_1m: Mapped[float | None] = mapped_column(Float, nullable=True)
    benchmark_3m: Mapped[float | None] = mapped_column(Float, nullable=True)
    benchmark_6m: Mapped[float | None] = mapped_column(Float, nullable=True)
    benchmark_1y: Mapped[float | None] = mapped_column(Float, nullable=True)
    benchmark_2y: Mapped[float | None] = mapped_column(Float, nullable=True)
    benchmark_3y: Mapped[float | None] = mapped_column(Float, nullable=True)
    benchmark_4y: Mapped[float | None] = mapped_column(Float, nullable=True)
    benchmark_5y: Mapped[float | None] = mapped_column(Float, nullable=True)
    benchmark_itd: Mapped[float | None] = mapped_column(Float, nullable=True)

    # Portfolio Composition & Classifications (JSON strings; null/empty means Undisclosed)
    sector_allocation_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    market_cap_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    top_holdings_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    cash_position_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    top10_concentration_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    turnover_ratio_1y: Mapped[str | None] = mapped_column(String(40), nullable=True)

    # Provenance & Monthly Update Tracking
    reporting_period: Mapped[str | None] = mapped_column(String(60), nullable=True)
    data_source_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    data_source_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    details_enriched: Mapped[int] = mapped_column(Integer, default=0)
    last_updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    documents = relationship("FundDocument", back_populates="fund", cascade="all, delete-orphan")
    history_snapshots = relationship("FundSnapshotHistory", back_populates="fund", cascade="all, delete-orphan")


class FundDocument(Base):
    __tablename__ = "fund_documents"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    fund_id: Mapped[str] = mapped_column(String(36), ForeignKey("market_funds.id", ondelete="CASCADE"), nullable=False, index=True)
    doc_type: Mapped[str] = mapped_column(String(60), nullable=False)  # PPM / Factsheet / Portfolio Disclosure / APMI Insight / SEBI Registry / Other
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    file_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    file_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    source_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    reporting_date: Mapped[str | None] = mapped_column(String(60), nullable=True)
    uploaded_by: Mapped[str | None] = mapped_column(String(36), ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    fund = relationship("MarketFund", back_populates="documents")


class FundSnapshotHistory(Base):
    __tablename__ = "fund_snapshot_history"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    fund_id: Mapped[str] = mapped_column(String(36), ForeignKey("market_funds.id", ondelete="CASCADE"), nullable=False, index=True)
    reporting_period: Mapped[str] = mapped_column(String(60), nullable=False)
    aum_cr: Mapped[float | None] = mapped_column(Float, nullable=True)
    return_1m: Mapped[float | None] = mapped_column(Float, nullable=True)
    return_3m: Mapped[float | None] = mapped_column(Float, nullable=True)
    return_6m: Mapped[float | None] = mapped_column(Float, nullable=True)
    return_1y: Mapped[float | None] = mapped_column(Float, nullable=True)
    return_3y: Mapped[float | None] = mapped_column(Float, nullable=True)
    return_5y: Mapped[float | None] = mapped_column(Float, nullable=True)
    return_itd: Mapped[float | None] = mapped_column(Float, nullable=True)
    benchmark_1y: Mapped[float | None] = mapped_column(Float, nullable=True)
    benchmark_3y: Mapped[float | None] = mapped_column(Float, nullable=True)
    benchmark_5y: Mapped[float | None] = mapped_column(Float, nullable=True)
    sector_allocation_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    market_cap_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    top_holdings_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    source_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    captured_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    fund = relationship("MarketFund", back_populates="history_snapshots")
