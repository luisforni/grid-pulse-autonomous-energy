"""Unit tests for the double-auction clearing engine."""

from uuid import uuid4

import pytest

from app.services.auction_engine import Bid, clear_auction


def make_bid(direction: str, qty: float, price: float) -> Bid:
    return Bid(agent_id=uuid4(), direction=direction, quantity_kw=qty, limit_price_eur_kwh=price)


def test_no_bids_returns_empty() -> None:
    matches, price = clear_auction([])
    assert matches == []
    assert price == 0.0


def test_only_sell_bids_no_match() -> None:
    bids = [make_bid("sell", 10.0, 0.15)]
    matches, price = clear_auction(bids)
    assert matches == []


def test_only_buy_bids_no_match() -> None:
    bids = [make_bid("buy", 10.0, 0.20)]
    matches, price = clear_auction(bids)
    assert matches == []


def test_single_match_full_fill() -> None:
    seller = make_bid("sell", 5.0, 0.10)
    buyer = make_bid("buy", 5.0, 0.20)
    matches, price = clear_auction([seller, buyer])
    assert len(matches) == 1
    assert matches[0].quantity_kw == pytest.approx(5.0)
    assert matches[0].price_eur_kwh == pytest.approx(0.15)
    assert matches[0].seller_id == seller.agent_id
    assert matches[0].buyer_id == buyer.agent_id


def test_buyer_price_below_seller_no_match() -> None:
    seller = make_bid("sell", 5.0, 0.20)
    buyer = make_bid("buy", 5.0, 0.10)
    matches, _ = clear_auction([seller, buyer])
    assert matches == []


def test_partial_fill_supply_constrained() -> None:
    seller = make_bid("sell", 3.0, 0.10)
    buyer = make_bid("buy", 10.0, 0.20)
    matches, _ = clear_auction([seller, buyer])
    assert len(matches) == 1
    assert matches[0].quantity_kw == pytest.approx(3.0)


def test_multiple_sellers_one_buyer() -> None:
    sellers = [
        make_bid("sell", 2.0, 0.08),
        make_bid("sell", 3.0, 0.12),
        make_bid("sell", 5.0, 0.18),
    ]
    buyer = make_bid("buy", 4.0, 0.15)
    matches, clearing_price = clear_auction(sellers + [buyer])
    total_filled = sum(m.quantity_kw for m in matches)
    assert total_filled == pytest.approx(4.0)
    assert clearing_price > 0.0


def test_clearing_price_is_midpoint_of_last_match() -> None:
    seller = make_bid("sell", 5.0, 0.10)
    buyer = make_bid("buy", 5.0, 0.14)
    matches, price = clear_auction([seller, buyer])
    assert price == pytest.approx(0.12)
