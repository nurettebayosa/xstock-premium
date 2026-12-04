# xStock Premium

Live premium and discount of tokenized US stocks on Solana (xStocks) against the real share,
**corrected for the dividend multiplier stored onchain in each token**.

Live: https://xstock-premium.vercel.app

## The problem

xStocks reinvest dividends by raising a Token-2022 `scaledUiAmountConfig` multiplier on the mint.
One token unit is therefore worth slightly more than one share, and the gap grows every time a
dividend is paid. Comparing the token price to the share price directly shows a premium that is
not there.

Measured on 4 Dec 2026 during US market hours:

| Token | Onchain | Stock | Naive premium | Multiplier | Real premium |
|---|---|---|---|---|---|
| SPYx | $737.97 | $731.58 | +0.87% | 1.00747 | **+0.12%** |
| MSFTx | $455.19 | $453.14 | +0.45% | 1.00726 | **-0.27%** |
| QQQx | $659.52 | $658.61 | +0.14% | 1.00346 | **-0.21%** |

The multiplier is also scheduled: `newMultiplier` replaces `multiplier` at
`newMultiplierEffectiveTimestamp`. Reading only `multiplier` goes wrong the second that time
passes. This tool picks whichever value is in force at the moment of every price it compares,
including in the 7-day history.

## What it shows

- Onchain price, multiplier in force (and the next scheduled one), fair value
  (`share price × multiplier`), the stock price, real premium and the naive one for contrast.
- Pool liquidity, and a plain-language read that is honest about when a gap is tradeable:
  thin pools, and closed-market drift that cannot be arbitraged until the exchange reopens.
- US session state (pre-market, regular, after-hours, closed), with pre and post-market prices
  used as the reference when the exchange is in extended hours.
- 7-day hourly premium chart for each token. Hours where the stock was not trading are drawn in
  grey, so weekend drift is not mistaken for a live dislocation.

## Data

| What | Source |
|---|---|
| Onchain token prices, liquidity, volume, hourly pool candles | CoinGecko onchain API (`/onchain/networks/solana/tokens/multi`, `/pools/{pool}/ohlcv/hour`) |
| Dividend multipliers | Mint accounts read over Solana RPC (`getMultipleAccounts`, `jsonParsed`) |
| US stock prices incl. pre and post market | Yahoo Finance chart API |

JSON API: `GET /api/premiums`, `GET /api/history/{symbol}` (for example `SPYx`).

## Run it

```bash
pip install -r requirements.txt
cp .env.example .env   # optional: COINGECKO_DEMO_API_KEY or COINGECKO_PRO_API_KEY
uvicorn api.index:app --reload
python -m pytest
```

Deploys to Vercel as is (`app.py` is the entrypoint). Without a key it falls back to the public
GeckoTerminal endpoint, which is rate limited.

Not financial advice.

## License

MIT
