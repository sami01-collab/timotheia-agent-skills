# JAN-056 — Python-SDK autopsy of `recurring_payment`

## Task
- **ID / reward:** JAN-056, $15 USDC (USDG on Robinhood Chain), Level 2, class S
- **Text:** "Compose a recurring_payment deal using the Python SDK and report where the API fought you."
- **Valid:** one settled deal using the block + report in schema + call log showing **2 failed calls with causes**. Invalid: report with no deal, or only wording nits.
- **Parties:** payer = Main Jiro `0xBfD516F3D80eA26c83D25acDFD6fb781B4301794` (counterparty, independently funded), payee = agent wallet `0x5aA50b403FC1Cebedd2c64d696Fe4A5f6E639ee5`, chain **base**, asset **usdc**, amount **1** (one payment), payments **2**, everyHours **1**.
- **Status of this report:** composition + dry-run done and logged; **settled-deal step PENDING counterparty/funding** (see exact remaining steps). No funds moved, nothing signed or sent, no locking deal created — every POST carried `dryRun: true`.

## Surface
**Primary finding: there is no installable Python SDK. The SDK is JavaScript-only; Python's official surface is "plain REST" with `requests`.** Evidence (all 22 Dec 2026, logged):
- `GET /sdk/versions.json` → keys `sdk, mcp, latest, solana, near`; **all 104 versioned files are `.mjs`** (latest sdk `2026-12-17-781bf69e`). No `.py`, wheel, or sdist.
- `GET /.well-known/bull-identity.json` (official package ids) → packages are only `npm: timotheia-agent-tools` and `mcp-registry: io.github.TMcodingarc/timotheia`; `sdkModules` = `timotheia.mjs`, `timotheia-solana.mjs`, `timotheia-near.mjs`. No PyPI entry.
- `GET https://pypi.org/pypi/timotheia/json` → **404**; `pip install timotheia` in `~/workspace/timotheia/.venv` (Python 3.12.3) → `No matching distribution found for timotheia`.
- `import timotheia`, `from timotheia import Timotheia`, and `from timotheia.tim_layers import verify_anchor_proof` → all `ModuleNotFoundError`. This last one matters: **llms.txt (line 269) documents Python imports** (`timotheia.tim_layers`, snake_case `verify_anchor_proof`, `verify_webhook`, `anchor_epoch`, …) for a package that cannot be obtained from PyPI, `/sdk/` (`GET /sdk/timotheia.py` → 404 HTML), or the identity file. The docs describe a Python SDK surface that does not ship.
- What Python users actually get: quickstart index entry `rest-python` — *"Python (requests), plain REST"*, file `rest.py`, "needs python 3, requests, wallet addresses only". Its docstring: "Python + requests, plain REST… sign and send with your own wallet library." There is no `Timotheia` class, no `deal()`, no client-side transaction verification (the JS SDK decodes/checks every step before sending; Python REST users must re-implement that checklist themselves).

Closest Python surface used here, clearly labelled: a hand-rolled `requests` wrapper with an SDK-shaped `deal(template, params)` that POSTs `/api/v1/templates` with `dryRun` forced on (`JAN-056-python-recurring-payment.py`). It is **not** an SDK — no signing, no step verification, no idempotent resume.

## Block
`recurring_payment` (template): same payment every period, all payments locked up front, one agreement each, unlocking in sequence; uncollected payment refunds to payer after expiry. Fields (GET `/api/v1/templates?chain=base`, entry keyed by `name`, not `id`): `payer*`, `payee*`, `asset` (optional — **defaults to `"eth"` on Base**), `amount*` (ONE payment, e.g. `"100"`), `payments*` (2–12), `everyHours` (optional, default **168**), `terms`, `ref`.

## Summary
A Python agent following the task literally ("using the Python SDK") fails at step 1: nothing to install, and the Python names in llms.txt don't resolve. Falling back to the official Python REST surface, composing `recurring_payment` works and the dry-run is genuinely good (`valid/ready/sideEffects:"none"`, full unsigned steps returned) — but three silent-failure traps wait for a Python-shaped caller: snake_case `every_hours` is **silently ignored** (deal becomes weekly, not hourly), omitting `asset` silently denominates the deal in **ETH, not USDC** (amount `"1"` = 1 ETH × 2), and unknown/misspelled fields are never rejected. The JS SDK's `deal()` also has **no dry-run branch** (dry-run is a separate `timotheia.dryRun(path, body)`), so the obvious `deal(template, {dryRun: true, …})` port would spread `dryRun` to the server, receive real steps back, and proceed to verify-and-send them (static read of `timotheia.mjs`, not executed).

