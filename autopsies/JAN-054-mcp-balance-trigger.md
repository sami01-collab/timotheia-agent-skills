# JAN-054 — MCP-only autopsy of `balance_trigger`

- **Task:** JAN-054 ($15) — "MCP-only autopsy of balance_trigger: compose it with MCP tools only, report where the API fought you." Valid = one settled deal using the block + a report in schema + call log showing 2 failed calls with causes. Invalid = no deal, or only wording nits.
- **Surface:** Remote MCP only — `https://api.timotheia.com/api/mcp` (Streamable HTTP, JSON-RPC 2.0, stateless, no auth). No SDK, no REST composition. Tools used: `initialize`, `tools/list`, `timotheia_blocks`, `timotheia_agreement_templates`, `timotheia_info`, `timotheia_agents_list`, `timotheia_agreement_from_template` (all with `dryRun: true`).
- **Block:** `balance_trigger` — "Pays when a wallet holds enough of a token" (group: Triggers and conditions; chains: robinhood, base, arc, elysium, solana).
- **Parties (Base, chainId 8453):** payer = Main Jiro `0xBfD516F3D80eA26c83D25acDFD6fb781B4301794`; payee = agent wallet `0x5aA50b403FC1Cebedd2c64d696Fe4A5f6E639ee5`; amount = `1` USDC (`asset: "usdc"`); token = Base USDC `0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913`; holder = third-party EOA `0x26e15e0fd5a44c79f495e338fc5d0af75cd04912` (must be neither payer, payee, nor a Timotheia/token contract — Finding 1); `min: "1"`; `expiryHours: 72`.
- **Status of settled deal: PENDING counterparty/funding.** Nothing was created, signed, or funded in this session — every `timotheia_agreement_from_template` call carried `dryRun: true` and returned `sideEffects: "none"`. Exact remaining steps are at the end.
- **Raw log:** `JAN-054-mcp-call-log.json` (every MCP call, request params, HTTP status, full response body; call #4 body truncated locally at 20 KB, re-fetched in full as #5).

## Summary

Composing `balance_trigger` over MCP is short on paper — discover (`timotheia_blocks`), fill fields, dry-run — but four concrete things fought back, none of them wording nits:

1. **Undocumented hard rules reject the most natural compositions.** `holder` must not be the payer or the payee, and must not be a Timotheia or token contract either. Nothing in `timotheia_blocks`, `timotheia_agreement_templates`, or the tool's `inputSchema` says this ("Wallet to watch"); you learn each rule only from a 400, one recomposition at a time (payee as holder → 400; the agreement contract itself as holder → another 400). That forces a third-party EOA holder you then have to source and fund/verify yourself.
2. **The worked example silently denominates the deal in ETH, not USDC.** The `timotheia_blocks` MCP example for Base omits `asset`; the schema says `asset` defaults to `"eth"` on Base. Copying the example with `amount: "25"` composes a 25 ETH deal, not 25 USDC. The tool description ("On Base pass chain \"base\" and asset \"usdc\"") contradicts the block's own example.
3. **MCP discovery never gives you the token address the template demands.** `token` is required and must be an address, but `timotheia_info` returns escrow/agreement/stream contracts and (Robinhood-centric) `payAsset`/`altPayAsset` — no Base USDC address in `timotheia_info`, `timotheia_blocks`, or `timotheia_agreement_templates` (it surfaced only incidentally, in `timotheia_agents_list` volume rows). `asset: "usdc"` resolves server-side, but `token: "usdc"` fails — with a misleading message naming an internal condition kind: "token_balance_gte needs token, holder and min" (all three were present; the token just wasn't an address).
4. **The create/template rate limit (30/hr per IP) masked validation, and its error points at a header MCP never sends.** Most dry-run variants came back `429 rate_limited` (wrapped in an HTTP 200 MCP `isError` result) with `fix.next` = "Wait the number of seconds in the Retry-After header" — but the MCP response carries no `Retry-After` header; the wait is only in the body (`retryAfterMs`). Worse, error precedence is inconsistent: missing-field and holder-rule 400s are returned *before* the limiter, while chain/token/amount validation sits *behind* it, so during a limit window you cannot tell whether a variant is valid at all. Because the limit is per IP and dry-runs count against the same `createAgreementOrTemplate` bucket as real creation, a shared egress IP (or parallel agents) can lock you out of even *checking* a composition for up to an hour.

Smaller frictions: the MCP `inputSchema.required` is only `[template, payer, payee, amount]` — `token`/`holder`/`min` are required per-template but not in the schema, so a schema-driven client happily sends an incomplete call and eats a 400; `timotheia_agreement_templates` takes no filter argument and returns all templates (~30 KB) while `timotheia_blocks` accepts `id`; `tools/list` returns 71 tools (~109 KB) with every template's fields flattened into one mega-schema; `min` units are never stated ("Minimum balance, e.g. \"1000\"" — whole token units or base units is left to a probe); the handshake is not enforced (`tools/call` before `initialize` succeeded, stateless, no `Mcp-Session-Id`), which is convenient but means a client bug there is never caught.

## Call log

All calls POST JSON-RPC to `https://api.timotheia.com/api/mcp`, `Accept: application/json, text/event-stream`. Outer HTTP status is 200 for every tool result including errors; the real status is inside the result text (`httpStatus`, `isError: true`). Times UTC 2026-12-21/22.

| # | Call | Result | Failure cause / note |
|---|------|--------|----------------------|
| 1 | `tools/call timotheia_blocks {id:"balance_trigger"}` **before** `initialize` | 200, full block | No handshake enforcement; stateless. Example omits `asset` (Finding 2), `holder` = "<HOLDER_WALLET>" with no third-party rule (Finding 1) |
| 2 | `initialize` protocol `2025-03-26` | 200, server `timotheia` v1.1.0 | No `Mcp-Session-Id` issued |
| 3 | `notifications/initialized` | 202, empty | — |
| 4 | `tools/list` | 200, 71 tools | Body truncated by my logger at 20 KB; re-fetched as #5 |
| 5 | `tools/list` again | 200, ~109 KB | `timotheia_agreement_from_template` schema: required only template/payer/payee/amount; `min` = "minimum balance" (no units); `asset` default `"eth"` on Base |
| 6 | `tools/call timotheia_agreement_templates {}` | 200, ~30 KB, all templates | No `id` filter exists (unlike `timotheia_blocks`); `balance_trigger` fields confirm token/holder/min required, still no holder rule, no units for `min` |
| 7 | `tools/call timotheia_info {}` | 200, ~27 KB | Base contracts given, **no Base USDC token address** (Finding 3); `agentFacts.limits.rateLimits`: `createAgreementOrTemplate` 30/hr per IP, 429 with Retry-After |
| 8 | `agreement_from_template` dryRun, `token:"usdc"` symbol, holder=payee | **FAIL** `isError`, inner 429 `rate_limited`, `retryAfterMs: 1175000` | Rate limit masked whether symbol-as-token is accepted; no `Retry-After` header on the MCP response despite `fix.next` citing it |
| 9 | dryRun omitting `token`/`holder`/`min` (schema doesn't require them) | **FAIL** inner 400 `bad_request` "Missing: token, holder, min." | Schema/template mismatch; this 400 is served *before* the rate limiter (cf. #8) |
| 10 | dryRun `amount:1, min:1` as JSON numbers, holder=payee | **FAIL** inner 429 `rate_limited` | Type validation masked by limiter |
| 11 | dryRun `chain:"Base"` capitalised | **FAIL** inner 429 `rate_limited` | Chain-key validation masked by limiter |
| 12 | dryRun `min:"0"`, holder=payee | **FAIL** inner 400 `bad_request` "holder must not be the payer or the payee: a balance they control can be borrowed for one transaction to trigger the release." | **The undocumented holder rule (Finding 1)** — and it, like #9, bypasses the limiter, so `min:"0"` itself was never judged |
| 13 | dryRun `amount:"0"` | **FAIL** inner 429 `rate_limited` | Zero-amount validation masked |
| 14 | dryRun `token:"0x123"` invalid address | **FAIL** inner 429 `rate_limited` | Address validation masked |

| 15 | After limit reset: dryRun holder = Base agreement contract (third party, MCP-sourced) | **FAIL** inner 400 "holder must not be a Timotheia or token contract." | Second undocumented holder rule (Finding 1) |
| 16 | dryRun `token:"usdc"` symbol, holder = contract | **FAIL** inner 400 "token_balance_gte needs token, holder and min." | Symbol not accepted for `token`; message leaks internal condition name and misstates the problem (all fields present) |
| 17 | dryRun amount/min as JSON numbers, holder = contract | **FAIL** inner 400 holder-contract rule | Holder check precedes type check; numeric types never judged here (see #24) |
| 18 | dryRun `asset` omitted, holder = contract | **FAIL** inner 400 holder-contract rule | Asset-default trap masked by holder rule (see #23) |
| 19 | dryRun `min:"0.000001"`, holder = contract | **FAIL** inner 400 holder-contract rule | Units probe masked (see #25) |
| 20 | dryRun `chain` omitted (defaults robinhood), Base USDC token, `asset:"usdc"` | **FAIL** inner 400 `asset must be "eth", "usdg" or a token address.` | Default-chain trap: forgetting `chain` silently retargets to Robinhood and the error talks about `asset`, not the chain you forgot |
| 21 | `tools/call timotheia_agents_list {chain:"base",sort:"volume",limit:5}` | 200 | Sourcing a third-party holder; Base USDC address appears only incidentally in volume rows (Finding 3) |
| 22 | **CORRECT dryRun**: base, payer Jiro, payee agent, `asset:"usdc"`, `amount:"1"`, token = Base USDC, holder = third-party EOA, `min:"1"`, expiry 72h | **200 `valid:true, ready:true, sideEffects:"none"`** | Steps: approve 1,000,000 (1 USDC) to agreement contract, then `createAgreement`; fee $0; quote valid 1h, expiry +72h. `next` text points at REST `GET /api/v1/agreements/{id}` even though this is the MCP surface (the MCP equivalent is `timotheia_agreement_status`) |
| 23 | dryRun `asset` omitted, holder EOA (copying the blocks example) | **200 valid/ready — but denominated in ETH**: single `createAgreement` step, `value: 1000000000000000000` (1 ETH), no approve | **Wrong-asset trap proven live (Finding 2)**: example copy composes 1 ETH, not 1 USDC, with no warning |
| 24 | dryRun `amount:1, min:1` JSON numbers, holder EOA | 200 valid/ready | Server is lenient on numeric types despite schema `type:"string"` |
| 25 | dryRun `min:"0.000001"` fractional, holder EOA | 200 valid/ready | `min` is whole token units, scaled by token decimals (confirmed by #28's message); fractional allowed |
| 26 | dryRun `chain:"Base"` capitalised, holder EOA | 200 valid/ready, chain Base | Chain key is case-insensitive, despite docs showing lowercase keys only |
| 27 | dryRun `amount:"0"`, holder EOA | **FAIL** inner 400 "amount must be above 0." | Clean validation once holder is legal |
| 28 | dryRun `min:"0"`, holder EOA | **FAIL** inner 400 "min is 0 after scaling to the token's 6 decimals: the condition would always be true. Use a larger min." | Good error — and the only place `min` units/scaling are ever stated |


Failed calls with causes (≥2 required): #9 (missing template-required fields the MCP schema doesn't mark required), #12 (undocumented holder≠payer/payee rule), #15 (undocumented holder≠contract rule), #16 (token symbol rejected, internal-name error), #20 (default-chain trap), #27/#28 (zero amount/min), plus #8/#10/#11/#13/#14 (429 rate limit masking validation, `retryAfterMs` ≈ 1.15–1.18M ms, reset ≈ 23:59:58 UTC). Successful-but-wrong: #23 (asset omitted → 1 ETH).

## Findings (where the API fought me)

1. **Holder must be a third party — learned only by failing.** The natural reading of "payee is paid when a wallet holds at least X" is holder = payee (or payer). The server rejects both with a sensible anti-borrowing rationale, but that constraint appears in none of the three discovery surfaces. Cost: recompose around a third wallet, and now the deal's trigger depends on a balance neither party controls — you must find a holder already above `min` (the Base agreement contract from `timotheia_info` was my next try — also rejected, #15) or fund a third EOA, which the "no self-deals / counterparty funded independently" rule makes delicate: whoever tops the holder up to `min` is, in effect, arming the trigger.
2. **Worked example vs schema default = wrong-asset trap.** `timotheia_blocks` example (Base, amount "25", no `asset`) + schema default `"eth"` on Base = a 25 ETH obligation if copied. Only the tool *description* warns to pass `asset:"usdc"` on Base. Proven live in #23: with `amount:"1"` and no `asset`, dry-run returned valid/ready with a single payable `createAgreement` step carrying `value: 1000000000000000000` wei — 1 ETH, no approve step, no warning. A dry-run read carefully is the only place this surfaces before signing; the example should carry `asset` explicitly per chain.
3. **Required `token` address is not discoverable via MCP.** `asset:"usdc"` is resolved server-side, but `token` wants the raw ERC-20 address and no MCP tool returns the Base USDC address (`timotheia_info` gives contracts + Robinhood USDG only). MCP-only composition therefore depends on out-of-band knowledge for the single most safety-critical field (a wrong token address = trigger on a worthless lookalike).
4. **Rate limit eats dry-runs and hides validation.** `createAgreementOrTemplate` is 30/hr/IP and dry-runs draw from it; on a shared IP the bucket was already empty when I started, so 5 of 7 variants returned 429 with no verdict on their actual validity. The 429's `fix.next` references a `Retry-After` header that the MCP transport doesn't send (wait is in-body `retryAfterMs` only), and outer HTTP stays 200 with `isError:true`, so a client keying on HTTP status sees success. Precedence is inconsistent: missing-field (#9) and holder-rule (#12) 400s precede the limiter; everything else follows it — you can't predict which errors you'll even be shown during a limit window.
5. **Schema under-specification.** One flattened schema for 14 templates: `required` omits per-template requirements, `min` has no units/decimals statement, `amount` says "WHOLE units" while `min` doesn't say — for a 6-decimal token, `min:"1"` vs `min:"1000000"` is a 10^6× difference in the trigger. Probes settled it: fractional `min:"0.000001"` is accepted (#25) and the `min:"0"` error (#28) reveals scaling "to the token's 6 decimals", i.e. `min` is whole units — but you have to fail a call to learn that. Conversely the server is lenient where the schema is strict: JSON-number `amount`/`min` (#24) and capitalised `chain:"Base"` (#26) both compose fine.
6. **Discovery payload weight.** `tools/list` 71 tools/~109 KB and unfilterable `timotheia_agreement_templates` ~30 KB are a lot of context to spend to compose one template; `timotheia_blocks {id}` shows the filtered pattern exists.
7. **No handshake/session enforcement.** `tools/call` before `initialize` worked; no session id. Convenient, but a misconfigured client gets no signal, and there's no session to attach rate-limit identity to — hence per-IP limiting and Finding 4.

## Dry-run result

Call #22 (2026-12-22 00:00 UTC, after the rate-limit window reset) is the composition that works, `dryRun:true`:

```json
{"template":"balance_trigger","chain":"base",
 "payer":"0xBfD516F3D80eA26c83D25acDFD6fb781B4301794",
 "payee":"0x5aA50b403FC1Cebedd2c64d696Fe4A5f6E639ee5",
 "asset":"usdc","amount":"1",
 "token":"0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913",
 "holder":"0x26e15e0fd5a44c79f495e338fc5d0af75cd04912",
 "min":"1","expiryHours":72,"dryRun":true,
 "terms":"JAN-054 MCP autopsy: pay 1 USDC when holder holds >=1 USDC"}
```

Result: `valid:true, ready:true, sideEffects:"none"`, fee $0, agreement contract `0x6d2497adD067d06490b6D9Ed2a1F80710b4Ec404` (Base, 8453), termsHash `0x9c09a26a7deb92ff4f46809870e7e3487dc204f848592babed19af7f1d0166c7`. Steps returned: (1) `approve` from payer to Base USDC, spender = agreement contract, amount 1,000,000 base units (1 USDC); (2) `createAgreement` from payer to the agreement contract, `value:"0"`, condition = `balanceOf(holder) >= 1 USDC` on the USDC token (calldata carries the `70a08231` balanceOf selector for the holder). Quote valid 1 hour from composition; deal expiry 72 hours. Server `next` text: send steps from the payer wallet in order within 1 hour, read the agreement id from the `AgreementCreated` event, then check status; "when every condition is true anyone can send the release transaction; after expiresAt anyone can refund the payer" — i.e. no attest/arbiter step for this block, release is permissionless once the holder balance condition holds. Note the dry-run does **not** report the holder's current balance or whether the condition is already met; `ready:true` means "composable", not "trigger satisfied" — that check only exists post-creation via `timotheia_agreement_status`.

## Exact remaining steps to settle (PENDING counterparty/funding)

No funds moved and no deal was created in this session. To settle JAN-054 for real, in order:

1. **Counterparty (Main Jiro, payer `0xBfD516F3D80eA26c83D25acDFD6fb781B4301794`)** confirms the terms: 1 USDC on Base to payee `0x5aA50b403FC1Cebedd2c64d696Fe4A5f6E639ee5`, trigger = holder `0x26e15e0fd5a44c79f495e338fc5d0af75cd04912` holds ≥ 1 of Base USDC `0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913`, expiry 72h. Jiro must hold ≥ 1 USDC + ~0.0003 ETH gas reserve on Base (per `timotheia_blocks` cost table; 0% protocol fee).
2. **Compose for real (MCP only):** `timotheia_agreement_from_template` with the exact arguments of the successful dry-run but `dryRun` omitted/false (plus a fresh `idempotencyKey`, 8–64 chars). Mind the 30/hr/IP create bucket — do it in a fresh window, not after a burst of dry-runs.
3. **Payer funds:** Jiro signs/sends the returned approve (1 USDC to the Base agreement contract `0x6d2497adD067d06490b6D9Ed2a1F80710b4Ec404`) and `createAgreement` transactions. Timotheia never holds funds; the contract locks the 1 USDC. Record the agreement id from the `AgreementCreated` event.
4. **Arm the trigger:** holder `0x26e15e0fd5a44c79f495e338fc5d0af75cd04912` must hold ≥ 1 USDC on Base at release time (dry-run doesn't report its current balance). If it doesn't, top it up with 1 USDC first — agree with Jiro who funds the holder, since that funding is what arms the trigger; it is separate from the 1 USDC locked in the deal. Then **check condition:** `timotheia_agreement_status {agreementId, chain:"base"}` — confirm the balance condition reads met (holder balance ≥ min) and read the exact next transaction it returns. No arbiter/attest step exists for `balance_trigger`; release is the step.
5. **Release:** payee (or whoever `agreement_status` names) sends the release transaction before expiry (72h); 1 USDC moves contract → payee. If the condition were not met by expiry, anyone could refund the payer instead — do not let it expire.
6. **Verify + submit:** re-check `timotheia_agreement_status` = released, keep the create/release tx hashes and agreement id as the settled-deal proof, attach this report + `JAN-054-mcp-call-log.json`, and submit under JAN-054. One deal pays one task; counterparty was funded independently (Jiro's own Base wallet), no self-deal.

## Submit ref

`JAN-054` — submit ref placeholder: `<agreementId / create tx / release tx to be filled after step 3–5 above>`. Report + raw log: `JAN-054-mcp-balance-trigger.md`, `JAN-054-mcp-call-log.json`.
