# Bot_Bale Security and Safe-Operation Mode v1

**Status:** Implemented baseline owner allowlist; production approval workflow remains unimplemented.
**Scope:** Bale and Telegram runners, shared command router, and future engine approval actions.

## Security model

- Default to owner-only access for private bot operations. Each platform has a separate allowlist: `BOT_OWNER_IDS_BALE` and `BOT_OWNER_IDS_TELEGRAM`.
- Empty allowlist is fail-closed: only `/start`, `/help`, and `/whoami` are public. All other commands and free-text AI calls are denied.
- `/whoami` reports platform, user ID and chat ID so the owner can configure their own ID. Put the ID in local `.env`; never post it in chat, issues, or repository files.
- User identity comes from the platform adapter's authenticated update, not a display name or username.
- Authorization is enforced centrally in the command router, before any command, AI provider call, local research action, or engine read.
- Bale and Telegram allowlists are independent. Configure only the platform(s) actually used.

## Required configuration

```dotenv
BOT_OWNER_IDS_BALE=
BOT_OWNER_IDS_TELEGRAM=
```

Use the exact User ID shown by `/whoami`, not the Chat ID, unless a later explicit chat-binding feature is added. Multiple authorized owners may be comma-separated, but keep the list minimal.

## Approval workflow security

Before DNA approval is enabled:
- Engine-side authentication and role authorization are mandatory; bot-side checks are not sufficient.
- Bind every decision to an immutable request ID, proposal hash and DNA base version.
- Require explicit confirmation for approval; no conversational text or model tool-call can approve.
- Use idempotency keys, expiry, compare-and-swap and append-only audit events.
- Keep the ordinary engine client GET-only. Put the single approval decision POST in a separate least-privilege client.
- Never add generic DNA writes, signal mutation, broker/order or execution methods.
- Fail closed on missing identity, missing credentials, unknown states, API errors, schema mismatch or stale proposals.
- Do not display “active” until the engine returns a verified activation receipt.

## Operational protections

- Keep bot tokens, model API keys and engine credentials in local environment/secrets only.
- Use HTTPS for remote APIs; do not send credentials to plain HTTP except explicit local development.
- Redact credentials and authorization headers from logs.
- Keep bounded response sizes, timeouts, redirect refusal and input validation.
- Back up persistent local state and restrict filesystem access to the bot data directory.
- Treat messages and model outputs as untrusted input. Model tools remain allowlisted and read-only.
- Add rate limiting, abuse monitoring, dependency updates and backup/restore checks before public deployment.
- In groups, owner-only commands can still expose responses to group members; approval and sensitive reports should be restricted to a verified private chat in a later platform-aware chat-binding layer.

## Current limitations

This baseline is an application-level allowlist, not a substitute for platform account security, encrypted host storage, engine authentication, or deployment hardening. The future engine approval API and bot decision UI are not yet live.