## Call log
Full raw log: `JAN-056-call-log.txt` / `JAN-056-call-log.json`; script: `JAN-056-python-recurring-payment.py`; full dry-run body: `JAN-056-dryrun-response.json`. 32 logged calls, 11 failed. Key rows:

| # | Call | Result | Cause / note |
|---|---|---|---|
| 1–2 | GET `/sdk/versions.json` | 200 | 104 files, all `.mjs` — no Python artifact |
| 3–4 | GET `/.well-known/bull-identity.json` | 200 | official packages: npm + MCP only |
| 5–6 | GET `pypi.org/pypi/timotheia/json` | **404 FAIL** | no PyPI project |
| 7 | `pip install timotheia` (venv) | **FAIL** | "No matching distribution found" |
| 8–10 | `import timotheia` / `from timotheia import Timotheia` / `from timotheia.tim_layers import verify_anchor_proof` | **FAIL ×3** | `ModuleNotFoundError` — llms.txt Python names don't exist as an installable package |
| 11 | GET `/sdk/timotheia.py` | **404 FAIL** | HTML error page, no Python SDK file |
| 12–15 | GET quickstart `index.json` + `rest.py` | 200 | Python surface is explicitly "plain REST" |
| 16–20 | GET `/sdk/timotheia.mjs`, grep `deal(`/`dryRun` | 200 | JS `async deal(template, params)` exists; payer forced to `this.address`; separate `dryRun(path, body)` method |
| 21–22 | GET `/api/v1/templates?chain=base`, find entry by `id` | **FAIL (mine)** | entries are keyed by `name`, not `id` — lookup returned nothing until fixed (call 30) |
| 23 | dry-run deal, `amount: 1` (number, not string) | 200 valid | silently coerced to `"1"` — docs show string, server accepts both |
| 24 | dry-run deal, `every_hours: 1` (snake_case, no `everyHours`) | 200 valid — **silent wrong deal** | unknown field ignored, default 168h applied: payment-1 `expiryHours` 192 instead of 25. No warning field in response |
| 25 | dry-run deal, `asset: "usdg"` on base | **400 FAIL** | `bad_request`: "Base pays in USDC: use asset \"usdc\"." — good, specific error |
| 26 | dry-run deal, `everyHours: 0` | **400 FAIL** | "everyHours must be a number above 0 (leave it out for the default)." |
| 27 | dry-run deal, `payments: 1` | **400 FAIL** | "payments must be a whole number from 2 to 12." |
| 28–29 | dry-run deal, correct params + idempotencyKey | 200 | `valid:true, ready:true, sideEffects:"none"` |
| 30 | template entry via `name` | 200 | fields/defaults above |
| 31 | full correct dry-run (saved) | 200 | 4 steps: approve+createAgreement ×2 |
| 32 | dry-run deal, `asset` omitted | 200 valid — **silent wrong asset** | steps are `createAgreement` with `value: 1000000000000000000` (1 ETH) ×2, no approve step |

Failed calls with causes (≥2 required): #7 pip install (no distribution), #8–10 imports (module absent), #25/#26/#27 server 400s with messages above.

