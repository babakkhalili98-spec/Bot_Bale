# Bot ↔ Engine R&D candidate review and DNA approval

Status: integration contract. Current EngineClient is GET-only and the engine does not yet expose the candidate/decision API. Therefore this workflow is not live until both sides implement the contract.

## Bot behavior

- Poll/read engine candidates in `review_pending` state and deliver a concise Persian report on Bale and Telegram.
- Show candidate ID, version, immutable hash, scope (asset/timeframe/BUY or SELL), tool/parameters, sample coverage, train/validation/OOS results, walk-forward stability, baseline comparison, uncertainty, limitations, and proposed DNA/scoring effect.
- Provide separate explicit actions: approve this exact version, reject it, or request more research.
- Approval must carry candidate ID + version + hash. Ambiguous natural-language replies, silence, timeout, message delivery/read receipts, and bot restart never count as approval.
- Display the engine's signed/authoritative decision receipt and activation state. Do not claim activation based only on sending a request.
- Maintain a pending-review digest and alert on stale candidates or failed report delivery.
- Bale and Telegram must share the same service logic and engine contract.

## Engine contract

Read:
- `GET /api/v1/research/candidates?status=review_pending`
- `GET /api/v1/research/candidates/{candidate_id}`
- `GET /api/v1/research/candidates/{candidate_id}/report`
- `GET /api/v1/dna/activations`

Decision:
- `POST /api/v1/research/candidates/{candidate_id}/decision`
- Body: `decision`, `candidate_version`, `candidate_hash`, `idempotency_key`.
- Decisions: `approve`, `reject`, `more_research`.
- Approval is bound to the exact candidate hash/version. The engine revalidates evidence gates and atomically creates a new operational DNA version. It retains the previous version and returns a receipt.
- Only the engine activates DNA. The bot never writes DNA files or changes score configuration.

## Current implementation gap

`EngineClient` currently exposes GET only. `ResearchInbox` is a local hypothesis inbox and explicitly does not send data to the engine. Existing bot reports are read-only engine displays. No live candidate review, approval decision, or activation round-trip is currently available. Implement the engine endpoints first, then add narrowly scoped authenticated POST methods and tests in the bot. Never add order placement methods.
