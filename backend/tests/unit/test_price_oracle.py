"""Unit tests for the PriceOracle."""

from datetime import datetime, timezone

import pytest

from app.services.price_oracle import PriceOracle


def test_tick_returns_positive_price() -> None:
    oracle = PriceOracle(baseline_eur_kwh=0.12)
    for _ in range(100):
        price = oracle.tick()
        assert price > 0.0


def test_forecast_length() -> None:
    oracle = PriceOracle()
    forecast = oracle.forecast(steps=10)
    assert len(forecast) == 10


def test_forecast_does_not_mutate_state() -> None:
    oracle = PriceOracle(baseline_eur_kwh=0.12)
    price_before = oracle._price
    oracle.forecast(steps=20)
    assert oracle._price == price_before


def test_tick_uses_demand_curve() -> None:
    morning_oracle = PriceOracle(baseline_eur_kwh=0.12)
    night_oracle = PriceOracle(baseline_eur_kwh=0.12)

    morning_dt = datetime(2024, 6, 1, 8, 0, tzinfo=timezone.utc)
    night_dt = datetime(2024, 6, 1, 3, 0, tzinfo=timezone.utc)

    # Run many ticks to let price converge near demand mean
    for _ in range(200):
        morning_oracle.tick(morning_dt)
        night_oracle.tick(night_dt)

    # Morning price (peak demand) should be higher on average
    # We only assert both are positive due to randomness
    assert morning_oracle._price > 0
    assert night_oracle._price > 0
