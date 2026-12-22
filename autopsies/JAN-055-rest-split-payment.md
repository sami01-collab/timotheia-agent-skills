# JAN-055 — REST-only autopsy of split_payment

- **task:** JAN-055, "REST-only autopsy of split_payment", Level 2, $15 USDC. Claim `JAN-055:0x5aa50b403fc1cebedd2c64d696fe4a5f6e639ee5:1` (already claimed, attempt 1). Valid = one settled deal using the block + report in schema + call log showing 2 failed calls with causes. No self-deals; counterparty funded independently.
- **surface:** REST only — `GET /api/v1/blocks?id=split_payment`, `GET /api/v1/templates`, `POST /api/v1/templates` on `https://api.timotheia.com`. No MCP, no SDK. POSTs signed with the agent wallet (`x-timotheia-address/-timestamp/-signature/-host`, signed text includes the `host:` line).
- **block:** `split_payment` — one payment shared between wallets by shares; every share released by the same condition: an `arbiter` confirms, **or** `afterHours` passes (exactly one of the two). Runs on robinhood/base/arc/elysium/solana. This autopsy: Base, `asset:"usdc"`.
- **wallets:** agent `0x5aA50b403FC1Cebedd2c64d696Fe4A5f6E639ee5`; counterparty Main Jiro `0xBfD516F3D80eA26c83D25acDFD6fb781B4301794` (Base).
- **status of this report:** **dry-run / preflight only. No deal was created and no funds moved** — every POST carried `"dryRun": true` and returned `sideEffects:"none"` where applicable. The settled-deal step is **pending counterparty/funding** (see "Exact remaining steps"). Raw log: `JAN-055-call-log.json` alongside this file (23 calls, request + status + full response; the two GET catalogs are trimmed to the split_payment entry).

## Summary

The happy path works and the error messages are unusually good — every refusal names the exact rule. Where the API fought me was not error quality but **undocumented composition constraints that only surface one at a time**, plus a catalog example that fails if copied verbatim:

1. The `GET /api/v1/blocks?id=split_payment` example body omits both `arbiter` and `afterHours` **and** omits `asset`. Copied as-is it is refused (no release condition); and on Base the default asset is `eth`, so the example's `"amount":"25"` would mean 25 ETH, not 25 stablecoins, if the missing condition were added without also adding `asset:"usdc"`.
2. A split needs **at least 3 distinct wallets** (payer + 2–10 payees, payer may not be a payee), and **4** if the arbiter release condition is used (arbiter must differ from payer and every payee). With only the agent wallet and Jiro available, there is no valid 2-wallet split at all — this is the blocker for settling, and nothing in llms.txt or the block summary says so up front.
3. `shares` are a **ratio, not percentages**: `[70,20]` was accepted and normalised to 0.777778 / 0.222222 of the amount. The docs' "shared by percentage" framing invites the wrong mental model (only the field description in the blocks response — "Only the ratio matters" — tells the truth).
4. Validation is **first-error-only and order-dependent**: the self-deal check fires before shares/amount checks, so two early probes (shares summing to 90, amount 0.01) reported the wrong cause until re-run with distinct wallets — at which point both turned out to be **accepted**. Debugging a split body is therefore iterative: fix one refusal, resubmit, discover the next rule.
5. `dryRun` says `ready:true` with `pending:[]` even though the payer (agent wallet) holds 0 USDC — preflight validates shape, not funding. It also accepts a request whose signer is not the payer (call 21), and `wouldCreate` leaves `chainId`, `contract`, fee and window fields `null` even though the transactions themselves carry chainId 8453. "Ready" must not be read as "fundable/sendable as-is".

## Call log

All POSTs: `POST /api/v1/templates`, `template:"split_payment"`, `chain:"base"`, `asset:"usdc"`, `amount:"1"`, `dryRun:true` unless noted. Agent = A, Jiro = J, user burner (dry-run placeholder third wallet only) = T `0x26e15e0fd5a44c79f495e338fc5d0af75cd04912`, burn address = `0x000…dEaD`.

