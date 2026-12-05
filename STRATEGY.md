# STRATEGY.md — BTC Ledger bot

## What the bot does

The bot holds a diversified basket of the three assets quoted against BTC and
protects it with a trend-confirmed trailing stop. It makes very few trades:
on the practice window it makes 5 filled trades (3 buys, 2 stops).

1. **Entry (first step).** On the first line seen for each asset, buy a fixed
   share of total holdings: ETH 34%, SOL 33%, RAY 33%. The three assets are
   bought at the first step's closes and fill at the second step's opens.
   The split is near-equal so no single asset's idiosyncratic move dominates
   the book, and so the entry does not depend on which asset happens to look
   strongest on day one.
2. **Hold.** The basket is held to the end of the window unless a trailing
   stop fires. There is no take-profit, no re-entry, no rotation, no
   mean-reversion scalping.
3. **Trailing stop (per asset).** While holding an asset, track its running
   peak close since entry. Sell the whole position when **both** hold:
   - the close is at least 2% below that peak, and
   - the close is below the asset's 48-step (12-hour) moving average — or
     fewer than 48 closes have been seen yet, so no average exists.
   The moving-average condition is what separates a real downtrend from a
   pullback inside an uptrend: in a rally the price stays above its 48-step
   average even while pulling back, so the stop stays quiet; in a genuine
   decline the price falls under the average and the stop arms. No exit is
   taken on the final two steps: the run's own close-out (sell at the latest
   close, same 0.3% fee) is at least as good there.

## Why this shape

The score is `final BTC x (1 - worst drawdown)`, so a point of drawdown costs
exactly as much as a point of final BTC. The practice window's evidence:

- The three assets drifted up 7–10% over 72 hours with a strong rally in the
  last 50 steps, but the first 230 steps were essentially flat with 2–4%
  oscillations. Short-horizon signals (1-candle momentum, dip-buying against
  a 12-step average, 8-step breakouts) have almost no causal edge at this
  scale: after the 0.6% round-trip fee and the one-candle fill lag, their
  expected value is around zero or negative. Backtests of those families
  scored 0.62–1.04 on the practice window, all below a plain buy-hold.
- A buy-hold basket scores 1.055 on the practice window; the same basket
  with this trailing stop scores 0.992. The stop costs about 0.06 on a
  window like the practice one (it exits two assets on early flat-phase
  dips and they miss the later rally). What it buys is downside protection:
  on a time-reversed (down-trending) copy of the practice window it scores
  0.960 against 0.820 for the plain basket, and on 6-hour-block bootstrap
  reshuffles its worst score over 12 seeds is 0.917 against 0.829.
- The ex-post optimum on the practice window is about 1.437 final BTC
  (a dynamic program over the whole window, 48 trades). That optimum is
  hindsight: it buys exact local bottoms and sells exact local tops. No
  causal rule tested — momentum, contrarian, dip-scalp, breakout, swing
  reversal, receding-horizon DP — came within 0.35 of it, and the
  receding-horizon DP lost 20%. This bot does not try to time the swings;
  it takes the drift and caps the downside. That is a deliberate choice:
  the final window is recorded after entries close, so a schedule fitted
  to the practice window's dates and candles cannot transfer.

## Ledger mirror (how the bot sizes without seeing its balance)

The bot never receives its balance, so it mirrors the replay's exact
integer arithmetic (see `main.py`): BTC balance and per-asset quantities in
10^-12 units, total holdings E = balance + positions at latest closes,
buy spend = floor(E x pct / 100), fill at the next candle's open with the
0.3% fee, sell quantity capped at the position. A pending order is resolved
when the asset's next line arrives: it filled at that line's open if the
line closes exactly one step (900000 ms) later, otherwise it was rejected
(no candle at the next step) and nothing changed.

## Determinism

No randomness, no wall clock, no network, no file reads. All comparisons
are exact integer arithmetic (e.g. "close below the 48-step average" is
`close x 48 < sum of last 48 closes`), so two runs on the same candles
produce byte-identical decisions on any platform. Verified by running the
bot twice on the practice lines and diffing the outputs.

## Measured results (practice window, kit grader's exact replay)

- Full window (288 steps): score **0.9924 BTC**, final 1.0133 BTC, worst
  drawdown 2.06%, 5 filled trades.
- Walk-forward, first half (steps 0–143, cold start): score 0.9611.
- Walk-forward, second half (steps 144–287, cold start): score 1.0024.
- Time-reversed window (a down-trending copy): score 0.9603.
- 6-hour-block bootstrap, 12 fixed seeds: median 0.9395, worst 0.9166,
  best 0.9723.
- For comparison on the same replay: buy-hold ETH 1.0689 (worst bootstrap
  0.8198, reversed 0.8150), plain basket 1.0552 (worst bootstrap 0.8291),
  best swing-reversal bot 1.0431 (worst bootstrap 0.5512). The trailing
  stop trades a little practice-window score for a much better worst case.

## Limits

- The bot is long-only and fully invested from step 0, so in a window that
  falls steadily from the first step it will lose with the market until a
  stop arms (after the first 2% pullback below the peak, once the price is
  under its 48-step average).
- The stop never re-enters. If it exits on a dip that turns out to be a
  false alarm, the capital sits in BTC for the rest of the window.
- The 2% stop and the 48-step average are coarse, round parameters chosen
  for robustness across the walk-forward halves and bootstrap reshuffles,
  not fitted to the full window: neighbouring values (1.5%, 3%) score
  within 0.03 on the full window and keep the same worst-case profile.
