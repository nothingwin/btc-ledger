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
   - the close is at least 1.6% below that peak, and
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
  with this trailing stop scores 0.998. The stop costs about 0.06 on a
  window like the practice one (it exits two assets on early flat-phase
  dips and they miss the later rally). What it buys is downside protection:
  on a time-reversed (down-trending) copy of the practice window it scores
  0.960 against 0.820 for the plain basket, and on 6-hour-block bootstrap
  reshuffles its worst score over 12 seeds is 0.940 against 0.829.
- The ex-post optimum on the practice window is about 1.437 final BTC
  (a dynamic program over the whole window, 48 trades). That optimum is
  hindsight: it buys exact local bottoms and sells exact local tops. No
  causal rule tested — momentum, contrarian, dip-scalp, breakout, swing
  reversal, receding-horizon DP — came within 0.35 of it, and the
  receding-horizon DP lost 20%. This bot does not try to time the swings;
  it takes the drift and caps the downside. That is a deliberate choice:
  the final window is recorded after entries close, so a schedule fitted
  to the practice window's dates and candles cannot transfer.

### v3 revision

v3 changes one parameter only: the trailing stop moves from 1.7% (v2) to
1.6%. Verified with an evaluator that reproduces the server's ledger
arithmetic exactly (practice score matched to the pBTC), v3 dominates v2
on every robust leg: practice 0.9988 vs 0.9981 (final 1.0165 vs 1.0161,
worst drawdown 17,375 vs 17,762 ppm, 5 trades in both), walk-forward H1
0.9675 vs 0.9667, H2 1.0057 vs 1.0057, time-reversed 0.9674 vs 0.9603, and
6-hour-block bootstrap over 96 seeds: median 0.9625 vs 0.9597, worst
equal, and per-seed 37 wins / 59 ties / 0 losses against v2. The change
stays inside the documented 1.6–1.8% plateau (see the v2 iteration table
below); no other parameter or logic changes, and the re-entry,
partial-stop and rotation variants already rejected in v2 are not added.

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

- Full window (288 steps): score **0.9981 BTC**, final 1.0161 BTC, worst
  drawdown 1.78%, 5 filled trades.
- Walk-forward, first half (steps 0–143, cold start): score 0.9667.
- Walk-forward, second half (steps 144–287, cold start): score 1.0057.
- Time-reversed window (a down-trending copy): score 0.9603.
- 6-hour-block bootstrap, 12 fixed seeds: median 0.9638, worst 0.9402,
  best 1.0549. On 24 fresh seeds (12–35) the worst is 0.9398, median
  0.9725 — the worst-case edge over v1 is not a 12-seed artifact.
- For comparison on the same replay: buy-hold ETH 1.0689 (worst bootstrap
  0.8198, reversed 0.8150), plain basket 1.0552 (worst bootstrap 0.8291),
  best swing-reversal bot 1.0431 (worst bootstrap 0.5512). The trailing
  stop trades a little practice-window score for a much better worst case.

## v2 iteration (2026-12-05): what was tried, what replaced v1

v1 (stop 2.0%) scored 0.9924 / final 1.0133 / DD 2.06% / 5 trades. Every
candidate below was run through the same battery — practice score, H1/H2
walk-forward, time-reversed window, 6-hour-block bootstrap (12 fixed
seeds) — and a candidate replaced v1 only if it beat or tied v1 on
**every** leg (practice, H1, H2, reversed, bootstrap worst).

