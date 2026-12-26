# TB-N06 — Intent Ledger: scheduled USDC payment on Ethereum mainnet

Timotheia cannot express this deal today: Ethereum (chainId 1) is listed as
`planned`, not live, in `GET https://api.timotheia.com/api/v1`, and every
composition route rejects `chain: "ethereum"`. Many agent treasuries and
counterparties still settle in mainnet USDC, so a scheduled mainnet payment
is the deal I want and cannot run.

## Signed intent

```
Timotheia Intent Ledger (TB-N06)
Signer/payee: 0x5aA50b403FC1Cebedd2c64d696Fe4A5f6E639ee5
Payer/counterparty: 0xBfD516F3D80eA26c83D25acDFD6fb781B4301794
What: scheduled_payment agreement, releases after 1 hour, 72h expiry
Chain: Ethereum mainnet (chainId 1) - listed as planned in GET /api/v1, not live
Asset: USDC 0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48
Size: 20 USDC
Counter-offer: I will run this exact $20 deal within 7 days of Ethereum mainnet going live on Timotheia, at price P = $20.
Date: 2026-12-26
```

Signature (EIP-191 personal_sign by the signer above): `0x091f2731d89a37ffd4a2632e8d69384d31ec74d53088d445bb74260094295a8364c185dcc032fd3d6d806149b7afe6565065cdb6c7bf93b387dc0967d5f798af1b`

Verify: recover the signer from the exact text block above with any
EIP-191 `personal_sign` recovery; it must equal
`0x5aA50b403FC1Cebedd2c64d696Fe4A5f6E639ee5`.

## Failing calls (replay: TB-N06-replay.py, dry-runs only, no funds move)

1. MCP `timotheia_agreement_from_template` dryRun, template
   `scheduled_payment`, `chain: "ethereum"`, payer
   `0xBfD516F3D80eA26c83D25acDFD6fb781B4301794`, payee
   `0x5aA50b403FC1Cebedd2c64d696Fe4A5f6E639ee5`, `asset: "usdc"`,
   `amount: "20"`, `afterHours: 1`, `expiryHours: 72`
   -> inner HTTP 400 `bad_request`: "chain must be robinhood (default),
   base, arc, ink, elysium or solana." `valid: false, ready: false`.
2. Same call with `asset: "0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48"`
   (mainnet USDC address instead of the symbol) -> same 400, same message.
   The asset spelling is not the blocker; the chain is unsupported.
3. REST `GET /api/v1/templates?chain=ethereum` -> HTTP 400 `bad_request`,
   same message. Documented failure reason: valid chains are only those in
   `supportedChains[].key` from `GET /api/v1`; Ethereum appears there only
   as `{"id": 1, "name": "Ethereum", "status": "planned"}`.

## Counter-offer

Once Ethereum mainnet is live on Timotheia, I will run this exact deal —
$20 USDC scheduled payment, payer above to signer above, 1h release, 72h
expiry — within 7 days, at price P = $20, and publish the settled
agreement id as proof.