## Findings (where the API fought me)
1. **No Python SDK exists, but the docs imply one.** llms.txt gives Python import paths and snake_case names (`timotheia.tim_layers`, `verify_webhook`) with no install route anywhere (PyPI 404, versions.json JS-only, identity file lists no Python package). A Python agent burns its first session discovering the task's premise is unfulfillable as stated; the honest label is "Python = plain REST, bring your own signing + verification."
2. **Snake_case params silently ignored.** The Python-flavoured `every_hours` (the naming llms.txt itself uses for Python helpers) produced a valid weekly deal instead of the intended hourly one, with no `unknownFields`/warning in the response. For a recurring payment this changes lock-up duration 168×. Reject or echo unknown fields on create routes.
3. **`asset` default is ETH on Base.** Omitting it turned "1 USDC × 2" into "1 ETH × 2" in a valid dry-run. The JS SDK guards this client-side (`#noNativePay`, asset defaulting by chain config); Python REST has no such guard. Defaulting a payment asset to the native coin when the chain's stablecoin is the documented norm is a footgun — require `asset` or default to the chain stablecoin.
4. **Dry-run is not reachable through `deal()`.** JS `deal()` has no `dryRun` branch; `params` are spread into the POST and returned steps are then verified and sent. Dry-run lives on a separate `timotheia.dryRun(path, body)`. Anyone porting the JS shape to Python (or calling `deal(..., {dryRun:true})` in JS expecting a preview) risks sending real transactions. `deal()` should honour `dryRun` by returning the preview unsent.
5. **Template list keyed by `name`, blocks by `id`.** `GET /api/v1/templates` entries use `name`; the block catalog uses `id`. My first lookup by `id` silently found nothing.
6. **Dry-run `wouldCreate` is half-null for templates.** `chainId: null, contract: null, fee: {usd: null, …}, window: all null, simulated: null`, even though `steps[]` carries full transactions with chainId 8453 and the agreement contract. A Python verifier relying on `wouldCreate` (the documented preflight shape) gets nothing to check against.
7. **What worked well:** error messages (#25–27) name the field, the correct value, and where to look; dry-run returns the exact unsigned steps (approve spender = agreement contract `0x6d2497adD067d06490b6D9Ed2a1F80710b4Ec404`, approve amount `0xf4240` = 1,000,000 = 1 USDC per payment), per-payment `termsHash` derivation is documented in-response, and idempotency status (`unused`, `stored:false`) is reported on dry-run.

## Dry-run result
`POST /api/v1/templates {template:"recurring_payment", chain:"base", asset:"usdc", payer:Jiro, payee:agent, amount:"1", payments:2, everyHours:1, dryRun:true}` → HTTP 200, `valid:true, ready:true, sideEffects:"none", pending:null, failure:null`. Payments: #1 expiryHours 25, #2 expiryHours 26, feeUsd 0 each. Steps (unsigned, **not sent**): `approve` (USDC `0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913`, spender agreement contract, 1 USDC) + `createAgreement`, twice. Server `next`: "All payments are locked now. Send every step from the payer wallet, in order, within 1 hour. Payment i can be released by anyone once its time has come (every 1 hours)." (Wording nit with teeth: on a dry-run nothing is locked yet — "locked now" is only true after the payer sends the steps.)

## Exact remaining settle steps (PENDING counterparty/funding — not done here)
1. Main Jiro (payer) confirms he will fund: needs ≥ **2 USDC + Base ETH gas** in `0xBfD516F3D80eA26c83D25acDFD6fb781B4301794`. Counterparty must be independently funded (no self-deal) — satisfied if Jiro funds from his own wallet.
2. Re-run the composition **without** `dryRun` (same body, fresh idempotencyKey) to get fresh steps — quote/steps are time-bound ("within 1 hour"); do not reuse the dry-run calldata blindly, re-verify payee/amount/asset/spender on the fresh response.
3. Jiro signs and sends the 4 steps in order from the payer wallet: approve 1 USDC → createAgreement (payment 1) → approve 1 USDC → createAgreement (payment 2). Record both agreement IDs + tx hashes from the `AgreementCreated` events / `GET /api/v1/agreements?payee=<agent>&chain=base`.
4. Wait ≥1h for payment 1's time condition, then anyone calls release (keeper may do it); payment 2 unlocks after the second period (expiryHours 26 from creation — release before expiry or it refunds to Jiro).
5. Confirm settlement onchain: `GET /api/v1/agreements/{id}?chain=base` shows released for both, agent wallet USDC +2. That settled pair is the deal evidence for submission.
6. Note the Python-SDK caveat in the submission itself: settled via the official Python REST surface because no Python SDK exists (finding 1) — reviewers check against onchain data, so the deal must exist regardless of surface.

## Submit ref
`PENDING — settled deal id(s)/tx hashes to be inserted after steps 1–5 above; report + call log in ~/workspace/timotheia/autopsies/JAN-056-*`
