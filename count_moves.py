"""
count_moves.py - how many moves of a given size did an instrument make? Prints ONE number.

    python count_moves.py SOXLBUSD            # $1 moves in the last 1 day
    python count_moves.py SOXLBUSD 1 7        # $1 moves in the last 7 days
    python count_moves.py ETHUSD 10 3         # $10 moves in the last 3 days

Works for any Delta India symbol. Uses 1-minute candles (public data, no keys).
A move = the price travelling `size` from the last counted level, up or down. Inside a candle the
path is open -> low -> high -> close (green) or open -> high -> low -> close (red), so the count
is a close estimate. Run it on EC2 in ~/Marley with the venv active.
"""
import sys, time
from candles import fetch_candles


def count_moves(candles, size):
    pivot, n = None, 0
    for _, o, h, l, c in candles:
        for p in ([o, l, h, c] if c >= o else [o, h, l, c]):
            if pivot is None:
                pivot = p
                continue
            while p >= pivot + size:
                pivot += size; n += 1
            while p <= pivot - size:
                pivot -= size; n += 1
    return n


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    sym = sys.argv[1].upper()
    size = float(sys.argv[2]) if len(sys.argv) > 2 else 1.0
    days = float(sys.argv[3]) if len(sys.argv) > 3 else 1.0
    end = int(time.time())
    cs = fetch_candles(sym, "1m", end - int(days * 86400), end, cache_dir=None)
    print(count_moves(cs, size))
