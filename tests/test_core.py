from xprem.core import effective_multiplier, multiplier_at, premium, premium_series, session, signal

CFG = {"multiplier": "1.0057321559499792", "newMultiplier": "1.007474126658766",
       "newMultiplierEffectiveTimestamp": "1793454300"}


def test_multiplier_before_and_after_switch():
    m, nxt = effective_multiplier(CFG, 1793454299)
    assert abs(m - 1.0057321559499792) < 1e-12
    assert nxt == {"multiplier": 1.007474126658766, "effective_at": 1793454300}
    m, nxt = effective_multiplier(CFG, 1793454300)
    assert abs(m - 1.007474126658766) < 1e-12 and nxt is None


def test_no_extension_means_one():
    assert effective_multiplier(None, 0) == (1.0, None)
    assert multiplier_at(None, 0) == 1.0


def test_premium_uses_shares_per_token():
    # SPYx on 4 Dec 2026: token 737.97, SPY 731.58, multiplier 1.00747
    p = premium(737.97, 731.58, 1.007474126658766)
    assert round(p["naive_premium_pct"], 2) == 0.87
    assert round(p["premium_pct"], 2) == 0.13
    assert abs(p["fair_price"] - 731.58 * 1.007474126658766) < 1e-9


def test_session():
    periods = {"pre": {"start": 0, "end": 10}, "regular": {"start": 10, "end": 20}, "post": {"start": 20, "end": 30}}
    assert [session(periods, t) for t in (5, 10, 25, 30)] == ["pre", "regular", "post", "closed"]
    assert session(None, 1) == "closed"


def test_signal_is_honest_about_closed_market_and_thin_pools():
    assert signal(2.0, "regular", 50_000).startswith("thin pool")
    assert signal(-1.5, "closed", 1e6).startswith("market closed: discount")
    assert signal(0.1, "regular", 1e6) == "in line with the stock"
    assert signal(1.4, "post", 1e6).startswith("wide premium")


def test_series_carries_last_close_and_flags_drift():
    pool = [[7200, 0, 0, 0, 103.0, 0], [3600, 0, 0, 0, 101.0, 0], [0, 0, 0, 0, 99.0, 0]]
    stock = {0: 100.0, 3600: 100.0}
    s = premium_series(pool, stock, None)
    assert [p["t"] for p in s] == [0, 3600, 7200]
    assert [p["live"] for p in s] == [True, True, False]
    assert round(s[2]["premium_pct"], 6) == 3.0


def test_series_switches_multiplier_at_timestamp():
    cfg = {"multiplier": "1.0", "newMultiplier": "1.01", "newMultiplierEffectiveTimestamp": "3600"}
    s = premium_series([[0, 0, 0, 0, 100.0, 0], [3600, 0, 0, 0, 101.0, 0]], {0: 100.0, 3600: 100.0}, cfg)
    assert round(s[0]["premium_pct"], 6) == 0.0 and round(s[1]["premium_pct"], 6) == 0.0
