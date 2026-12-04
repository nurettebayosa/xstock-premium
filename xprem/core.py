"""Pure maths: no network. Everything here is unit-tested."""
from __future__ import annotations


def effective_multiplier(cfg: dict | None, now: int) -> tuple[float, dict | None]:
    """Return the Token-2022 scaled-UI multiplier in force at `now`, plus the next change if any.

    The extension stores `multiplier` and a scheduled `newMultiplier` that takes over at
    `newMultiplierEffectiveTimestamp`. Reading only `multiplier` is wrong once that time passes.
    """
    if not cfg:
        return 1.0, None
    cur = float(cfg.get("multiplier") or 1)
    new = cfg.get("newMultiplier")
    ts = int(cfg.get("newMultiplierEffectiveTimestamp") or 0)
    if new is None or ts == 0:
        return cur, None
    new = float(new)
    if now >= ts:
        return new, None
    return cur, {"multiplier": new, "effective_at": ts}


def premium(onchain_price: float, ref_price: float, multiplier: float) -> dict:
    """Premium of one onchain token unit against the shares it represents.

    One xStock token is worth `multiplier` underlying shares (dividends are reinvested by raising
    the multiplier), so the fair price is ref * multiplier, not ref.
    """
    fair = ref_price * multiplier
    return {
        "fair_price": fair,
        "premium_pct": (onchain_price / fair - 1) * 100,
        "naive_premium_pct": (onchain_price / ref_price - 1) * 100,
    }


def session(periods: dict | None, now: int) -> str:
    """US market session from Yahoo's currentTradingPeriod: pre, regular, post or closed."""
    if not periods:
        return "closed"
    for name in ("pre", "regular", "post"):
        p = periods.get(name) or {}
        if p.get("start", 0) <= now < p.get("end", 0):
            return name
    return "closed"


def signal(premium_pct: float, sess: str, liquidity_usd: float) -> str:
    """A short plain-language read of the number, honest about when it is not tradeable."""
    a = abs(premium_pct)
    side = "premium" if premium_pct > 0 else "discount"
    if liquidity_usd < 100_000:
        return "thin pool: price can move on small trades"
    if sess == "closed":
        return f"market closed: {side} is drift, stock cannot be traded against it until it reopens"
    if a < 0.3:
        return "in line with the stock"
    if a < 1:
        return f"small {side}"
    return f"wide {side}: check pool depth before trading"


def multiplier_at(cfg: dict | None, t: int) -> float:
    """Multiplier that applied at past time t (old value before the scheduled switch, new after)."""
    if not cfg:
        return 1.0
    old = float(cfg.get("multiplier") or 1)
    new, ts = cfg.get("newMultiplier"), int(cfg.get("newMultiplierEffectiveTimestamp") or 0)
    if new is None or ts == 0:
        return old
    return float(new) if t >= ts else old


def premium_series(pool_bars: list, stock_bars: dict, cfg: dict | None) -> list:
    """Join hourly pool closes with the stock close of the same hour.

    pool_bars: [[ts, o, h, l, c, v], ...] from the OHLCV endpoint (any order).
    stock_bars: {hour_ts: close}. Hours with no stock bar (night, weekend) keep the last stock
    close and are flagged so the chart can show them as drift rather than a live gap.
    """
    out, last_ref = [], None
    stock_hours = sorted(stock_bars)
    j = 0
    for bar in sorted(pool_bars, key=lambda b: b[0]):
        ts, close = int(bar[0]), float(bar[4])
        live = ts in stock_bars
        while j < len(stock_hours) and stock_hours[j] <= ts:
            last_ref = stock_bars[stock_hours[j]]
            j += 1
        if last_ref is None:
            continue
        m = multiplier_at(cfg, ts)
        out.append({"t": ts, "premium_pct": (close / (last_ref * m) - 1) * 100, "live": live})
    return out
