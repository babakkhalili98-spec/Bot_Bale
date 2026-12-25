# Bot_Bale Implementation Status

Last reviewed: 2026-12-25
Working branch: development

## Implemented and unit-tested

- Shared message models, dispatcher, command router, and separate Bale/Telegram long-polling adapters.
- Canonical UTC timestamp handling: accepts Unix seconds, milliseconds, ISO-8601; normalizes to UTC-aware datetimes.
- Platform message timestamps now come from each platform's message date field.
- Read-only EngineClient scaffold and commands for status, signals, signal detail, analysis, DNA, reports, and research. Engine responses are bounded to 2 MiB, redirects are disabled, and only GET methods are exposed. Report periods are restricted to yesterday, week, month, 3m, 6m, and year, with Persian aliases; routes remain provisional until the engine exposes them.
- OpenAI-compatible text-assistant adapter, activated only when all three provider settings are present.
- SQLite conversation history wired into both platform runners, isolated by platform/chat/user and bounded to 10 turns by default; BOT_HISTORY_MAX_TURNS allows a validated per-user limit from 1 to 100.
- /forget clears only the requesting user's conversation history.
- Command parsing accepts platform addressing syntax such as /help@botname.
- Provider failures/timeouts return controlled Persian error messages; failed responses are not stored as successful turns.
- CI tests cover assistant request/response, conversation continuity, persistence, provider errors, timestamp normalization, command routing, and all six report periods with Persian aliases.

## Partially implemented / configuration-dependent

- AI text Q&A works only after configuring an OpenAI-compatible endpoint, API key, and model in the local .env. No provider is selected and no paid API use is assumed by default.
- The assistant has bounded per-user context and a bounded OpenAI-compatible function-calling bridge to read-only engine GET methods. Tools cover health, signal listing/detail, analysis, asset DNA, performance reports, and research reads; calls are capped per round and tool output is size-limited. They are enabled only when ENGINE_API_BASE_URL is configured; actual results still require the engine-side API and a provider that supports function calling.
- Voice input/transcription code remains optional and configuration-dependent. Per current project scope, audio-related tests have been removed from the test suite; no claim is made that voice handling has been verified.
- /bot-status reports configuration readiness without exposing credentials or endpoint URLs.
- /hypothesis stores a user-scoped local draft in SQLite; /research-inbox lists only that user's recent drafts; /clear-research-inbox clears only that user's drafts. These commands do not submit data to the engine.
- Engine API command/client scaffolding is present, but no matching HTTP API server/routes currently exist in AI_Signal_Engine.
- Performance reports use a structured display for engine-supplied counts, rates, gross/net P&L, fees, slippage, compounded return, drawdown, methodology, data completeness, breakdowns, and an engine-supplied equity curve sparkline. The draft response schema is documented; values are never calculated by the bot.

## Blocked by external integration or configuration

1. AI service requires a user-selected compatible provider and local credentials. Never commit secrets or paste them into chat.
2. Live engine connection is blocked because AI_Signal_Engine development currently has no operational HTTP API server/routes.
3. Audio tests are intentionally excluded from the current test suite. Voice input remains unverified and is not part of this development cycle.
4. Live Bale/Telegram smoke tests require bot tokens in local .env.
5. Always-on deployment: runners are local long-polling processes; GitHub Actions is used for tests, not as a persistent bot host.
6. Research submission requires an authenticated, audited engine-side intake endpoint. The bot must not mutate engine rules or signals.
7. Full performance reports require verified engine response schemas; the bot must display engine-computed figures and must not calculate trading results itself.

## Required local configuration

Copy .env.example to .env. Configure only the platform and services you actually use:

- BALE_BOT_TOKEN or TELEGRAM_BOT_TOKEN
- ASSISTANT_API_BASE_URL
- ASSISTANT_API_KEY
- ASSISTANT_MODEL
- Optional: BOT_HISTORY_DB (defaults to data/conversations.sqlite3)

## Safety boundaries

- Bale and Telegram only; Rubika is out of scope.
- Text replies only. No voice replies, live voice calls, or audio conversations.
- Engine access remains read-only. No real or simulated orders, no signal mutation, and no independent trading calculations.
- Engine data must come from the engine; model-generated guesses are not authoritative.
- Hypotheses remain hypotheses until the engine's documented research process validates them.

## Next implementation order

1. Run real Bale/Telegram voice smoke tests after configuring platform tokens and STT credentials.
2. Implement the real read-only API in AI_Signal_Engine and validate client routes against engine-side contract tests.
3. Add a controlled, authenticated research-intake path only after the engine exposes an audited endpoint.
4. Add access controls, retention policy configuration, diagnostics, deployment instructions, and real-token smoke tests.
5. Finalize performance report formatting against actual engine data and schema.

Passing unit tests proves only the covered local code paths; it does not prove live platform connectivity, external model credentials, voice transcription, or engine API availability.
