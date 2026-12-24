# Bot_Bale

A shared conversational bot platform for **Bale** and **Telegram**, backed by a common application core.

## Project status

This repository starts with a platform-neutral foundation. Platform-specific API details belong in adapters; business logic must not depend on either messaging platform.

## Product decisions

- Platforms: Bale and Telegram. Rubika is out of scope for now.
- Input: text and voice messages.
- Voice messages are transcribed to text; bot responses are text only.
- No live voice-call experience and no audio replies.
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
- Adapter protocol and shared message dispatcher.
- Configuration loaded from environment variables.
- Explicit extension points for transcription, assistant, engine API, and persistence.
- Unit tests for routing and text-only replies.

Platform adapters are deliberately not wired to live credentials until their API behavior and webhook/polling contracts are verified against current official documentation.

## Development

Requires Python 3.11 or newer.

```bash
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS/Linux:
source .venv/bin/activate
pip install -e ".[dev]"
python -m unittest discover -s tests -v
```

Copy `.env.example` to `.env` and fill in credentials only when implementing the corresponding adapter. Never commit real tokens or API keys.

## Planned modules

1. Platform adapters for Bale and Telegram.
2. Voice-message download and speech-to-text pipeline.
3. Text-only AI assistant with bounded tool access.
4. Versioned AI_Signal_Engine API client.
5. Market overview and per-asset/timeframe status.
6. Research notebook: user ideas and AI-proposed hypotheses.
7. Conversation history with explicit retention controls.
8. Admin diagnostics, logging, and data-quality status.

## Safety and correctness

- Read-only access to the signal engine by default.
- No order execution endpoints.
- Separate observed facts, model interpretations, and unverified hypotheses.
- Preserve source timestamps and engine identifiers in answers.
- Never treat a preliminary market condition as a confirmed signal.
