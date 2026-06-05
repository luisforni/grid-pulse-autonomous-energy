from datetime import datetime
from enum import Enum
from uuid import UUID, uuid4

from sqlalchemy import DateTime, Float, ForeignKey, Index, String, func
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class AgentType(str, Enum):
    PROSUMER = "prosumer"
    CONSUMER = "consumer"
    STORAGE = "storage"
    STABILIZER = "stabilizer"


class AgentStatus(str, Enum):
    ACTIVE = "active"
    IDLE = "idle"
    OFFLINE = "offline"


class AuctionStatus(str, Enum):
    OPEN = "open"
    MATCHED = "matched"
    EXPIRED = "expired"
    CANCELLED = "cancelled"


class GridAgent(Base):
    __tablename__ = "grid_agents"

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    agent_type: Mapped[AgentType] = mapped_column(String(20), nullable=False)
    status: Mapped[AgentStatus] = mapped_column(String(20), default=AgentStatus.IDLE)
    substation_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    location_lat: Mapped[float | None] = mapped_column(Float, nullable=True)
    location_lon: Mapped[float | None] = mapped_column(Float, nullable=True)
    capacity_kw: Mapped[float] = mapped_column(Float, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    bids = relationship("EnergyBid", back_populates="agent", cascade="all, delete-orphan")
    readings = relationship("EnergyReading", back_populates="agent", cascade="all, delete-orphan")

    __table_args__ = (Index("ix_grid_agents_type_status", "agent_type", "status"),)


class EnergyAuction(Base):
    """Single auction round — runs every `auction_interval_seconds`."""

    __tablename__ = "energy_auctions"

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    substation_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    status: Mapped[AuctionStatus] = mapped_column(String(20), default=AuctionStatus.OPEN)
    spot_price_eur_kwh: Mapped[float] = mapped_column(Float, nullable=False)
    total_supply_kw: Mapped[float] = mapped_column(Float, default=0.0)
    total_demand_kw: Mapped[float] = mapped_column(Float, default=0.0)
    cleared_volume_kw: Mapped[float] = mapped_column(Float, default=0.0)
    cleared_price_eur_kwh: Mapped[float | None] = mapped_column(Float, nullable=True)
    opens_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    closes_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    bids = relationship("EnergyBid", back_populates="auction", cascade="all, delete-orphan")

    __table_args__ = (
        Index("ix_energy_auctions_substation_opens", "substation_id", "opens_at"),
    )


class EnergyBid(Base):
    """Buy or sell bid placed by an agent in an auction."""

    __tablename__ = "energy_bids"

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    auction_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("energy_auctions.id"), nullable=False
    )
    agent_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("grid_agents.id"), nullable=False
    )
    direction: Mapped[str] = mapped_column(String(4), nullable=False)  # "buy" | "sell"
    quantity_kw: Mapped[float] = mapped_column(Float, nullable=False)
    limit_price_eur_kwh: Mapped[float] = mapped_column(Float, nullable=False)
    filled_kw: Mapped[float] = mapped_column(Float, default=0.0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    auction = relationship("EnergyAuction", back_populates="bids")
    agent = relationship("GridAgent", back_populates="bids")

    __table_args__ = (Index("ix_energy_bids_auction_direction", "auction_id", "direction"),)


class EnergyReading(Base):
    """Time-series telemetry from a grid agent (TimescaleDB hypertable)."""

    __tablename__ = "energy_readings"

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    agent_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("grid_agents.id"), nullable=False
    )
    timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, index=True
    )
    power_kw: Mapped[float] = mapped_column(Float, nullable=False)
    voltage_v: Mapped[float | None] = mapped_column(Float, nullable=True)
    frequency_hz: Mapped[float | None] = mapped_column(Float, nullable=True)
    soc_pct: Mapped[float | None] = mapped_column(Float, nullable=True)  # state-of-charge (storage)

    agent = relationship("GridAgent", back_populates="readings")

    __table_args__ = (Index("ix_energy_readings_agent_ts", "agent_id", "timestamp"),)
