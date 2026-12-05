# BTC Ledger bot

[![make.fun · btc-ledger](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![rank](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/nothingwin/btc-ledger/rank.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![reward](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/nothingwin/btc-ledger/reward.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)

A trading bot for the make.fun competition **"BTC Ledger: Trade 14 Assets,
Keep the Most BTC"** (`u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4`).

The bot starts with 1 BTC of paper money and trades ETH, SOL and RAY
against BTC on 15-minute candles, paying a 0.3% fee per trade. It is scored
on the BTC it finishes with times one minus its worst drawdown.

## Strategy

Buy a diversified basket at the first step — ETH 34%, SOL 33%, RAY 33% of
total holdings — hold it, and sell an asset only if it falls 1.7% below its
running peak while also trading under its 48-step moving average (a real
downtrend, not a rally pullback). No re-entry, no scalping, no timing of
the swings. See `STRATEGY.md` for the full reasoning, the evidence, and
the measured results.

## Files

- `main.py` — the bot. Python 3.12/3.13 standard library only. Reads candle
  lines on stdin, writes one decision line per line on stdout, exits on EOF.
- `STRATEGY.md` — how the bot decides, and why.
- `LICENSE` — MIT.

## Run

```sh
python3 -P -s main.py
```

## Local grading (practice window)

```sh
node <kit>/cli/makefun.mjs grade-local --kit <kit> --bot . --driver process
```

Practice window (288 steps, 2026-12-01–2026-12-04): score **0.9981 BTC**,
final 1.0161 BTC, worst drawdown 1.78%, 5 filled trades. Deterministic:
two runs give byte-identical decisions.
