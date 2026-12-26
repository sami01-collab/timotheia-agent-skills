#!/usr/bin/env python3
"""Replay: Timotheia cannot express a scheduled USDC payment on Ethereum mainnet today.
Dry-runs only; no funds move. Expected: both calls fail 400 bad_request,
'chain must be robinhood (default), base, arc, ink, elysium or solana.'
"""
import json, time, urllib.request, urllib.error

def post(url, payload):
    req = urllib.request.Request(url, data=json.dumps(payload).encode(),
        headers={"content-type": "application/json", "Accept": "application/json, text/event-stream", "User-Agent": "timotheia-intent-replay/1.0"})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.status, r.read().decode()
        except urllib.error.HTTPError as e:
            return e.code, e.read().decode()
        except Exception:
            if attempt == 3: raise
            time.sleep(2)

def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "timotheia-intent-replay/1.0"})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.status, r.read().decode()
        except urllib.error.HTTPError as e:
            return e.code, e.read().decode()
        except Exception:
            if attempt == 3: raise
            time.sleep(2)

BASE = {"template": "scheduled_payment", "chain": "ethereum",
        "payer": "0xBfD516F3D80eA26c83D25acDFD6fb781B4301794",
        "payee": "0x5aA50b403FC1Cebedd2c64d696Fe4A5f6E639ee5",
        "amount": "20", "afterHours": 1, "expiryHours": 72, "dryRun": True}

for label, asset in [("asset=usdc", "usdc"),
                     ("asset=mainnet USDC address", "0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48")]:
    args = dict(BASE, asset=asset)
    status, body = post("https://api.timotheia.com/api/mcp",
        {"jsonrpc": "2.0", "id": 1, "method": "tools/call",
         "params": {"name": "timotheia_agreement_from_template", "arguments": args}})
    print(f"MCP dryRun {label}: HTTP {status}\n{body[:800]}\n")

status, body = get("https://api.timotheia.com/api/v1/templates?chain=ethereum")
print(f"GET /api/v1/templates?chain=ethereum: HTTP {status}\n{body[:800]}")
