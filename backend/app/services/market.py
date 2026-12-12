from datetime import datetime, timedelta, timezone
import os

import httpx
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.entities import MarketPrice
from app.schemas.phase4 import MarketOverviewOut, MarketPriceEntryOut

AGMARKNET_RESOURCE_URL = "https://api.data.gov.in/resource/9ef84268-d588-465a-a308-a864a43d0070"

MOCK_BASE_PRICES = {
    "Rice": 2350.0,
    "Tomato": 1850.0,
    "Groundnut": 5900.0,
}


def get_market_prices(db: Session, commodity: str = "Tomato") -> MarketOverviewOut:
    """Return daily market prices with Agmarknet fallback to mock data and Estimate ranges (F11, G6)."""
    norm = commodity.strip().capitalize()
    rows = (
        db.query(MarketPrice)
        .filter(MarketPrice.commodity == norm)
        .order_by(MarketPrice.price_date.asc())
        .all()
    )

    if not rows:
        api_key = (settings.agmarknet_api_key or os.getenv("AGMARKNET_API_KEY", "")).strip()
        live_loaded = False
        if api_key and not api_key.startswith("/resource"):
            try:
                resp = httpx.get(
                    AGMARKNET_RESOURCE_URL,
                    params={
                        "api-key": api_key,
                        "format": "json",
                        "limit": 10,
                        "filters[commodity]": norm,
                    },
                    timeout=5.0,
                )
                if resp.status_code == 200:
                    records = resp.json().get("records") or []
                    for rec in records[:5]:
                        modal = float(rec.get("modal_price") or 0)
                        if modal <= 0:
                            continue
                        raw_date = str(rec.get("arrival_date") or "")
                        try:
                            d_str = datetime.strptime(raw_date, "%d/%m/%Y").strftime("%Y-%m-%d")
                        except ValueError:
                            d_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
                        db.add(
                            MarketPrice(
                                commodity=norm,
                                market=str(rec.get("market") or "Agmarknet Mandi"),
                                price_date=d_str,
                                min_price=float(rec.get("min_price") or modal * 0.9),
                                max_price=float(rec.get("max_price") or modal * 1.1),
                                modal_price=modal,
                                source="agmarknet",
                            )
                        )
                        live_loaded = True
                    if live_loaded:
                        db.commit()
            except Exception:
                live_loaded = False

        if not live_loaded:
            base = MOCK_BASE_PRICES.get(norm, 2200.0)
            now = datetime.now(timezone.utc)
            for days_ago, delta in ((4, -120.0), (3, -60.0), (2, 10.0), (1, 70.0), (0, 110.0)):
                d_str = (now - timedelta(days=days_ago)).strftime("%Y-%m-%d")
                modal = base + delta
                db.add(
                    MarketPrice(
                        commodity=norm,
                        market="Vijayawada Mandi",
                        price_date=d_str,
                        min_price=modal - 220.0,
                        max_price=modal + 260.0,
                        modal_price=modal,
                        source="mock",
                    )
                )
            db.commit()
        rows = (
            db.query(MarketPrice)
            .filter(MarketPrice.commodity == norm)
            .order_by(MarketPrice.price_date.asc())
            .all()
        )

    entries = [
        MarketPriceEntryOut(
            commodity=r.commodity,
            market=r.market,
            price_date=r.price_date,
            min_price=r.min_price,
            max_price=r.max_price,
            modal_price=r.modal_price,
            source=r.source,
        )
        for r in rows
    ]

    latest = entries[-1]
    first = entries[0]
    if latest.modal_price > first.modal_price + 40.0:
        trend = "rising"
    elif latest.modal_price < first.modal_price - 40.0:
        trend = "falling"
    else:
        trend = "stable"

    return MarketOverviewOut(
        commodity=norm,
        prices=entries,
        estimate_low=round(latest.min_price, 0),
        estimate_likely=round(latest.modal_price, 0),
        estimate_high=round(latest.max_price, 0),
        trend=trend,
    )
