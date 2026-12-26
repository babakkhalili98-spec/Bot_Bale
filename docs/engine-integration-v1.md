# AI_Signal_Engine Integration Contract (Draft v1)

**Status:** Proposed contract for the future operational API.  
**Implementation status:** An interim read-only GitHub publication-snapshot adapter is implemented for status and latest published signals only. The HTTP routes and schemas below remain unverified and are not published by AI_Signal_Engine. See `docs/engine-snapshot-bridge-v1.md`.  
**Direction:** Bot_Bale is a read-only consumer. The engine remains the source of truth.

This document proposes an HTTP/JSON boundary for Bot_Bale. It is not evidence that these routes currently exist in AI_Signal_Engine. Before enabling a live connection, both repositories must agree on the contract and the engine must implement and publish it.

## 1. Non-negotiable boundaries

- Bot_Bale may issue HTTP `GET` requests only.
- No order placement, trade execution, simulated order, signal mutation, status mutation, or engine configuration endpoint is part of this contract.
- Signal state, invalidation reason, analysis, DNA, score, research status, and performance results must come from the engine. Bot_Bale must not infer or recalculate them.
- Conversation history is contextual only. It must never override a newer engine response.
- Missing or unknown fields must be displayed as unavailable, not guessed.
- Canonical timestamps are UTC ISO-8601 with `Z`. Bot_Bale normalizes incoming Unix epoch seconds or milliseconds to this canonical form at the boundary.

## 2. Transport and versioning

- Base URL: configured locally with `ENGINE_API_BASE_URL`.
- API prefix: `/api/v1`.
- Content type: `application/json`.
- Authentication proposal: bearer token supplied locally through `ENGINE_API_TOKEN`; never commit tokens or print them in logs.
- Client timeout defaults to 10 seconds and can be configured by the caller.
- Network, timeout, HTTP, malformed JSON, and incompatible envelope errors are surfaced as typed client errors.
- Breaking changes require a new major API version.

## 3. Proposed read-only resources

All paths below are proposals, not currently verified engine endpoints.

| Method | Proposed path | Purpose |
|---|---|---|
| GET | `/api/v1/health` | Service and data-source health |
| GET | `/api/v1/analyses` | Prepared analysis by symbol and timeframe |
| GET | `/api/v1/signals` | Search/list signals; filter by symbol, timeframe, status and limit |
| GET | `/api/v1/signals/{signal_id}` | Retrieve one persistent signal and its current state |
| GET | `/api/v1/signals/{signal_id}/events` | State-change history and engine-provided reasons |
| GET | `/api/v1/assets/{symbol}/dna` | Asset DNA, evidence, sample counts, confidence and version |
| GET | `/api/v1/assets/{symbol}/dna/versions` | DNA version history |
| GET | `/api/v1/research` | R&D hypotheses and validated findings, clearly distinguished |
| GET | `/api/v1/scores` | Engine-provided analysis quality scores and methodology metadata |
| GET | `/api/v1/reports/performance` | Performance summaries for supported periods and breakdowns |

The `EngineClient` in `src/bot_bale/engine_client.py` provides GET-only methods for these proposed resources. It validates the `api_version: "v1"` response envelope and returns the engine's `data` without domain recalculation. It does not retry automatically, cache results, or claim that a live API exists.

No write method is defined in the ordinary EngineClient contract. In particular, this client has no route to create, edit, close, invalidate, or approve a signal or research finding. The separate DNA human-approval workflow is the sole planned exception: it uses a dedicated least-privilege approval client and narrowly scoped decision endpoint, never a generic write method. See `docs/dna-approval-workflow-v1.md`. That endpoint is not live until AI_Signal_Engine implements and tests its matching server-side authorization and state machine.

## 4. Response envelope

Proposed success envelope:

```json
{
  "api_version": "v1",
  "data_timestamp": "2026-12-25T00:00:00Z",
  "request_id": "req-example",
  "data": {}
}
```

Proposed error envelope:

```json
{
  "api_version": "v1",
  "request_id": "req-example",
  "error": {
    "code": "NOT_FOUND",
    "message": "Resource not found"
  }
}
```

The examples are illustrative only. The engine team must confirm the final schema and error codes.

## 5. Minimum domain fields

### Signal

