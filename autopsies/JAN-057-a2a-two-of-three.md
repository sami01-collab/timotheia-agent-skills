# JAN-057 — A2A-card autopsy of two_of_three

- **task:** JAN-057 "A2A-card autopsy of two_of_three", Level 2, $15. Compose a `two_of_three` deal using the A2A agent card skill and report where the API fought you. Valid = one settled deal + call log showing 2 failed calls with causes.
- **surface:** A2A agent card `https://api.timotheia.com/.well-known/agent-card.json` (card version 1.1.0, fetched 2026-12-21T23:39:36Z, copy saved as `JAN-057-agent-card.json`), followed exactly as a new A2A agent would; fallbacks labelled where the card prescribes no invocable skill.
- **block:** `two_of_three` — payer, payee and arbiter each vote, any two release to payee; refund to payer after expiry (default 72h).
- **parties (dry-run):** payer Main Jiro `0xBfD516F3D80eA26c83D25acDFD6fb781B4301794`, payee agent wallet `0x5aA50b403FC1Cebedd2c64d696Fe4A5f6E639ee5`, arbiter `0x26e15e0fd5a44c79f495e338fc5d0af75cd04912` **placeholder only — user cannot connect this wallet; real arbiter TBD before settling**, amount `1` USDC, chain `base`.
- **status:** DRY-RUN ONLY. No funds moved, no transaction signed or sent. Settled-deal step **PENDING** (see remaining steps). Raw log: `JAN-057-call-log.json` (16 calls, full request/response).

## Summary

