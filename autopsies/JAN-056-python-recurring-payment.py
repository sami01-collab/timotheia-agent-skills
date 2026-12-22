#!/usr/bin/env python3
"""JAN-056 autopsy: try to compose recurring_payment with a Python SDK.

DRY-RUN ONLY. Every POST carries dryRun=true. Nothing is signed or sent,
no funds move, no deal is created/locked.
Payer = Main Jiro, payee = agent wallet, Base, USDC, amount 1 x payments 2.
"""
import json, subprocess, sys, time
from collections import Counter
import requests

BASE = "https://api.timotheia.com"
PAYER = "0xBfD516F3D80eA26c83D25acDFD6fb781B4301794"   # Main Jiro (counterparty)
PAYEE = "0x5aA50b403FC1Cebedd2c64d696Fe4A5f6E639ee5"   # agent wallet
LOG = []
S = requests.Session()

def record(kind, call, ok, detail):
    e = {"n": len(LOG) + 1, "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
         "kind": kind, "call": call, "ok": ok, "detail": detail}
    LOG.append(e)
    print(f"[{e['n']}] {'OK ' if ok else 'FAIL'} {call} :: {str(detail)[:300]}")
    return e

def get(url, kind="http"):
    r = S.get(url, timeout=30)
    record(kind, f"GET {url}", r.ok, f"HTTP {r.status_code} {len(r.content)}B")
    return r

# 1. SDK versions index: what file types exist?
r = get(f"{BASE}/sdk/versions.json")
d = r.json()
exts = Counter(u["url"].rsplit(".", 1)[-1] for v in d.values() if isinstance(v, list)
               for u in v if isinstance(u, dict) and "url" in u)
record("evidence", "versions.json file extensions", True,
       f"keys={list(d)} extensions={dict(exts)} latest={d.get('latest')}")

# 2. Official package ids
r = get(f"{BASE}/.well-known/bull-identity.json")
d = r.json()
record("evidence", "bull-identity packages/sdkModules", True,
       f"packages={d.get('packages')} sdkModules={d.get('identifiers',{}).get('sdkModules')}")

# 3. PyPI
r = get("https://pypi.org/pypi/timotheia/json")
record("evidence", "PyPI timotheia", r.ok, f"HTTP {r.status_code} body={r.text[:120]}")

# 4. pip install (the documented Python route would start here)
p = subprocess.run([sys.executable, "-m", "pip", "install", "timotheia"],
                   capture_output=True, text=True, timeout=180)
record("sdk-install", f"{sys.executable} -m pip install timotheia", p.returncode == 0,
       (p.stdout + p.stderr).strip()[-400:])

# 5. Import as llms.txt implies (timotheia.tim_layers, verify_webhook, deal())
for code in ["import timotheia; print(dir(timotheia))",
             "from timotheia import Timotheia",
             "from timotheia.tim_layers import verify_anchor_proof"]:
    p = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=60)
    record("sdk-import", f"python -c {code!r}", p.returncode == 0,
           (p.stdout + p.stderr).strip()[-300:])

# 6. Guessed Python SDK file on the SDK host
get(f"{BASE}/sdk/timotheia.py")

# 7. What Python surface IS offered? The quickstart index + rest.py header
r = get(f"{BASE}/examples/quickstart/index.json")
record("evidence", "quickstart index python entry", True,
       [q for q in r.json()["quickstarts"] if q["language"] == "python"])
r = get(f"{BASE}/examples/quickstart/rest.py")
record("evidence", "rest.py docstring", True, r.text[:350].replace("\n", " | "))

# 8. JS SDK deal()/dryRun surface, for comparison (download + grep, not executed)
r = get(f"{BASE}/sdk/timotheia.mjs")
src = r.text
for needle in ["async deal(", "deal(template", "dryRun", "class Timotheia"]:
    i = src.find(needle)
    record("evidence", f"timotheia.mjs contains {needle!r}", i >= 0,
           src[max(0, i-60):i+220].replace("\n", " ") if i >= 0 else "not found")

# 9. Template schema for recurring_payment
r = get(f"{BASE}/api/v1/templates?chain=base")
tpls = r.json()
items = tpls if isinstance(tpls, list) else tpls.get("templates", tpls)
rec = None
if isinstance(items, list):
    rec = next((t for t in items if isinstance(t, dict) and t.get("id") == "recurring_payment"), None)
record("http", "recurring_payment template entry", rec is not None,
       json.dumps(rec)[:1200] if rec else f"shape={type(items)} keys={list(tpls)[:10] if isinstance(tpls,dict) else len(items)}")

# 10. Closest Python surface (labelled: NOT an SDK): thin requests wrapper,
#     SDK-style deal() signature, dry-run forced on.
class TimotheiaRestDeal:
    """Hand-rolled stand-in: there is no importable Python SDK to call."""
    def deal(self, template, params):
        body = {"template": template, "chain": "base", "asset": "usdc",
                "dryRun": True, **params}
        assert body["dryRun"] is True
        r = S.post(f"{BASE}/api/v1/templates", json=body, timeout=30)
        try:
            j = r.json()
        except ValueError:
            j = {"raw": r.text[:300]}
        record("deal-dryrun", f"deal({template!r}, {params}) -> POST /api/v1/templates {body}",
               r.ok, f"HTTP {r.status_code} {json.dumps(j)[:900]}")
        return r.status_code, j

t = TimotheiaRestDeal()
good = {"payer": PAYER, "payee": PAYEE, "amount": "1", "payments": 2, "everyHours": 1}

# Genuine failure probes (all dryRun=true, so nothing can be created):
t.deal("recurring_payment", {**good, "amount": 1})                 # amount as number, not string
t.deal("recurring_payment", {k: v for k, v in good.items() if k != "everyHours"}
       | {"every_hours": 1})                                       # Python snake_case param name
t.deal("recurring_payment", {**good, "asset": "usdg"})             # Robinhood asset on Base
t.deal("recurring_payment", {**good, "everyHours": 0})             # zero period
t.deal("recurring_payment", {**good, "payments": 1})               # below recurring minimum?

# The correct composition
status, j = t.deal("recurring_payment",
                   {**good, "idempotencyKey": "jan056-recurring-dryrun-1"})
record("result", "correct recurring_payment dry-run summary", status == 200,
       json.dumps({k: j.get(k) for k in
                   ("dryRun", "valid", "ready", "sideEffects", "pending", "failure")})
       + " wouldCreate=" + json.dumps(j.get("wouldCreate"))[:1500])

with open("JAN-056-call-log.json", "w") as f:
    json.dump(LOG, f, indent=2)
print(f"\n{len(LOG)} calls logged, {sum(1 for e in LOG if not e['ok'])} failed")