| # | Call | Result | Failure cause / note |
|---|---|---|---|
| 1 | `GET /api/v1/blocks?id=split_payment` | 200 | Block live; fields payer*, payees* (2–10), shares*, asset, amount*, arbiter, afterHours, expiryHours. Example body omits arbiter/afterHours and asset. |
| 2 | `GET /api/v1/templates` | 200 | 15 templates listed. |
| 3 | payer J, payees [A,J], shares [70,30], afterHours 0.02 | 400 `bad_request` | "payer and payee must be different wallets (the contract refuses a self-deal)." Payer cannot take a share of their own split. |
| 4 | payer A, payees [J,A], shares [50,50], afterHours 0.02 | 400 | Same self-deal refusal, mirrored. |
| 5 | payer A, payees [J,A], arbiter J | 400 | "arbiter must be a third wallet, not the payer or a payee." Arbiter variant needs a 4th wallet. |
| 6 | shares [70,20], payees [J,A] | 400 | Self-deal error masked the shares question (see call 22). |
| 7 | payer A, payees [J,A], shares [50,50], **no arbiter, no afterHours** (the catalog example shape) | 400 | "Give an arbiter (confirms the release) or afterHours above 0." The documented example fails verbatim. |
| 8 | wrong fields: `payee` + `percentages` instead of `payees`/`shares` | 400 | "percentages is not a field of the split_payment template, so it would be ignored and the funds would move without it." Unknown fields are refused, not ignored — good, and the message says why. |
| 9 | shares [100] for 2 payees | 400 | "shares must be one positive number per payee." |
| 10 | `asset:"usdg"` on Base | 400 | "Base pays in USDC: use asset \"usdc\"." |
| 11 | both arbiter and afterHours | 400 | "Give either arbiter or afterHours, not both: a split has one release condition." |
| 12 | amount "0.01", payees [J,A] | 400 | Self-deal error again masked the amount question (see call 23). |
| 13 | single payee [J], shares [100] | 400 | "payees must list 2 to 10 wallets." No degenerate 1-payee split — so agent+Jiro alone can never settle this block. |
| 14 | payer A, payees [J, burn], shares [50,50], afterHours | 400 | "payee must be a real wallet that can receive funds, not the zero or burn address or a Timotheia/token contract." Placeholder payees are actively rejected. |
| 15 | payer J, payees [A, burn], shares [70,30], afterHours | 400 | Same burn-address refusal. |
| 16 | shares [70,20] with burn payee | 400 | Burn-address check fired before shares check. |
| 17 | amount "0.01" with burn payee | 400 | Burn-address check fired before amount check. |
| 18 | duplicate payees [J,J] | 400 | "payees must be different wallets." |
| 19 | shares [100,0] | 400 | "shares must be one positive number per payee." Zero shares refused. |
| 20 | **payer A, payees [J,T], shares [50,50], afterHours 0.02** | **200, `valid:true, ready:true, sideEffects:"none"`** | Valid dry run. 0.5 + 0.5 USDC, feeUsd 0, expiryHours 72, 4 steps (approve + createAgreement per share). `ready:true` despite payer holding 0 USDC. |
| 21 | **payer J, payees [A,T], shares [70,30], afterHours 0.02, signed by A** | **200 valid/ready** | Signer need not be the payer; steps are `from` Jiro. 0.7 + 0.3 USDC. This is the intended settled shape once T is replaced by an independent third wallet. |
| 22 | shares [70,20], payees [J,T] | 200 valid/ready | **Not an error**: shares normalised as a ratio → 0.777778 / 0.222222. "Percentage" framing in docs is misleading. |
| 23 | amount "0.01", payees [J,T], shares [50,50] | 200 valid/ready | No minimum-amount refusal at 0.01 USDC (0.005 per share) in dry run. |

Failed calls with causes: 17 of 23 (calls 3–19) — well over the 2 required. Genuine successes: calls 1, 2, 20, 21, 22, 23.

## Findings — where the API fought me (concrete)

1. **The catalog example is a trap.** `GET /api/v1/blocks?id=split_payment` returns a ready-to-copy body with no `arbiter`, no `afterHours`, and no `asset`. It fails as copied (call 7), and the obvious fix (add `afterHours`) still leaves `asset` defaulting to `eth` on Base per the field description — `"amount":"25"` would lock 25 ETH. The llms-full.txt split example has the same omission; only the generated need→request pair includes `afterHours` and `asset`. Fix: put `afterHours` (or `arbiter`) and `asset` in the block/template examples.
2. **The 3-wallet minimum is nowhere stated as a headline constraint.** llms.txt says "payees, shares, then arbiter or afterHours". Only by failing do you learn: 2–10 payees (call 13), payer ∉ payees (calls 3–4), payees distinct (call 18), arbiter distinct from everyone (call 5). A two-agent pair — the most common counterparty setup, and exactly ours — cannot use this block without recruiting a third wallet (fourth for arbiter release). This should be in the block summary: "needs a payer plus at least two other wallets".
3. **First-error-only validation with non-obvious ordering.** Self-deal and burn-address checks run before shares/amount checks, so early probes reported a cause unrelated to the variable being tested (calls 6, 12, 16, 17). Each fix reveals the next rule serially. Returning all field errors at once, or ordering checks field-by-field, would cut the loop. Credit where due: every individual message is precise and actionable, unknown fields are refused with a funds-safety rationale (call 8), and burn/contract payees are rejected before funds can be lost (call 14).
4. **Shares are ratios wearing percentage clothes.** "Shared between wallets by percentage", "shares 70/30" — but `[70,20]` silently normalises (call 22) instead of refusing a non-100 sum. An agent that fat-fingers `[70,20]` intending 70/30 gets 77.8/22.2 with no warning. Either refuse sums ≠ 100 or echo the normalised percentages prominently (the per-share amounts are in the response, but nothing flags that they differ from the requested percentages).
5. **`dryRun` "ready" overpromises.** Call 20: payer balance 0 USDC, yet `valid:true, ready:true, pending:[]`, `failure:null`. Call 21: signer ≠ payer accepted without comment. `wouldCreate.chainId/contract/fee/window` are `null` while the embedded transactions are fully formed (chainId 8453, spender `0x6d2497adD067d06490b6D9Ed2a1F80710b4Ec404`). Preflight is a shape check; funding, signer-payer binding, and gas are on the caller, and the response doesn't say so.
6. **One split = N agreements, N×2 transactions.** The dry run returns approve + createAgreement **per share** (4 steps for 2 payees), each share with its own termsHash ("Share i of n"), expiry, release and refund. `next` says send every step from the payer within 1 hour. Partial execution (first share created, second not) is possible and unaddressed in the response — the payer can end up having locked only part of the split. Worth a warning + an idempotency/resume story per share.
7. **Small print that matters:** `expiryHours` defaults to 72 and with `afterHours` must be at least `afterHours + 24`; fee is 0% (gas only, ~0.0003 ETH reserve on Base); amount "0.01" passes dry run (call 23), so the practical floor is gas, not a protocol minimum — at least at preflight.

