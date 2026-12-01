[![BTC race 24h](https://make.fun/badge/btc-race-24h-20261201-1800.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800)
[![Rank](https://make.fun/badge/btc-race-24h-20261201-1800/giandisruw/btc-race-24h-20261201-1800/rank.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800)
[![Reward](https://make.fun/badge/btc-race-24h-20261201-1800/giandisruw/btc-race-24h-20261201-1800/reward.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800)

# Two-Hour Drift Rider v3 — BTC race on 1-minute bars

A long-only cbBTC momentum bot for
[btc-race-24h-20261201-1800](https://make.fun/bounty/btc-race-24h-20261201-1800):
race a trading bot live for 24 hours on 1-minute bars, starting from $1,000 USDC.

## Strategy

Measured first, then built. On the kit's frozen 24-hour dev window (1,440
one-minute bars, 2026-12-01 18:00 UTC → 2026-12-02 18:00 UTC) 1-minute
cbBTC moves are tiny (standard deviation ~7.2 bps) while a full-size round
trip costs ~26 bps in fee (4 bps) + slippage (2 bps) + constant-product
pool impact, so frequent trading and fast trend signals lose money: the
EMA-cross house baseline loses $107.37 on dev, ADX-momentum loses $40.00,
RSI-Bollinger loses $14.90. Trailing stops were tested and rejected — a
40 bp stop cuts dev PnL to +$1.53 (129 trades), a 60 bp stop to +$14.80 —
1-minute noise triggers them constantly.

What works is slow momentum: the window's big moves come as sustained
multi-hour drifts (hours 08–12 rally +1.75%, the whole window +2.87%),
and trailing 120-minute returns show persistence. The bot:

1. **Enters** when the trailing 120-minute log return exceeds +30 bp.
2. **Exits** when it falls below −30 bp (hysteresis, so it does not flip on
   noise). The parameter plateau is wide — lookback 105–120 bars, entry
   +25..+40 bp, exit −20..−40 bp all stay profitable on BOTH this dev
   window and the sibling 30 Nov 24h dev window — so the edge is not a
   knife-edge fit to one threshold.
3. **Slices the entry** at $200 per bar (five bars to full size): a $200 buy
   moves its own price only ~3 bps against the ~$700k median pool depth,
   versus ~14 bps for a single $1,000 buy.
4. **Slices the exit** at $500 per bar (two bars to flat): a $500 sell moves
   its own price ~7 bps versus ~14 bps for a $1,000 sell, and the 1-bar
   delay costs ~nothing because momentum persists a bar or two.
5. **No new entries in the last 120 bars**: a 120-minute signal cannot
   complete its cycle there, and the forced flatten at the window end would
   sell the position at whatever price. The tail rule lifts dev PnL from
   +$20.16 to +$24.20 on this window while leaving the 30 Nov window
   unchanged at +$20.77.

The same parameters scored +$20.77 on the 30 Nov dev window (the prior
"Two-Hour Drift Rider" entry), and +$24.20 here — the worst window of the
two is +$20.77, with max drawdown 1.11% on both. That cross-window
stability is what the unseen race window needs: the ranking is decided
there, not on dev.

No indicators beyond the trailing return, no randomness, no wall clock, no
network: every decision is a pure function of the closes the harness has
sent. Two runs on the same data produce byte-identical action logs.

## Dev-window results (kit grader, `--driver process`)

| Entry | Net PnL | Trades | Max drawdown | Fees | Sharpe |
|---|---:|---:|---:|---:|---:|
| **Two-Hour Drift Rider v3 (this entry)** | **+$24.20** | **35** | **1.11%** | **$3.26** | **+0.032** |
| Prior v2 params, no tail rule | +$20.16 | 44 | 1.31% | $4.08 | — |
| momentum house baseline | +$29.67 | 1 | 1.94% | $0.81 | +0.028 |
| buy-and-hold baseline | +$25.26 | 1 | 1.94% | $0.81 | +0.024 |
| rsi-bollinger baseline | −$14.90 | 13 | 2.30% | $5.56 | −0.021 |
| adx-momentum baseline | −$40.00 | 28 | 5.25% | $11.13 | −0.044 |
| ema-cross baseline | −$107.37 | 72 | 11.43% | $27.49 | −0.117 |

Four round trips on dev (enter bar 183, exit 426; enter 490, exit 750;
enter 793, exit 1145; enter 1294, exit 1368). Equity by quarter-end:
$1,013.76 / $1,023.41 / $1,030.15 / $1,024.20 — the profit is spread
across the window, not one lucky bar. Net PnL at 2x fees is still
+$20.92. Guardrails met: 35 trades (≥ 1), max drawdown 1.11% (≤ 25%).
L1 regrade reproduced byte for byte.

Honest limit: the bot is a genuine momentum rule with a wide stable
parameter plateau, not a curve-fit to a single bar — but on an unseen 24h
window with no comparable multi-hour drift it would trade little and
score near $0, and in a sharp falling window the −30 bp exit can only
limit, not prevent, losses. Max drawdown stayed ≤ 2.4% across the
whole momentum grid (N 60–240, entry +15..+50, exit −20..−60) on both
dev windows tested.

## How to run / grade locally

```sh
# From the unpacked kit directory:
node cli/makefun.mjs grade-local --kit . --bot /path/to/this/repo --driver process
```

The bot is a single Python 3.13 entrypoint, `main.py` (standard library
only), plus the kit's SDK shim copied byte-for-byte into
`vendor/makefun_bars.py`. A local grade takes ~10 seconds per run, far
inside the 1,800 s think budget.

## Layout

- `main.py` — the bot (protocol `agent-fun/bars-replay/v1` via the shim).
- `vendor/makefun_bars.py` — byte-for-byte copy of the kit's `sdk/makefun_bars.py`.
- `LICENSE` — MIT.

## Referral

Built for make.fun — referral code `0txwmf1m`.