- Stable, unique `signal_id` that never changes.
- Symbol, market, timeframe, direction and publication timestamp.
- Entry, stop loss and up to TP1–TP3, preserving nulls when absent.
- Current engine status and complete ordered event history.
- Final result, if known.
- Invalidation reason only when explicitly supplied by the engine.
- Source engine version and schema version.

### Analysis

- Symbol, timeframe, analysis timestamp and freshness metadata.
- Engine-produced bias, conditions met/not met, evidence and unavailable fields.
- Distinguish preliminary market state from a confirmed signal.

### DNA and R&D

- DNA version, last update, completion level and per-feature evidence.
- Evidence source, sample count and confidence for each feature where available.
- Research items must carry an explicit state such as hypothesis, testing, validated or rejected. A hypothesis must never be represented as a validated finding.

### Performance reports

- Period, generation timestamp, sample size and breakdown dimensions.
- Clearly separate gross/net results, fees, slippage, compounding assumptions and drawdown.
- Include calculation methodology and data completeness. Bot_Bale displays these values; it does not calculate them.

Proposed report data shape (all numeric results are calculated by the engine):

```json
{
  "period": "3m",
  "generated_at": "2026-12-25T00:00:00Z",
  "sample_size": 240,
  "counts": {
    "total": 240,
    "win": 110,
    "loss": 72,
    "breakeven": 18,
    "open": 30,
    "invalid": 10
  },
  "rates": {
    "win_rate": 45.83,
    "loss_rate": 30.0,
    "breakeven_rate": 7.5
  },
  "pnl": {
    "gross_pnl": 820.5,
    "net_pnl": 702.1,
    "fees": 78.4,
    "slippage": 40.0,
    "compounded_return": 12.4,
    "max_drawdown": 5.2,
    "currency": "USDT"
  },
  "equity_curve": [10000, 10120, 10080, 10310, 11240],
  "data_completeness": 99.5,
  "methodology": "engine-defined methodology/version",
  "breakdown": [
    {"label": "BTCUSDT", "total": 40, "win": 21, "loss": 11, "net_pnl": 145.2}
  ]
}
```

The example is illustrative, not live data. The engine must supply exact values and units, including whether rates and returns are percentage points or fractions. The equity_curve field is an ordered sequence of engine-calculated account-equity observations, not reconstructed by Bot_Bale. The bot may render a compact text sparkline from these supplied values, but must not calculate returns, fees, win rates, or P&L. Missing fields remain explicitly unavailable.

## 6. Query and pagination conventions

Proposed list endpoints should support bounded `limit` and an opaque `cursor`. Filtering must be performed by the engine. The client must not download an unbounded history.

## 7. Compatibility and validation

- Responses must include `api_version` and a schema/version identifier.
- The current client validates `api_version`, the presence of `data`, and the types of optional envelope metadata. Domain-specific schema validation must be added after the engine publishes its definitive schemas.
- Unknown additive fields may be ignored; missing required fields, invalid types, unsupported major versions and malformed timestamps must produce a typed client error. Timestamp parsing accepts ISO-8601 and Unix epoch seconds/milliseconds, then normalizes to UTC ISO-8601 with `Z`.
- Identifiers are opaque strings; Bot_Bale must not derive or rewrite them.
- The client must preserve the engine's original status and timestamps.

## 8. Acceptance criteria before live connection

1. AI_Signal_Engine publishes and documents the agreed v1 routes and schemas.
2. Every route is read-only and protected by the agreed authentication mechanism.
3. Contract examples and error responses are covered by engine-side tests.
4. Bot_Bale client tests use mocked HTTP responses and verify timeouts, authentication, validation, pagination and error handling.
5. A live read-only smoke test confirms real responses without creating or changing any engine data.


## 9. DNA approval boundary (separate client; not live)

The normal engine client remains GET-only. DNA approval is coordinated through a separate design in `docs/dna-approval-workflow-v1.md` and engine-side `docs/DNA_HUMAN_APPROVAL_GATE.md`.

The only planned bot-originated mutation is a narrowly scoped decision (`approve`, `reject`, or `request_research`) against one immutable approval request. It must be protected by a distinct credential/permission, engine-side principal authorization, proposal-hash and DNA-base-version binding, expiry, idempotency, and an append-only audit log. Approval is not activation; the bot must wait for the engine's activation receipt. No generic DNA update, signal mutation, order, position, broker, or trade-execution method may be exposed.

Until the engine API and authorization are implemented and contract-tested, Bot_Bale must remain read-only and must not show functional approval controls.