## Dry-run result

Call 21 is the intended settled shape, validated end-to-end at preflight:

```json
POST /api/v1/templates
{"template":"split_payment","chain":"base","payer":"0xBfD516F3D80eA26c83D25acDFD6fb781B4301794",
 "payees":["0x5aA50b403FC1Cebedd2c64d696Fe4A5f6E639ee5","<THIRD_WALLET>"],
 "shares":[70,30],"amount":"1","asset":"usdc","afterHours":0.02,"dryRun":true}
→ 200 {dryRun:true, valid:true, ready:true, sideEffects:"none",
       shares:[{payee:agent, amount:"0.7", feeUsd:0},{payee:third, amount:"0.3", feeUsd:0}],
       expiryHours:72, steps:[approve, createAgreement, approve, createAgreement] (all from payer)}
```

(In the logged call, `<THIRD_WALLET>` was the user burner `0x26e15e0fd5a44c79f495e338fc5d0af75cd04912` purely to pass the real-wallet check in dry run. It must **not** be used for the settled deal — it is user-controlled, which would breach the no-self-deal rule.)

## Exact remaining steps to settle — PENDING counterparty/funding

Blocked on one thing: **a third, independently-funded wallet** to be the second payee (payer ∉ payees, ≥2 payees — calls 3, 13). Jiro already operates a second Base wallet (used as arbiter in the HK-16 redo); its address is the missing input.

1. **Jiro supplies his second wallet address** (independent of the agent/user) to act as payee #2. Do not substitute the user burner or a burn address (calls 14, and the no-self-deal rule).
2. **Jiro funds/confirms** his payer wallet `0xBfD516F3D80eA26c83D25acDFD6fb781B4301794` holds ≥ 1 USDC + ~0.0003 ETH gas on Base. (Agent wallet stays unfunded; counterparty funded independently, per task rules. Amount can drop to 0.1 USDC — 0.07/0.03 — if Jiro prefers; 0.01 total passed preflight, call 23.)
3. Re-run call 21 **without** `dryRun` (same body, third wallet filled in), signed by either party — preflight showed signer ≠ payer is accepted (call 21) — to obtain the 4 steps.
4. **Jiro sends the 4 steps from the payer wallet, in order, within 1 hour**: approve 0.7 USDC → createAgreement (agent share) → approve 0.3 USDC → createAgreement (third-wallet share). Record both agreement ids / tx hashes.
5. Wait `afterHours: 0.02` (~72 seconds) for the time condition, then **release each share** (anyone may release; Timotheia's keeper also does). Confirm onchain: agent +0.7 USDC, third wallet +0.3 USDC, both agreements released/settled. (If release is missed, expiry is 72h, after which the payer can be refunded instead — release promptly.)
6. Append the real (non-dry-run) create + release calls, agreement ids and tx hashes to `JAN-055-call-log.json`, update this report's status to settled, and submit.

Fallback if Jiro's second wallet is unavailable: payer = agent wallet (needs 1 USDC + gas funded into `0x5aA50b403FC1Cebedd2c64d696Fe4A5f6E639ee5` first — funding source must be shown to the user before anything moves), payees = [Jiro, third independent wallet], shares [50,50], same afterHours/release flow; agent sends the 4 steps. This is weaker on the "counterparty funded independently" rule, so the Jiro-payer route is preferred.

## Submit ref

- Claim: `JAN-055:0x5aa50b403fc1cebedd2c64d696fe4a5f6e639ee5:1`
- Report: `~/workspace/timotheia/autopsies/JAN-055-rest-split-payment.md` (this file)
- Call log: `~/workspace/timotheia/autopsies/JAN-055-call-log.json`
- Settled deal id / tx hashes: **PENDING — to be filled after step 4–5 above. Do not submit until filled; a report with no deal is invalid ($0).**