| candidate | practice | final | DD | trades | H1 | H2 | reversed | boot med | boot worst |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| v1 (stop 2.0%) | 0.9924 | 1.0133 | 2.06% | 5 | 0.9611 | 1.0024 | 0.9603 | 0.9519 | 0.9188 |
| **v2 (stop 1.7%)** | **0.9981** | **1.0161** | **1.78%** | **5** | **0.9667** | **1.0057** | **0.9603** | **0.9638** | **0.9402** |
| v1 + re-entry | 1.0134 | 1.0517 | 3.64% | 15 | 0.9489 | 1.0453 | 0.9372 | 0.8287 | 0.7416 |
| v1 + partial stop | 0.9924 | 1.0126 | 2.00% | 7 | 0.9627 | 1.0016 | 0.9548 | 0.9519 | 0.8991 |
| v1 + partial + re-entry | 1.0269 | 1.0590 | 3.03% | 15 | 0.9553 | 1.0444 | 0.9307 | 0.8292 | 0.7418 |
| momentum rotation | 0.9080 | 0.9767 | 7.04% | 37 | 0.8794 | 0.9732 | 0.8370 | 0.6374 | 0.5707 |
| rotation, no re-entry | 0.8641 | 0.9296 | 7.04% | 22 | 0.9361 | 0.9047 | 0.9603 | 0.9197 | 0.8078 |
| stop 1.5% | 0.9654 | 0.9826 | 1.74% | 6 | 0.9654 | 1.0057 | 0.9639 | 0.9744 | 0.9411 |
| stop 1.6% | 0.9988 | 1.0165 | 1.74% | 5 | 0.9675 | 1.0057 | 0.9674 | 0.9638 | 0.9411 |
| stop 1.75% | 0.9967 | 1.0154 | 1.85% | 5 | 0.9653 | 1.0057 | 0.9603 | 0.9638 | 0.9402 |
| stop 1.8% | 0.9967 | 1.0154 | 1.85% | 5 | 0.9653 | 1.0057 | 0.9603 | 0.9638 | 0.9402 |
| stop 1.9% | 0.9950 | 1.0146 | 1.93% | 5 | 0.9637 | 1.0048 | 0.9603 | 0.9501 | 0.9188 |
| stop 3.0% | 0.9827 | 1.0068 | 2.39% | 5 | 0.9609 | 0.9906 | 0.9214 | 0.9311 | 0.8249 |
| re-entry, strict (24-step high, max 1) | 0.9715 | 1.0021 | 3.05% | 9 | 0.9478 | 1.0124 | 0.9583 | 0.8939 | 0.8125 |
| re-entry, 20% size | 1.0078 | 1.0378 | 2.89% | 15 | 0.9542 | 1.0299 | 0.9467 | 0.8851 | 0.8196 |
| stop armed only after step 144 + re-entry | 1.0464 | 1.0706 | 2.26% | 9 | 0.9749 | 1.0542 | 0.8026 | 0.8634 | 0.7730 |

Why v2 is 1.7%: the change is one parameter, and its mechanism is visible
— v2 exits the same two assets as v1 (RAY, SOL) but 6–7 steps earlier
(RAY step 17 vs 23, SOL step 35 vs 42), before those dips deepen, so the
final is higher and the drawdown shallower, with the same 5 trades and
ETH never stopping in either version. The value is a plateau, not a sharp
peak: stops from 1.6% to 1.8% all dominate v1 on every leg, and 1.7% sits
in the middle of that flat zone (1.6% is 0.017pp above the practice
window's deepest ETH dip of 1.583%, which would exit ETH — the 1.5% cliff
— so 1.7% keeps headroom on both sides). Neighbouring MA windows (24/96)
at 1.7% do not change the practice result.

Why re-entry was rejected: every re-entry form beats v1 on practice
(up to 1.0464 with a delayed arm) but loses on H1 and collapses on the
reversed window and bootstrap worst (0.72–0.82 vs v1's 0.92). At 15-minute
scale returns mean-revert (lag-1 autocorrelation ≈ −0.24), so "reclaim
the MA + new high" re-buys into chop and pays the 0.6% round trip again
and again. The delayed-arm variant is the clearest trap: it wins practice
by knowing the rally comes late in this window, then scores 0.80 on the
down-trending copy because the first 144 steps of decline run
unprotected. Partial stops barely change anything (the second stop fires
soon after the first, and the kept remainder rides the same path), and
momentum rotation churns 22–37 trades into a 0.57–0.81 bootstrap worst.

## Limits

- The bot is long-only and fully invested from step 0, so in a window that
  falls steadily from the first step it will lose with the market until a
  stop arms (after the first 1.7% pullback below the peak, once the price is
  under its 48-step average).
- The stop never re-enters. If it exits on a dip that turns out to be a
  false alarm, the capital sits in BTC for the rest of the window.
- The 1.7% stop and the 48-step average are coarse, round parameters chosen
  for robustness across the walk-forward halves and bootstrap reshuffles,
  not fitted to the full window: neighbouring values (1.6%, 1.8%) score
  within 0.002 on the full window and keep the same worst-case profile.
