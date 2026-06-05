from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.db.session import get_db
from app.models.energy import EnergyReading, GridAgent
from app.schemas.energy import GridMetrics
from app.services.price_oracle import PriceOracle

router = APIRouter(prefix="/metrics", tags=["metrics"])
settings = get_settings()
_oracle = PriceOracle(baseline_eur_kwh=settings.spot_price_baseline_eur_kwh)


@router.get("/{substation_id}", response_model=GridMetrics)
async def get_substation_metrics(
    substation_id: str,
    db: AsyncSession = Depends(get_db),
) -> GridMetrics:
    # Aggregate latest readings per agent in this substation
    agents_result = await db.execute(
        select(GridAgent.id).where(GridAgent.substation_id == substation_id)
    )
    agent_ids = [r[0] for r in agents_result.fetchall()]

    if not agent_ids:
        now = datetime.now(timezone.utc)
        return GridMetrics(
            substation_id=substation_id,
            timestamp=now,
            avg_frequency_hz=50.0,
            avg_voltage_v=230.0,
            total_generation_kw=0.0,
            total_consumption_kw=0.0,
            spot_price_eur_kwh=_oracle.tick(now),
            grid_stability_score=1.0,
        )

    agg = await db.execute(
        select(
            func.avg(EnergyReading.frequency_hz).label("avg_freq"),
            func.avg(EnergyReading.voltage_v).label("avg_volt"),
            func.sum(EnergyReading.power_kw).label("total_power"),
        ).where(EnergyReading.agent_id.in_(agent_ids))
    )
    row = agg.fetchone()
    avg_freq = float(row.avg_freq or 50.0)
    avg_volt = float(row.avg_volt or 230.0)
    total_power = float(row.total_power or 0.0)

    # Stability score based on frequency deviation
    freq_deviation = abs(avg_freq - 50.0) / 0.8  # 0.8 Hz = critical band
    stability = max(0.0, 1.0 - min(freq_deviation, 1.0))

    now = datetime.now(timezone.utc)
    return GridMetrics(
        substation_id=substation_id,
        timestamp=now,
        avg_frequency_hz=avg_freq,
        avg_voltage_v=avg_volt,
        total_generation_kw=max(total_power, 0.0),
        total_consumption_kw=max(-total_power, 0.0),
        spot_price_eur_kwh=_oracle.tick(now),
        grid_stability_score=round(stability, 4),
    )
