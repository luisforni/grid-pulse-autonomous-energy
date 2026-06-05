"""
Spot-price oracle: generates realistic intraday electricity price forecasts
using a mean-reverting Ornstein–Uhlenbeck process + daily demand curve.
"""

import math
import random
from datetime import datetime, timezone


def _demand_factor(dt: datetime) -> float:
    """Sinusoidal demand curve peaking at 08:00 and 20:00."""
    hour = dt.hour + dt.minute / 60.0
    morning = math.exp(-((hour - 8.0) ** 2) / 8.0)
    evening = math.exp(-((hour - 20.0) ** 2) / 8.0)
    return 0.6 + 0.4 * max(morning, evening)


class PriceOracle:
    def __init__(
        self,
        baseline_eur_kwh: float = 0.12,
        mean_reversion_speed: float = 0.3,
        volatility: float = 0.02,
    ) -> None:
        self._baseline = baseline_eur_kwh
        self._theta = mean_reversion_speed
        self._sigma = volatility
        self._price = baseline_eur_kwh

    def tick(self, dt: datetime | None = None) -> float:
        """Advance one time-step and return the new spot price."""
        if dt is None:
            dt = datetime.now(timezone.utc)
        demand_factor = _demand_factor(dt)
        mean = self._baseline * demand_factor
        # Ornstein–Uhlenbeck update
        noise = random.gauss(0, self._sigma)
        self._price += self._theta * (mean - self._price) + noise
        self._price = max(0.005, self._price)  # floor at 0.5 ct/kWh
        return round(self._price, 5)

    def forecast(self, steps: int = 10, dt: datetime | None = None) -> list[float]:
        """Non-destructive look-ahead using a copy of current price."""
        if dt is None:
            dt = datetime.now(timezone.utc)
        price = self._price
        result = []
        for i in range(steps):
            demand_factor = _demand_factor(
                dt.replace(minute=(dt.minute + i) % 60, hour=(dt.hour + (dt.minute + i) // 60) % 24)
            )
            mean = self._baseline * demand_factor
            price += self._theta * (mean - price) + random.gauss(0, self._sigma)
            price = max(0.005, price)
            result.append(round(price, 5))
        return result
