"""Network reads: CoinGecko onchain prices, Token-2022 multipliers, US stock reference prices."""
from __future__ import annotations

import asyncio
import os
import time

import httpx

from .core import effective_multiplier, premium, session, signal
from .tokens import XSTOCKS

UA = {"User-Agent": "Mozilla/5.0 (xstock-premium)"}
CACHE_SECONDS = 20
_cache: dict = {"at": 0.0, "data": None}


def _clean_key(v: str | None) -> str:
    """Env values pasted through some shells carry a byte-order mark or a line break."""
    return (v or "").replace(chr(0xFEFF), "").strip()


def _onchain_base() -> tuple[str, dict]:
    pro = _clean_key(os.environ.get("COINGECKO_PRO_API_KEY"))
    demo = _clean_key(os.environ.get("COINGECKO_DEMO_API_KEY"))
    if pro:
        return "https://pro-api.coingecko.com/api/v3/onchain", {"x-cg-pro-api-key": pro}
    if demo:
        return "https://api.coingecko.com/api/v3/onchain", {"x-cg-demo-api-key": demo}
    return "https://api.geckoterminal.com/api/v2", {}


async def onchain_prices(client: httpx.AsyncClient, mints: list[str]) -> dict:
    base, headers = _onchain_base()
    url = f"{base}/networks/solana/tokens/multi/{','.join(mints)}"
    for wait in (0, 2, 4):
        await asyncio.sleep(wait)
        r = await client.get(url, headers={**headers, "accept": "application/json"})
        if r.status_code != 429:
            break
    r.raise_for_status()
    out = {}
    for t in r.json().get("data", []):
        a = t["attributes"]
        out[a["address"]] = {
            "price": float(a["price_usd"]) if a.get("price_usd") else None,
            "liquidity_usd": float(a.get("total_reserve_in_usd") or 0),
            "volume_24h_usd": float((a.get("volume_usd") or {}).get("h24") or 0),
            "image": a.get("image_url"),
            "name": a.get("name"),
        }
    return out


async def multipliers(client: httpx.AsyncClient, mints: list[str]) -> dict:
    rpc = os.environ.get("SOLANA_RPC_URL", "https://api.mainnet-beta.solana.com")
    body = {"jsonrpc": "2.0", "id": 1, "method": "getMultipleAccounts",
            "params": [mints, {"encoding": "jsonParsed"}]}
    r = await client.post(rpc, json=body)
    r.raise_for_status()
    out = {}
    for mint, acc in zip(mints, r.json()["result"]["value"]):
        cfg = None
        exts = (((acc or {}).get("data") or {}).get("parsed") or {}).get("info", {}).get("extensions", [])
        for e in exts:
            if e.get("extension") == "scaledUiAmountConfig":
                cfg = e.get("state")
        out[mint] = cfg
    return out


async def stock_quote(client: httpx.AsyncClient, ticker: str) -> dict:
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{ticker}"
    r = await client.get(url, params={"interval": "1m", "range": "1d", "includePrePost": "true"}, headers=UA)
    r.raise_for_status()
    res = r.json()["chart"]["result"][0]
    meta = res["meta"]
    last_price, last_time = meta.get("regularMarketPrice"), meta.get("regularMarketTime")
    closes = ((res.get("indicators") or {}).get("quote") or [{}])[0].get("close") or []
    for ts, c in zip(reversed(res.get("timestamp") or []), reversed(closes)):
        if c is not None:
            if ts >= (last_time or 0):
                last_price, last_time = c, ts
            break
    return {"price": last_price, "time": last_time, "periods": meta.get("currentTradingPeriod"),
            "previous_close": meta.get("chartPreviousClose")}


async def snapshot(force: bool = False) -> dict:
    if not force and _cache["data"] and time.time() - _cache["at"] < CACHE_SECONDS:
        return _cache["data"]
    mints = [x["mint"] for x in XSTOCKS]
    async with httpx.AsyncClient(timeout=15) as client:
        prices, mults, *quotes = await asyncio.gather(
            onchain_prices(client, mints), multipliers(client, mints),
            *[stock_quote(client, x["ticker"]) for x in XSTOCKS], return_exceptions=True)
    now = int(time.time())
    errors = [repr(e) for e in [prices, mults] if isinstance(e, Exception)]
    prices = prices if isinstance(prices, dict) else {}
    mults = mults if isinstance(mults, dict) else {}
    rows = []
    for x, q in zip(XSTOCKS, quotes):
        p = prices.get(x["mint"]) or {}
        row = {**x, "onchain_price": p.get("price"), "liquidity_usd": p.get("liquidity_usd", 0),
               "volume_24h_usd": p.get("volume_24h_usd", 0), "image": p.get("image"),
               "pool_url": f"https://www.geckoterminal.com/solana/tokens/{x['mint']}"}
        cfg = mults.get(x["mint"]) if mults else None
        m, nxt = effective_multiplier(cfg, now)
        row.update(multiplier=m, next_multiplier=nxt, multiplier_read=bool(mults))
        if isinstance(q, Exception) or not q.get("price"):
            row.update(ref_price=None, session="unknown", signal="no stock price right now")
            if isinstance(q, Exception):
                errors.append(f"{x['ticker']}: {q!r}")
        else:
            sess = session(q["periods"], now)
            row.update(ref_price=q["price"], ref_time=q["time"], session=sess)
            if row["onchain_price"]:
                row.update(premium(row["onchain_price"], q["price"], m))
                row["signal"] = signal(row["premium_pct"], sess, row["liquidity_usd"])
        rows.append(row)
    data = {"updated_at": now, "rows": rows, "errors": errors,
            "price_source": "CoinGecko onchain API" if _onchain_base()[1] else "GeckoTerminal (CoinGecko) public API"}
    _cache.update(at=time.time(), data=data)
    return data


_hist_cache: dict = {}


async def history(symbol: str) -> dict:
    x = next((t for t in XSTOCKS if t["symbol"].lower() == symbol.lower()), None)
    if not x:
        return {"error": "unknown symbol"}
    hit = _hist_cache.get(x["symbol"])
    if hit and time.time() - hit[0] < 300:
        return hit[1]
    from .core import premium_series
    base, headers = _onchain_base()
    async with httpx.AsyncClient(timeout=20) as client:
        r = await client.get(f"{base}/networks/solana/tokens/{x['mint']}/pools", headers=headers)
        r.raise_for_status()
        pools = sorted(r.json()["data"], key=lambda p: -float(p["attributes"].get("reserve_in_usd") or 0))
        pool = pools[0]["attributes"]["address"]
        o = await client.get(f"{base}/networks/solana/pools/{pool}/ohlcv/hour",
                             params={"limit": 168, "token": x["mint"]}, headers=headers)
        o.raise_for_status()
        bars = o.json()["data"]["attributes"]["ohlcv_list"]
        y = await client.get(f"https://query1.finance.yahoo.com/v8/finance/chart/{x['ticker']}",
                             params={"interval": "60m", "range": "10d", "includePrePost": "true"}, headers=UA)
        y.raise_for_status()
        res = y.json()["chart"]["result"][0]
        closes = res["indicators"]["quote"][0]["close"]
        stock = {}
        for ts, c in zip(res.get("timestamp") or [], closes):
            if c is not None:
                stock[ts - ts % 3600] = c
        cfg = (await multipliers(client, [x["mint"]])).get(x["mint"])
    series = premium_series(bars, stock, cfg)
    data = {"symbol": x["symbol"], "pool": pool, "points": series}
    _hist_cache[x["symbol"]] = (time.time(), data)
    return data
