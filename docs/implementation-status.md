# Bot_Bale Implementation Status

Last reviewed: 2026-12-25
Working branch: `development`

## Implemented and covered by unit tests

- Shared message models, dispatcher, command router, and separate Bale/Telegram long-polling adapters.
- Read-only EngineClient scaffold and command handlers for status, signals, signal detail, analysis, DNA, reports, and research.
- Explicit handling for an unconfigured or unavailable engine; no fabricated engine data.
- SQLite conversation-store implementation (the store exists, but is not yet wired into either runner).
- Canonical timestamp utility: internally UTC-aware `datetime`; accepts Unix epoch seconds, Unix epoch milliseconds, and ISO-8601; emits UTC ISO-8601 with `Z`.
- Bale and Telegram inbound messages now use the platform message's `date` field rather than the bot's receive time.
- CI runs on pushes to `development` as well as `main`.

## Partially implemented

- Voice messages are recognized and routed through an injectable transcription callback. Platform file download and a real speech-to-text provider are not wired.
- Engine command/client scaffolding is present, but the contract routes remain proposals until AI_Signal_Engine publishes matching HTTP endpoints and schemas.
- Conversation persistence exists as a standalone SQLite component, but runners do not yet create/use it and no AI assistant consumes prior turns.
- Research commands can read engine research data if the API exists; there is no approved write path for submitting hypotheses to the engine.

## Blocked by external integration or configuration

1. **Live engine connection:** the current AI_Signal_Engine `development` tree has no HTTP API server/routes. Do not configure the proposed paths as if they were live.
2. **AI conversation service:** a model provider, local configuration, and credentials are required. No provider or paid API usage is assumed.
3. **Voice transcription:** requires platform media-download support plus a configured transcription provider and credentials.
4. **Live Bale/Telegram smoke tests:** require bot tokens stored locally in an untracked `.env`; tokens must not be committed or pasted into chat.
5. **Always-on deployment:** current runners are local long-polling processes. GitHub Actions test workflows are not a persistent bot host.
6. **Production research submission:** requires an explicit, authenticated, audited R&D intake interface. The bot must not mutate engine rules or signals.
7. **Full performance reports:** formatting can be finalized only against the engine's actual response schema and verified data; the bot must display engine-computed figures rather than calculate trading results itself.

## Safety boundaries

- Bale and Telegram only; Rubika is out of scope.
- Text replies only. No voice replies, live voice calls, or audio conversations.
- Engine access remains read-only. No real or simulated orders, no signal mutation, and no independent trading calculations.
- Hypotheses must remain hypotheses until the engine's documented research process validates them.

## Next implementation order

1. Complete provider-neutral assistant and conversation-history interfaces, then wire SQLite persistence into both runners.
2. Add safe media download interfaces for Bale and Telegram; connect transcription only after a provider is configured.
3. Coordinate and implement the real read-only API in AI_Signal_Engine; then validate every client route against engine-side contract tests.
4. Add authenticated research-intake only after an engine-side audited endpoint exists.
5. Add admin diagnostics, access controls, retention controls, deployment instructions, and real-token smoke tests.
6. Validate report periods and report formatting against actual engine data and schema.

Passing Bot_Bale unit tests proves the local code paths covered by those tests; it does not prove live platform connectivity, transcription, AI responses, or engine API availability.