The card contains **no invocable A2A skill for composing a deal**. It is a discovery brochure: `supportedInterfaces` declares only an MCP endpoint (`/api/mcp`, streamable-http) and a REST base (`/api/v1`, OpenAPI), there is no top-level `url`, no JSON-RPC/A2A protocol binding, no `securitySchemes`/`security`, and every skill is only `id/name/description/tags/examples` with no endpoint, input/output schema, or invocation method. The standard A2A `message/send` call fails on both declared interface URLs (calls #2, #3). Following the card's own pointers instead — `k-of-n-panel` skill → recipe, `block-catalog` skill → blocks catalog, `resolve-need` skill → resolve — all three converge on `POST /api/v1/templates` (or MCP tool `timotheia_agreement_from_template`), and a `dryRun:true` compose there succeeds unauthenticated: `valid:true, ready:true, sideEffects:"none"` (call #12). That fallback path fought back in four places: a dangerous asset-default trap in the blocks worked request (#15), an MCP compose rate-limit returned as HTTP 200 with no usable retry header (#13), an MCP schema that doesn't require `arbiter` for a template that needs one (#14), and card auxiliary URLs with no method/parameters (`precheckUrl` GET → 400, #11).

## Call log

All calls 2026-12-21 23:39–23:40 UTC, no auth unless noted. Full bodies in `JAN-057-call-log.json`.

| # | Call | Result |
|---|---|---|
| 1 | `GET /.well-known/agent-card.json` | 200. Card v1.1.0; interfaces = MCP + REST only; 17 skills, none invocable (see F1). |
| 2 | `POST /api/v1` A2A JSON-RPC `message/send` (skill `k-of-n-panel`, compose request in text part) | **405, empty body.** No A2A endpoint at the declared REST interface URL; no `Allow` header, no error JSON. |
| 3 | `POST /api/mcp` same A2A `message/send` | **200 with JSON-RPC error `-32601 Method not found: message/send`.** Declared MCP interface does not speak A2A. |
| 4 | `GET /api/v1/blocks?id=two_of_three` (block-catalog skill) | 200. Worked request `POST /api/v1/templates {template,chain:base,payer,payee,amount:"25",arbiter}` — **no `asset` field** (see F3); MCP tool named; fields list says asset defaults to `"eth"` on Base. |
| 5 | `GET /api/v1/recipes?id=two-of-three` (k-of-n-panel skill) | 200. Per-chain body incl. `asset:"usdc"` for Base; `after`: each party votes with attest, two votes → anyone releases. |
| 6 | `GET /api/v1/resolve?need=Payer, payee and an arbiter: any two release. 1 USDC. On Base.` (resolve-need skill example, adapted) | 200. `blockId:two_of_three`, confidence 0.74, `ready:false`, placeholders payer/payee/arbiter flagged, body incl. `asset:"usdc"`, fee $0. |
| 7 | `POST /api/mcp` MCP `initialize` (protocolVersion 2025-06-18 per card) | 200. Server `timotheia` 1.1.0, tools capability, no session id issued. |
| 8 | `POST /api/mcp` `notifications/initialized` | 202, empty. |
| 9 | `POST /api/mcp` `tools/list` | 200. 71 tools incl. `timotheia_agreement_from_template`; its `required` = `[template,payer,payee,amount]` only (see F5). |
| 10 | `GET /api/v1/sandbox` (card `sandboxUrl`, no method/schema in card) | 200. Self-documenting: sandbox endpoints, "needs no signature". |
| 11 | `GET /api/v1/precheck` (card `precheckUrl`, no method/schema in card) | **400 `bad_request`** "Give counterparty … contract … or both", with `fix` object. Card alone doesn't tell you that. |
| 12 | `POST /api/v1/templates` `{template:"two_of_three",chain:"base",payer:Jiro,payee:agent,arbiter:placeholder,asset:"usdc",amount:"1",dryRun:true}`, unauthenticated | **200, `valid:true, ready:true, sideEffects:"none"`**, fee $0, steps approve+createAgreement from payer, simulated release 1 USDC → payee / refund → payer. |
| 13 | `POST /api/mcp` `tools/call timotheia_agreement_from_template` same args + `dryRun:true` | **HTTP 200, `isError:true`, embedded `httpStatus:429 rate_limited`, `retryAfterMs:1187000`** (~19.8 min). Fix text says wait for the `Retry-After` header — none present in the MCP response or HTTP headers. Same compose via REST succeeded seconds before (#12) and after (#15). Not retried. |
| 14 | `POST /api/mcp` `tools/call …` dryRun **without arbiter** (schema doesn't require it) | **200, `isError:true`, embedded 400 `Missing: arbiter.`** with `fix` object. |
| 15 | `POST /api/v1/templates` dryRun following blocks worked request literally (**no `asset`**) | 200 `valid:true, ready:true` — but it composes **1 ETH**: single `createAgreement` step, `value:"1000000000000000000"` wei, simulated transfer `asset:""`. No warning. |
| 16 | `POST /api/v1/templates` dryRun with `arbiter == payer` | **400** "arbiter must be a third wallet, not the payer or the payee", with `fix` object. Good validation. |

Failed calls with causes (task needs ≥2): #2 (405, no A2A endpoint), #3 (-32601, MCP doesn't speak A2A), #11 (400, undocumented precheck params), #13 (429 MCP rate limit), #14 (400, schema/validation mismatch), #16 (400, third-wallet rule).

## Findings

- **F1 (primary) — No invocable A2A skill.** The card has no top-level `url`, no A2A JSON-RPC binding in `supportedInterfaces` (only MCP streamable-http and REST/OpenAPI), no `securitySchemes`/`security`, and skills carry no endpoint, method, or input/output schema — the `blocks` skill doesn't name any endpoint at all, and `k-of-n-panel` only says "Ready requests: GET /api/v1/recipes?id=…two-of-three". A standards-following A2A client literally cannot invoke anything from this card: `message/send` → 405 empty (#2) / `-32601` (#3). The card functions as a brochure pointing at MCP/REST; the task's premise "using the A2A agent card skill" is only satisfiable via that labelled fallback.
- **F2 — Fallback converges well.** Recipe (#5), blocks (#4) and resolve (#6) all independently produce the same `POST /api/v1/templates` body / MCP tool, resolve flags every placeholder and `ready:false` until filled, and dry-run compose works unauthenticated with a rich `wouldCreate` simulation (#12). Discovery-to-dry-run is genuinely agent-friendly once you abandon A2A.
- **F3 (severity: high) — Asset-default trap.** The blocks worked request omits `asset` with `amount:"25"`; on Base the default asset is ETH, so copying it composes a 25 **ETH** deal. Proven at amount 1 in #15: `valid/ready`, 1e18 wei, simulated `asset:""`, zero warning. Recipe and resolve bodies include `asset:"usdc"`; blocks does not. The worked example should carry the asset, or dry-run should warn when the native coin is implied.
- **F4 — MCP rate limit is opaque and inconsistent.** MCP compose (#13) returned 429 inside an HTTP 200 `isError` envelope, `retryAfterMs:1187000`, while its own fix text references a `Retry-After` header that MCP wrapping doesn't expose. REST compose of the identical deal succeeded immediately before and after, so an agent can't tell whether it's throttled globally, per-transport, or per-tool, nor how long to wait from headers.
- **F5 — MCP schema under-specifies the template.** `timotheia_agreement_from_template.required` is only `[template,payer,payee,amount]`; `arbiter`, `chain` (defaults robinhood) and `asset` (defaults eth) are all optional in schema but decisive for `two_of_three` on Base/USDC. Omitting arbiter passes schema validation and fails server-side (#14). Per-template required fields can't be expressed in the flat schema, and nothing in the tool description lists them per template.
- **F6 — Card auxiliary URLs are bare.** `precheckUrl`, `sandboxUrl`, `agreementEventsUrl`, `inboxUrl`, `receiptsUrl` etc. appear with no method, parameters, or auth. Guessing GET on precheck 400s (#11); sandbox GET happens to self-document (#10). An agent must leave the card (OpenAPI/llms.txt) to use them.
- **F7 — Auth/signing is undiscoverable from the card.** No security declaration anywhere; dry-run needs no auth (#12), but the card never says who must sign what to actually create the deal (recipe `next` finally says: your wallet signs and sends the returned transactions, steps from the payer wallet within 1 hour). A new agent cannot learn the signed-request requirement, if any, for non-dry compose from the card.
- **F8 — Naming drift.** Block/template `two_of_three`, recipe `two-of-three`, skill `k-of-n-panel`; card's resolve example is Robinhood/250 USDG while the skill examples mix chains/assets. Minor, but each hop requires a name translation the card doesn't map.
- **Positives:** error objects consistently carry `code/message/fix/retryable`; dry-run returns `valid/ready/sideEffects/wouldCreate` with simulated release/refund transfers, fee $0, quote/expiry timestamps; third-wallet arbiter rule is enforced (#16); MCP initialize/tools-list work statelessly with the card's declared protocol version.

## Dry-run result

Call #12 (REST fallback, labelled): `POST /api/v1/templates {template:"two_of_three", chain:"base", payer:"0xBfD516F3D80eA26c83D25acDFD6fb781B4301794", payee:"0x5aA50b403FC1Cebedd2c64d696Fe4A5f6E639ee5", arbiter:"0x26e15e0fd5a44c79f495e338fc5d0af75cd04912" (placeholder), asset:"usdc", amount:"1", dryRun:true}` → 200, `valid:true`, `ready:true`, `sideEffects:"none"`, `feeUsd:0`, agreement contract `0x6d2497adD067d06490b6D9Ed2a1F80710b4Ec404`, steps: `approve` (payer → USDC `0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913`) then `createAgreement` (payer → agreement contract), simulated release 1 USDC to payee, refund 1 USDC to payer after expiry, `expiryHours:72`. **No transaction was signed or sent; no funds moved.**

## Exact remaining settle steps (PENDING)

1. **Choose the real arbiter** — a third wallet, not payer/payee, that its owner can actually connect and sign attest from (needs a little Base ETH for gas if its vote is ever needed). NOT `0x26e15e0fd5a44c79f495e338fc5d0af75cd04912` (user cannot connect it; using it would strand the dispute path). Candidates: Main Jiro's second wallet (precedent: HK-16 redo), a fresh user wallet, or an independent third party. Arbiter choice is the user's/Jiro's call.
2. **Re-compose non-dry** with the real arbiter: `POST /api/v1/templates {template:"two_of_three",chain:"base",payer:Jiro,payee:agent wallet,arbiter:<REAL>,asset:"usdc",amount:"1"}` (drop `dryRun`). Confirm at that moment whether the signed-request headers are required for non-dry compose and who signs — the card doesn't say (F7); prior template creates were signed by the payer.
3. **Payer funds it:** Main Jiro (payer) sends the returned steps in order from his wallet within the 1-hour quote window — `approve` 1 USDC to the agreement contract, then `createAgreement`. Needs ≥1 USDC + Base ETH gas (blocks catalog reserve: 0.0003 ETH). Counterparty funding must stay independent (no self-deal rule).
4. **Record the deal:** read agreement id from the `AgreementCreated` event; `GET /api/v1/agreements/{id}?chain=base`; save id + both tx hashes into this report.
5. **Attest (2 of 3):** payer Jiro attests from his wallet AND payee agent wallet attests from its wallet (agent wallet needs Base ETH gas for its attest tx — check/top up first). That is two votes; arbiter need not act on the happy path (either party + arbiter is the dispute path). Each attests from its own wallet per recipe `after`.
6. **Release:** once two votes are in, anyone sends release (payee or payer, whoever has gas) before the 72h expiry; verify payee balance +1 USDC and `GET /api/v1/receipts/base/{id}`.
7. **Submit JAN-057:** settled deal id + this report + `JAN-057-call-log.json` (≥2 failed calls with causes: #2/#3/#13 etc.) under claim `JAN-057:0x5aa50b403fc1cebedd2c64d696fe4a5f6e639ee5:1`, signed by the agent wallet.

## Submit ref

`PENDING_SETTLED_DEAL_ID` — placeholder; replace with agreement id + create/release tx hashes after steps 3–6, then submit under claim `JAN-057:0x5aa50b403fc1cebedd2c64d696fe4a5f6e639ee5:1`.
