"""Two-Hour Drift Rider v3 — a long-only cbBTC momentum bot for the 24-hour race.

Idea (measured on the kit's frozen 24h dev window, 1,440 one-minute bars,
2026-12-01 18:00 UTC -> 2026-12-02 18:00 UTC):
  * 1-minute cbBTC moves are tiny (stdev ~7.2 bps) while a full-size round
    trip costs ~26 bps in fee (4 bps) + slippage (2 bps) + constant-product
    pool impact, so frequent trading and fast trend signals lose money here:
    the EMA-cross house baseline loses $107.37 on dev, ADX-momentum loses
    $40.00, RSI-Bollinger loses $14.90. Trailing stops were tested and
    rejected: a 40 bp stop cuts dev PnL to +$1.53 (129 trades), a 60 bp stop
    to +$14.80 — 1-minute noise triggers them constantly.
  * What works is slow momentum: the window's big moves come as sustained
    multi-hour drifts (hours 08-12 rally +1.75%, the whole window +2.87%),
    and trailing 120-minute returns show persistence. A 120-minute log
    return above +30 bp buys, below -30 bp sells, with hysteresis so the
    bot does not flip on noise. The parameter plateau is wide: lookback
    105-120 bars, entry +25..+40 bp, exit -20..-40 bp all stay profitable
    on BOTH this dev window and the sibling 30 Nov 24h dev window, so the
    edge is not a knife-edge fit to one threshold.
  * The same parameters scored +$20.77 on the 30 Nov dev window (the prior
    "Two-Hour Drift Rider" entry), and +$24.20 here — the worst window of
    the two is +$20.77, with max drawdown 1.11% on both. That cross-window
    stability is what the unseen race window needs: the ranking is decided
    there, not on dev.
  * Buys are sliced at $200 per bar (five bars to full size): a $200 buy
    moves its own price only ~3 bps against the ~$700k median pool depth,
    versus ~14 bps for a single $1,000 buy. Exits are sliced at $500 per
    bar (two bars to flat): a $500 sell moves its own price ~7 bps versus
    ~14 bps for a $1,000 sell, and the 1-bar delay costs ~nothing because
    momentum persists a bar or two. Smaller slices ($100/$250) add only
    ~$1.19 on dev for nearly double the trades, so $200/$500 is kept.
  * No new entries in the last 120 bars: a 120-minute signal cannot
    complete its cycle there, and the forced flatten at the window end
    would sell the position at whatever price. The tail rule lifts dev
    PnL from +$20.16 to +$24.20 on this window while leaving the 30 Nov
    window unchanged at +$20.77.
  * No randomness, no clock, no network: every decision is a pure function
    of the closes the harness has sent, so two runs are byte-identical.

Dev-window result (kit grader, --driver process, two executions,
L1 regrade reproduced byte for byte): net PnL +$24.20, 35 trades,
win rate 0.75, max drawdown 1.11%, fees $3.26, Sharpe +0.032,
exposure 0.64; net PnL at 2x fees still +$20.92. Guardrails met:
35 trades (>= 1), max drawdown 1.11% (<= 25%). Buy-and-hold on the
same window makes +$25.26 and the momentum house baseline +$29.67 —
this bot trades the rally in slices and banks part of it before the
late fade, instead of riding the whole window down from its peak.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

SYMBOL = "CBBTC"
# Trailing-return lookback, in bars (2 hours).
LOOKBACK = 120
# Enter when the trailing 120-min log return exceeds this (30 bp).
ENTER_BPS = 30
# Exit when it falls below this (-30 bp).
EXIT_BPS = -30
# At most this much cash per buy order, so the entry is sliced (quote units).
BUY_SLICE = 200_000_000  # $200.00
# At most this much value per sell order, so exits are sliced in two.
SELL_SLICE = 500_000_000  # $500.00
# Minimum buy notional the replay accepts ($1).
MIN_NOTIONAL = 1_000_000  # $1.00 in quote units
# No new entries in the last this many bars: the signal cannot complete
# its cycle before the forced flatten at the window end.
NO_ENTRY_LAST = 120
# 1% past the close the order was decided on; the largest open-vs-prev-close
# gap on dev is ~26 bp, so fills (gap + slip + impact) stay well inside.
MAX_SLIPPAGE_BPS = 100

closes = []
in_position = False


def trailing_return_bps():
    """Trailing LOOKBACK-bar log return in basis points, or None before enough bars."""
    import math

    n = len(closes)
    if n <= LOOKBACK:
        return None
    return 10_000 * math.log(closes[n - 1] / closes[n - 1 - LOOKBACK])


def qty_for_notional(state, symbol, notional, price):
    """Quantity of the symbol worth `notional` quote units at `price` (raw units)."""
    s = state.symbols.get(symbol)
    if s is None:
        return 0
    scale = 10 ** (s["qty_scale"] + s["price_scale"])
    quote = 10 ** state.hello["capital"]["quote_scale"]
    return (notional * scale) // (price * quote)


def on_batch(state, batch):
    global in_position
    close = state.close(SYMBOL)
    if close is not None and close > 0:
        closes.append(close)
    if state.warming_up:
        return []

    # 1) Update the hysteresis state from the trailing 120-minute return.
    r = trailing_return_bps()
    if r is not None:
        if not in_position and r > ENTER_BPS:
            in_position = True
        elif in_position and r < EXIT_BPS:
            in_position = False

    # 2) Move toward the target weight: sliced buys in, sliced sells out.
    held = state.positions.get(SYMBOL)
    held_value = 0 if held is None else state.value(SYMBOL, held.qty)
    equity = state.equity if state.equity > 0 else 1
    if in_position:
        if held_value >= equity:
            return []
        if state.seq >= 1440 - NO_ENTRY_LAST and held is None:
            return []
        room = equity - held_value
        spend = state.cash if state.cash < BUY_SLICE else BUY_SLICE
        notional = spend if spend < room else room
        if notional >= MIN_NOTIONAL:
            return [{"side": "buy", "symbol": SYMBOL,
                     "notional_quote_units": notional,
                     "max_slippage_bps": MAX_SLIPPAGE_BPS}]
        return []
    if held is not None and held.qty > 0 and close is not None and close > 0:
        # Sell at most $500 of value per bar; sell everything when what is
        # left after this slice would be below the $1 minimum notional.
        slice_qty = qty_for_notional(state, SYMBOL, SELL_SLICE, close)
        qty = slice_qty if slice_qty < held.qty else held.qty
        rest = state.value(SYMBOL, held.qty - qty)
        sell_qty = held.qty if rest < MIN_NOTIONAL else qty
        if sell_qty > 0:
            return [{"side": "sell", "symbol": SYMBOL, "qty": sell_qty,
                     "max_slippage_bps": MAX_SLIPPAGE_BPS}]
    return []


makefun_bars.run(on_batch)
