"""
Double-auction clearing engine.

Matches buy bids against sell bids using a uniform-price auction:
  1. Sort sell bids ascending by limit_price (cheapest first).
  2. Sort buy bids descending by limit_price (highest willingness-to-pay first).
  3. Walk both lists, matching until supply runs out or no buy bid >= sell bid.
  4. Clearing price = midpoint of last matched pair.
"""

from dataclasses import dataclass
from uuid import UUID


@dataclass
class Bid:
    agent_id: UUID
    direction: str  # "buy" | "sell"
    quantity_kw: float
    limit_price_eur_kwh: float


@dataclass
class Match:
    buyer_id: UUID
    seller_id: UUID
    quantity_kw: float
    price_eur_kwh: float


def clear_auction(bids: list[Bid]) -> tuple[list[Match], float]:
    """
    Returns (matches, clearing_price).
    clearing_price is 0.0 if no matches were made.
    """
    sells = sorted(
        [b for b in bids if b.direction == "sell"],
        key=lambda b: b.limit_price_eur_kwh,
    )
    buys = sorted(
        [b for b in bids if b.direction == "buy"],
        key=lambda b: b.limit_price_eur_kwh,
        reverse=True,
    )

    matches: list[Match] = []
    clearing_price = 0.0
    si = bi = 0
    sell_rem = sells[si].quantity_kw if sells else 0.0
    buy_rem = buys[bi].quantity_kw if buys else 0.0

    while si < len(sells) and bi < len(buys):
        sell = sells[si]
        buy = buys[bi]

        if buy.limit_price_eur_kwh < sell.limit_price_eur_kwh:
            break  # No more profitable matches

        traded_kw = min(sell_rem, buy_rem)
        price = (sell.limit_price_eur_kwh + buy.limit_price_eur_kwh) / 2.0

        matches.append(
            Match(
                buyer_id=buy.agent_id,
                seller_id=sell.agent_id,
                quantity_kw=traded_kw,
                price_eur_kwh=price,
            )
        )
        clearing_price = price

        sell_rem -= traded_kw
        buy_rem -= traded_kw

        if sell_rem <= 1e-6:
            si += 1
            sell_rem = sells[si].quantity_kw if si < len(sells) else 0.0
        if buy_rem <= 1e-6:
            bi += 1
            buy_rem = buys[bi].quantity_kw if bi < len(buys) else 0.0

    return matches, clearing_price
