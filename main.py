# BTC Ledger bot: diversified buy-hold basket with a trend-confirmed trailing stop.
#
# Strategy (see STRATEGY.md for the full reasoning):
#   - At the first step, buy a diversified basket: ETH 34%, SOL 33%, RAY 33% of
#     total holdings. The three assets are held to the end unless a trailing
#     stop fires.
#   - Trailing stop per asset: once the asset's close is 1.6% below its running
#     peak since entry AND the close is below its 48-step moving average (a real
#     downtrend, not a rally pullback), sell the whole position. No re-entry:
#     after an exit the capital stays in BTC.
#   - Nothing else trades. Few trades, no churn, no fee bleed.
#
# Ledger mirror: the bot never sees its balance, so it mirrors the replay
# exactly (integer pBTC, same floors as harness-src/sim/btc-ledger/ledger.ts):
#   - A buy's spend is floor(E * pct / 100); it fills at the next candle's open
#     for quantity floor(floor(spend * 9970 / 10000) * 10^12 / open).
#   - A sell's quantity is floor(floor(E * 100 / 100) * 10^12 / latest close),
#     capped at the position; it fills at the next open for proceeds
#     floor(floor(qty * open / 10^12) * 9970 / 10000).
#   - A pending order is resolved when the asset's next line arrives: it filled
#     at that line's open iff the line closes exactly one step (900000 ms) after
#     the decision line; otherwise the order was rejected (no candle) and nothing
#     changed.
#   - Total holdings E = BTC balance + sum of positions at their latest closes.
#
# Determinism: no randomness, no time, no I/O besides stdin/stdout. All
# comparisons are exact integer arithmetic, so two runs on the same candles
# give byte-identical decisions on any platform.
#
# Protocol (agent-fun/btc-ledger/v1): one JSON candle line in per asset per
# 15-minute step (order ETH, SOL, RAY), one decision line out, nothing else.
# Run as: python3 -P -s /bot/main.py (stdlib only).

import json
import sys

STEP_MS = 900000
PBTC = 10 ** 12
FEE_NUM = 9970  # 1 - 0.3%
FEE_DEN = 10000

ASSETS = ("ETH", "SOL", "RAY")
ALLOC = {"ETH": 34, "SOL": 33, "RAY": 33}  # percent of total holdings at entry

STOP_BPS = 160    # trailing stop: 1.6% below the running peak
STOP_NUM = 10000 - STOP_BPS  # 9840, so sell when close * 10000 <= peak * 9840
MA_WIN = 48       # moving-average window for the downtrend confirmation
LAST_STEPS = 2    # do not exit on the final two steps (fill would be no better
                  # than the end-of-run close-out at the latest close)

HOLD = {"action": "hold"}


class Bot:
    def __init__(self):
        self.btc = PBTC
        self.qty = {a: 0 for a in ASSETS}
        self.latest = {a: 0 for a in ASSETS}
        # pending[a] is None or (side, t_of_decision, amount):
        # amount is the spend for a buy, the quantity for a sell.
        self.pending = {a: None for a in ASSETS}
        self.held = {a: False for a in ASSETS}
        self.peak = {a: 0 for a in ASSETS}
        self.closes = {a: [] for a in ASSETS}
        self.ma_sum = {a: 0 for a in ASSETS}
        self.seen = {a: False for a in ASSETS}
        self.step = 0
        self.last_t = None

    def equity(self):
        e = self.btc
        for a in ASSETS:
            q = self.qty[a]
            if q:
                e += q * self.latest[a] // PBTC
        return e

    def _resolve(self, a, t, open_):
        """Apply this asset's pending order if this line is its very next step:
        it filled at this line's open. Otherwise the order was rejected."""
        pd = self.pending[a]
        if pd is None:
            return
        side, pt, amt = pd
        self.pending[a] = None
        if t != pt + STEP_MS:
            return
        if side == "buy":
            q = (amt * FEE_NUM // FEE_DEN) * PBTC // open_
            if q == 0:
                return
            self.btc -= amt
            self.qty[a] += q
            self.held[a] = True
            self.peak[a] = open_
        else:
            gross = amt * open_ // PBTC
            self.btc += gross * FEE_NUM // FEE_DEN
            self.qty[a] -= amt
            self.held[a] = False

    def decide(self, line):
        try:
            c = json.loads(line)
        except (ValueError, RecursionError):
            return HOLD
        if not isinstance(c, dict):
            return HOLD
        asset, t, open_, close = c.get("asset"), c.get("t"), c.get("open"), c.get("close")
        if not isinstance(asset, str) or asset not in ASSETS:
            return HOLD
        if type(t) is not int:
            return HOLD
        if not (isinstance(open_, str) and open_.isascii() and open_.isdigit()
                and isinstance(close, str) and close.isascii() and close.isdigit()):
            return HOLD
        if len(open_) > 20 or len(close) > 20:
            return HOLD
        o, cl = int(open_), int(close)
        if self.last_t is None:
            self.last_t = t
        elif t > self.last_t:
            self.step += 1
            self.last_t = t
        self._resolve(asset, t, o)
        self.latest[asset] = cl
        cs = self.closes[asset]
        cs.append(cl)
        self.ma_sum[asset] += cl
        if len(cs) > MA_WIN:
            self.ma_sum[asset] -= cs[-MA_WIN - 1]

        # Entry: on the first line seen for this asset, buy its allocation.
        if not self.seen[asset]:
            self.seen[asset] = True
            pct = ALLOC[asset]
            e = self.equity()
            spend = e * pct // 100
            waiting = 0
            for x in ASSETS:
                p = self.pending[x]
                if p is not None and p[0] == "buy":
                    waiting += p[2]
            if spend <= self.btc - waiting:
                self.pending[asset] = ("buy", t, spend)
                return {"action": "buy", "pct": pct}
            return HOLD

        # Trailing stop: only when holding, only while the trend is down
        # (close below the 48-step average, or fewer than 48 closes seen),
        # only when 1.6% below the running peak, never on the final two steps
        # (the run's close-out at the latest close is at least as good there).
        if self.held[asset] and self.step <= 285:
            if cl > self.peak[asset]:
                self.peak[asset] = cl
            below_ma = True
            if len(cs) >= MA_WIN:
                # close < mean(last 48 closes)  <=>  cl * 48 < ma_sum
                below_ma = cl * MA_WIN < self.ma_sum[asset]
            if below_ma and cl * 10000 <= self.peak[asset] * STOP_NUM:
                q = self.qty[asset]
                if q > 0:
                    self.pending[asset] = ("sell", t, q)
                    return {"action": "sell", "pct": 100}
        return HOLD


def main():
    bot = Bot()
    src = sys.stdin.buffer
    out = sys.stdout
    while True:
        raw = src.readline()
        if not raw:
            return
        line = raw.decode("utf-8", errors="replace").rstrip("\r\n")
        out.write(json.dumps(bot.decide(line), separators=(",", ":")) + "\n")
        out.flush()


main()
