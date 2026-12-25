"""
Cancel pending (open) orders for ONE symbol. Positions are never touched.

    python cancel_orders.py BhavuSox SOXLBUSD --live            # only lists what it would cancel
    python cancel_orders.py BhavuSox SOXLBUSD --live --yes      # cancels them

Keys come from the AWS secret (API_Key / API_Secret). Add --only-buys or --only-sells to limit it.
"""
import argparse, sys
from superbot_run import load_secret
from delta_adapter import DeltaClient, DeltaError, PROD, TESTNET


def open_orders(client, product_id):
    out, after = [], None
    while True:
        params = {"product_ids": product_id, "states": "open,pending", "page_size": 100}
        if after:
            params["after"] = after
        res = client.request("GET", "/v2/orders", params)
        out += res.get("result", [])
        after = (res.get("meta") or {}).get("after")
        if not after or not res.get("result"):
            return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("secret"); ap.add_argument("symbol")
    ap.add_argument("--region", default="ap-south-1")
    ap.add_argument("--live", action="store_true")
    ap.add_argument("--yes", action="store_true", help="actually cancel (default only lists)")
    ap.add_argument("--only-buys", action="store_true")
    ap.add_argument("--only-sells", action="store_true")
    a = ap.parse_args(argv)
    key, sec, _ = load_secret(a.secret, a.region)
    client = DeltaClient(key, sec, PROD if a.live else TESTNET)
    pid = client.request("GET", f"/v2/products/{a.symbol}")["result"]["id"]
    orders = open_orders(client, pid)
    if a.only_buys:
        orders = [o for o in orders if o.get("side") == "buy"]
    if a.only_sells:
        orders = [o for o in orders if o.get("side") == "sell"]
    print(f"{a.symbol}: {len(orders)} open order(s)")
    for o in orders:
        print(f"  {o.get('side'):4} {o.get('size')} lots @ {o.get('limit_price')}  id {o.get('id')}")
    if not orders or not a.yes:
        if orders:
            print("Nothing cancelled. Add --yes to cancel the orders listed above.")
        return 0
    done = failed = 0
    for o in orders:
        try:
            client.request("DELETE", "/v2/orders", body={"id": int(o["id"]), "product_id": pid})
            done += 1
        except DeltaError as e:
            failed += 1
            print(f"  could not cancel {o.get('id')}: {e}")
    left = len(open_orders(client, pid))
    print(f"cancelled {done}, failed {failed}, still open now: {left}")
    return 1 if failed or left else 0


if __name__ == "__main__":
    sys.exit(main())
