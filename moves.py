"""
moves.py - how much do SNXXBUSD / SOXLBUSD actually move, and what would a grid earn?

Run on EC2 (needs internet; public candle data, no keys):
    python moves.py SNXXBUSD SOXLBUSD --days 60 --lev 10

For each symbol it prints
  * daily range % (average, median, worst), from real candles
  * for several steps: grid cycles per day (one cycle = a lot bought one step lower
    and sold one step higher) and the profit per lot per day AFTER fees and GST
  * the same as % per month of the margin one lot needs at --lev leverage.

Cycles are counted along the price path: every up-leg of L units completes floor(L/step)
cycles on a grid that has a lot at each level. Path order inside a candle is assumed
open -> low -> high -> close (green) or open -> high -> low -> close (red).
This is an estimate from history, not a promise: real fills depend on queue position,
gaps and the price staying inside the grid.
"""
import argparse, statistics, time
from collections import defaultdict
from candles import fetch_candles, PROD, _http_get

GST = 1.18


def product(symbol):
    d = _http_get(f"{PROD}/v2/products/{symbol}", {}).get("result", {})
    return float(d.get("contract_value", 1)), float(d.get("tick_size", 0.01))


CLOSES_ONLY = False


def path(c):
    _, o, h, l, cl = c
    if CLOSES_ONLY:                       # ignore wicks: use the closing price only
        return [cl]
    return [o, l, h, cl] if cl >= o else [o, h, l, cl]


def day_stats(candles):
    days = defaultdict(lambda: [1e18, 0.0, None])
    for c in candles:
        d = c[0] // 86400
        days[d][0] = min(days[d][0], c[3]); days[d][1] = max(days[d][1], c[2])
        days[d][2] = c[1] if days[d][2] is None else days[d][2]
    rng = [100 * (hi - lo) / lo for lo, hi, _ in days.values() if lo > 0]
    last = {}
    for c in candles:
        last[c[0] // 86400] = c[4]
    ks = sorted(last)
    cc = [100 * abs(last[b] - last[a]) / last[a] for a, b in zip(ks, ks[1:]) if last[a] > 0]
    return rng, cc


def zigzag(candles, step):
    """Returns {day: completed_up_steps}. A step completes each time price rises `step`
    above the latest low after having been at least `step` lower earlier (swing logic)."""
    done = defaultdict(int)
    lo = hi = None
    state = 0              # 0 start, 1 rising, -1 falling
    for c in candles:
        day = c[0] // 86400
        for p in path(c):
            if lo is None:
                lo = hi = p; continue
            if state == 0:
                lo, hi = min(lo, p), max(hi, p)
                if p - lo >= step: state, hi = 1, p
                elif hi - p >= step: state, lo = -1, p
            elif state == 1:
                if p > hi:
                    # each full step above the swing low is one completed cycle leg
                    k = int((p - lo) // step) - int((hi - lo) // step)
                    done[day] += max(k, 0); hi = p
                elif hi - p >= step:
                    state, lo = -1, p
            else:
                if p < lo: lo = p
                elif p - lo >= step:
                    state, hi = 1, p
    return done


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("symbols", nargs="+")
    ap.add_argument("--days", type=int, default=60)
    ap.add_argument("--res", default="5m")
    ap.add_argument("--lev", type=float, default=10, help="leverage you set on Delta")
    ap.add_argument("--maker-fee", type=float, default=0.0002, help="per side, before GST")
    ap.add_argument("--steps", default="0.5,1,1.5,2,3", help="grid steps in %% of price")
    ap.add_argument("--closes", action="store_true", help="count moves on closing prices only (ignores wicks)")
    a = ap.parse_args()
    global CLOSES_ONLY
    CLOSES_ONLY = a.closes
    end = int(time.time()); start = end - a.days * 86400
    for sym in a.symbols:
        cv, tick = product(sym)
        cs = fetch_candles(sym, a.res, start, end)
        if len(cs) < 100:
            print(sym, "not enough candles"); continue
        px = cs[-1][4]; rng, cc = day_stats(cs); nd = len({c[0] // 86400 for c in cs})
        print(f"\n=== {sym}  price {px}  contract_value {cv}  ({nd} days of {a.res} candles)")
        print(f"1 lot = {cv*px:.2f} USD notional, margin at {a.lev:g}x = {cv*px/a.lev:.3f} USD")
        print(f"daily high-low range: avg {statistics.mean(rng):.1f}%  median {statistics.median(rng):.1f}%"
              f"  worst {max(rng):.1f}%  best {min(rng):.1f}%")
        print(f"close-to-close daily change: median {statistics.median(cc):.1f}%  avg {statistics.mean(cc):.1f}%"
              f"  worst {max(cc):.1f}%   (a big gap between range and close-to-close means wicks)")
        print(f"days with range over 15%: {sum(1 for r in rng if r > 15)} of {len(rng)};  over 30%: {sum(1 for r in rng if r > 30)}")
        fee_side = a.maker_fee * GST
        print(f"fee {fee_side*100:.4f}% per side incl. GST  -> round trip {2*fee_side*100:.4f}% of notional")
        print(f"{'step%':>6} {'step$':>8} {'cycles/day':>10} {'net$/lot/day':>13} {'%/month on margin':>18}")
        for sp in [float(x) for x in a.steps.split(",")]:
            step = round(px * sp / 100 / tick) * tick
            if step <= 0: continue
            d = zigzag(cs, step); n = max(nd, 1)
            cyc = sum(d.values()) / n
            gross = step * cv
            fee = 2 * fee_side * px * cv
            net = cyc * (gross - fee)
            margin = cv * px / a.lev
            print(f"{sp:6.2f} {step:8.3f} {cyc:10.1f} {net:13.4f} {100*net*30/margin:17.0f}%")
    print("\nCycles/day is for a grid with a lot at every level. Profit per day scales with the number"
          "\nof lots per level. It assumes the price stays inside the grid; it ignores funding.")


if __name__ == "__main__":
    main()
