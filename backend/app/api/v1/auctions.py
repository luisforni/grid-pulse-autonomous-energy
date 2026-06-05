from datetime import datetime, timedelta, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.db.session import get_db
from app.models.energy import EnergyAuction, EnergyBid
from app.schemas.energy import AuctionRead, BidCreate, BidRead
from app.services.auction_engine import Bid, clear_auction
from app.services.price_oracle import PriceOracle

router = APIRouter(prefix="/auctions", tags=["auctions"])
settings = get_settings()
_oracle = PriceOracle(baseline_eur_kwh=settings.spot_price_baseline_eur_kwh)


@router.post("/", response_model=AuctionRead, status_code=status.HTTP_201_CREATED)
async def open_auction(substation_id: str, db: AsyncSession = Depends(get_db)) -> EnergyAuction:
    now = datetime.now(timezone.utc)
    auction = EnergyAuction(
        substation_id=substation_id,
        spot_price_eur_kwh=_oracle.tick(now),
        opens_at=now,
        closes_at=now + timedelta(seconds=settings.auction_interval_seconds),
    )
    db.add(auction)
    await db.flush()
    await db.refresh(auction)
    return auction


@router.post("/{auction_id}/bids", response_model=BidRead, status_code=status.HTTP_201_CREATED)
async def submit_bid(
    auction_id: UUID,
    payload: BidCreate,
    db: AsyncSession = Depends(get_db),
) -> EnergyBid:
    auction = await db.get(EnergyAuction, auction_id)
    if not auction:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Auction not found")
    if auction.status != "open":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail=f"Auction is {auction.status}"
        )
    bid = EnergyBid(auction_id=auction_id, **payload.model_dump())
    db.add(bid)
    await db.flush()
    await db.refresh(bid)
    return bid


@router.post("/{auction_id}/clear", response_model=AuctionRead)
async def clear(auction_id: UUID, db: AsyncSession = Depends(get_db)) -> EnergyAuction:
    auction = await db.get(EnergyAuction, auction_id)
    if not auction:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Auction not found")

    result = await db.execute(select(EnergyBid).where(EnergyBid.auction_id == auction_id))
    raw_bids = result.scalars().all()

    engine_bids = [
        Bid(
            agent_id=b.agent_id,
            direction=b.direction,
            quantity_kw=b.quantity_kw,
            limit_price_eur_kwh=b.limit_price_eur_kwh,
        )
        for b in raw_bids
    ]
    matches, clearing_price = clear_auction(engine_bids)

    # Update filled quantities
    filled: dict[UUID, float] = {}
    for m in matches:
        filled[m.buyer_id] = filled.get(m.buyer_id, 0.0) + m.quantity_kw
        filled[m.seller_id] = filled.get(m.seller_id, 0.0) + m.quantity_kw

    for bid in raw_bids:
        if bid.agent_id in filled:
            bid.filled_kw = filled[bid.agent_id]

    total_sell = sum(b.quantity_kw for b in raw_bids if b.direction == "sell")
    total_buy = sum(b.quantity_kw for b in raw_bids if b.direction == "buy")
    cleared_vol = sum(m.quantity_kw for m in matches)

    auction.status = "matched" if matches else "expired"
    auction.cleared_volume_kw = cleared_vol
    auction.cleared_price_eur_kwh = clearing_price if matches else None
    auction.total_supply_kw = total_sell
    auction.total_demand_kw = total_buy

    await db.flush()
    await db.refresh(auction)
    return auction


@router.get("/{auction_id}", response_model=AuctionRead)
async def get_auction(auction_id: UUID, db: AsyncSession = Depends(get_db)) -> EnergyAuction:
    auction = await db.get(EnergyAuction, auction_id)
    if not auction:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Auction not found")
    return auction
