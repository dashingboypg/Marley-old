"""Read-only look at what Delta tells us about a market. Places no orders, needs no keys.

    venv/bin/python delta_probe.py SOXLBUSD
"""
import json, sys, requests

BASE = "https://api.india.delta.exchange"
sym = sys.argv[1] if len(sys.argv) > 1 else "SOXLBUSD"


def get(path):
    try:
        r = requests.get(BASE + path, timeout=10, headers={"User-Agent": "superbot-probe", "Accept": "application/json"})
        try:
            return r.status_code, r.json()
        except ValueError:
            return r.status_code, r.text[:200]
    except Exception as e:
        return "error", str(e)


print("=== product", sym)
code, j = get(f"/v2/products/{sym}")
print("http", code)
p = j.get("result") if isinstance(j, dict) else None
if isinstance(p, dict):
    show = ("symbol", "state", "trading_status", "contract_type", "contract_value", "tick_size",
            "position_size_limit", "max_leverage_notional", "default_leverage", "launch_time",
            "settlement_time", "notional_type", "is_quanto", "underlying_asset")
    for k in show:
        if k in p:
            print(f"  {k}: {p[k]}")
    print("  disruption_reason:", p.get("disruption_reason"), "| description:", str(p.get("description"))[:100])
    print("  ALL FIELDS:", ", ".join(sorted(p)))
    for k, v in sorted(p.items()):
        if any(w in k.lower() for w in ("status", "mode", "reduce", "cancel", "halt", "notice", "message")):
            print(f"  [status-like] {k}: {v}")
else:
    print(j)

print()
print("=== ticker", sym)
code, j = get(f"/v2/tickers/{sym}")
print("http", code)
t = j.get("result") if isinstance(j, dict) else None
if isinstance(t, dict):
    print("  FIELDS:", ", ".join(sorted(t)))
    for k in ("oi_reduce_only_mode", "product_trading_status", "mark_price", "price_band", "tags", "oi_value_usd"):
        print(f"  {k}: {t.get(k)}")
else:
    print(j)

print()
print("=== is there a public announcements feed? (just trying a few addresses)")
for path in ("/v2/announcements", "/v2/notifications", "/v2/news", "/v2/status", "/v2/system_status"):
    code, j = get(path)
    text = json.dumps(j)[:160] if not isinstance(j, str) else j[:160]
    print(f"  {path}: http {code}  {text}")
