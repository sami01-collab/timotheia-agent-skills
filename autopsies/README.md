# Timotheia autopsies (Drachme Level 2)

Four $15 autopsy reports, each composing one block through one surface only.
Status 22 Dec 2026: dry-run/preflight complete with real call logs (incl. failed
calls with causes); settled deal pending counterparty funding for each — see
"remaining steps" in each report. Do not submit until the deal settles.

- [JAN-054 — MCP-only, balance_trigger](JAN-054-mcp-balance-trigger.md) · [call log](JAN-054-mcp-call-log.json)
- [JAN-055 — REST-only, split_payment](JAN-055-rest-split-payment.md) · [call log](JAN-055-call-log.json)
- [JAN-056 — Python-SDK, recurring_payment](JAN-056-python-recurring-payment.md) · [call log](JAN-056-call-log.json) · [script](JAN-056-python-recurring-payment.py)
- [JAN-057 — A2A-card, two_of_three](JAN-057-a2a-two-of-three.md) · [call log](JAN-057-call-log.json)

Cross-cutting headline: worked examples omit `asset`, which defaults to ETH on
Base — copying them composes an ETH deal (proven live in JAN-054/055/056/057).
