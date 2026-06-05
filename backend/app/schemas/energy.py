from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class AgentBase(BaseModel):
    agent_type: str
    substation_id: str
    capacity_kw: float = Field(gt=0)
    location_lat: float | None = None
    location_lon: float | None = None


class AgentCreate(AgentBase):
    pass


class AgentRead(AgentBase):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    status: str
    created_at: datetime
    updated_at: datetime


class BidCreate(BaseModel):
    agent_id: UUID
    direction: str = Field(pattern="^(buy|sell)$")
    quantity_kw: float = Field(gt=0)
    limit_price_eur_kwh: float = Field(gt=0)


class BidRead(BidCreate):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    auction_id: UUID
    filled_kw: float
    created_at: datetime


class AuctionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    substation_id: str
    status: str
    spot_price_eur_kwh: float
    total_supply_kw: float
    total_demand_kw: float
    cleared_volume_kw: float
    cleared_price_eur_kwh: float | None
    opens_at: datetime
    closes_at: datetime


class EnergyReadingCreate(BaseModel):
    agent_id: UUID
    timestamp: datetime
    power_kw: float
    voltage_v: float | None = None
    frequency_hz: float | None = None
    soc_pct: float | None = None


class EnergyReadingRead(EnergyReadingCreate):
    model_config = ConfigDict(from_attributes=True)

    id: UUID


class GridMetrics(BaseModel):
    substation_id: str
    timestamp: datetime
    avg_frequency_hz: float
    avg_voltage_v: float
    total_generation_kw: float
    total_consumption_kw: float
    spot_price_eur_kwh: float
    grid_stability_score: float = Field(ge=0.0, le=1.0)


class AgentDecision(BaseModel):
    agent_id: UUID
    agent_type: str
    action: str
    quantity_kw: float
    price_eur_kwh: float
    reasoning: str
    confidence: float = Field(ge=0.0, le=1.0)
