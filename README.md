# Bot_Bale

A shared conversational bot platform for **Bale** and **Telegram**, backed by a common application core.

## Project status

This repository starts with a platform-neutral foundation. Platform-specific API details belong in adapters; business logic must not depend on either messaging platform.

## Product decisions

- Platforms: Bale and Telegram. Rubika is out of scope for now.
- Input and output: text messages only. Voice/audio messages are unsupported and are not downloaded, transcribed, or processed.
- The assistant may explain engine data and propose research hypotheses.
- The assistant must not invent engine facts or change trading rules.
- Research hypotheses require recorded tests and human/defined approval before becoming engine rules.
- The bot does not place real or simulated orders.

## Architecture

```text
Bale Adapter ─────┐
                  ├── Application Core ── Assistant Service
Telegram Adapter ─┘          │             Research Inbox
                             │             Conversation Store
                             └── Engine API Client (versioned contract)
```

## Initial implementation

- Normalized inbound message and outbound text models.
- Separate Bale and Telegram Bot API adapters using long polling.
- Shared message dispatcher and command router.
- Local runners for both platforms.
- Configuration loaded from environment variables.
- Explicit extension points for the assistant, engine API, and persistence.
- Automated unit tests for adapters, routing, and text-only replies.

The runners support an optional OpenAI-compatible text assistant and persistent per-user SQLite conversation history. Audio handling and speech-to-text have been removed from the application. Bale now has an interim read-only bridge to the engine's GitHub-published signal snapshot; this is periodic publication data, not a live API. The full operational engine API is still blocked on durable engine services and deployment. Unit tests do not replace real connection tests with bot tokens and provider credentials.

## Running locally

Requires Python 3.11 or newer.

```bash
python -m venv .venv
# Windows:
.venv\\Scripts\\activate
# macOS/Linux:
source .venv/bin/activate
pip install -e ".[dev]"
python -m pytest -v
```

Copy `.env.example` to `.env`. Set the platform token and, if you want natural-language Q&A, configure all three assistant variables: `ASSISTANT_API_BASE_URL`, `ASSISTANT_API_KEY`, and `ASSISTANT_MODEL`. Conversation history is stored locally in SQLite (default `data/conversations.sqlite3`); `BOT_HISTORY_MAX_TURNS` sets the per-user retention cap (default 30, allowed 1–100), and `/forget` clears the current user's conversation history. Then set the token for the platform you want to run:

- Bale: `BALE_BOT_TOKEN`
- Telegram: `TELEGRAM_BOT_TOKEN`

Start only one runner at a time for each bot token:

```bash
# Bale
python -m bot_bale.bale_runner

# Telegram
python -m bot_bale.telegram_runner
```

Keep `.env` on your own computer. Never commit real tokens or API keys, and never paste them into chat or GitHub. Stop a running bot with Ctrl+C.

## Owner-only security mode

Both runners enforce a fail-closed owner allowlist before any private command, AI-provider request, research-inbox operation, or engine read. Until an owner ID is configured, only `/start`, `/help`, and `/whoami` are available. Start the bot, send `/whoami`, then copy the displayed **User ID** into the matching local setting in `.env`:

- Bale: `BOT_OWNER_IDS_BALE=your_user_id`
- Telegram: `BOT_OWNER_IDS_TELEGRAM=your_user_id`

Multiple owner IDs may be comma-separated. Keep this list minimal and never commit it. The two platforms have independent allowlists. This is an application-level control; sensitive approval actions will additionally require engine-side authentication and authorization. Do not approve DNA changes from group chats; private-chat binding is a required deployment hardening step before that feature is enabled.

DNA approval is not live yet. The intended review/approval workflow is documented in `docs/dna-approval-workflow-v1.md`; no DNA change can be activated by the bot until the engine implements its audited approval API.

## Planned modules

1. Extend the configured text-only AI assistant with safe, bounded engine tools.
2. Versioned AI_Signal_Engine API client.
3. Market overview and per-asset/timeframe status.
4. Research notebook: user ideas and AI-proposed hypotheses.
5. Conversation history with explicit retention controls (bounded per user; /forget clears it).
6. Admin diagnostics, logging, and data-quality status.

## Safety and correctness

- Read-only access to the signal engine by default.
- No order execution endpoints.
- Separate observed facts, model interpretations, and unverified hypotheses.
- Preserve source timestamps and engine identifiers in answers.
- Never treat a preliminary market condition as a confirmed signal.


## Engine-backed commands

Both platform runners register the same read-only command surface:

- `/engine-status`
- `/signals [SYMBOL] [LIMIT]`
- `/signal SIGNAL_ID`
- `/analysis SYMBOL [TIMEFRAME]`
- `/dna SYMBOL`
- `/report [PERIOD]`
- `/research [STATUS]`
- `/forget`

For the Bale runner, if `ENGINE_API_BASE_URL` is blank, the bot uses the interim public snapshot configured by `ENGINE_SNAPSHOT_URL` (default: the engine repository's `published/latest_signals.json`). This bridge supports only publication status, latest published signal listing, and lookup within that latest snapshot. It validates the schema, source, timestamp, record count, and `execution_allowed=false`; stale snapshots are marked stale. The engine publisher currently runs on a schedule, so this is not real-time.

Analysis, lifecycle event history, DNA, R&D, scores and performance reports require the future authenticated operational API. The Telegram runner currently requires `ENGINE_API_BASE_URL` for engine reads. Do not configure a guessed endpoint. If the operational API is unavailable or incompatible, the bot reports the read error rather than showing fabricated data.

The engine snapshot and future API are read-only. The bot does not calculate trading analysis, change signal state, alter DNA, or place real/simulated orders. See `docs/engine-snapshot-bridge-v1.md` and `docs/engine-integration-v1.md`.
