# Interim Bot Snapshot Contract v1

**Status:** Implemented as a limited first-stage read-only bridge. This is not the operational HTTP API.

## Source

The bot reads:

`https://raw.githubusercontent.com/babakkhalili98-spec/AI_Signal_Engine/development/published/latest_signals.json`

The file is produced by `.github/workflows/cloud-signal-publisher.yml`, currently scheduled hourly (minute 17), and may also run on selected pushes or manual dispatch. Therefore data is publication-snapshot data, not a live stream.

## Supported bot operations

- `/engine-status`: publication timestamp, scan status, source commit, count and execution boundary.
- `/signals [SYMBOL] [LIMIT]`: currently published signal records, filtered locally.
- `/signal SIGNAL_ID`: lookup only if the signal remains in the latest snapshot.

## Explicitly unsupported through this bridge

Analysis by timeframe, signal event history, DNA, DNA versions, R&D, scores and performance reports are not included in the snapshot. The bot must report these as unavailable rather than infer or fabricate them. They require a deployed, authenticated, versioned engine API backed by durable application services.

## Safety and data integrity

- HTTPS GET only; no POST/PUT/PATCH/DELETE.
- Response size, schema version, source identity, timestamp, count and execution flag are validated.
- Snapshot must declare `mode=signal_only` and `execution_allowed=false`.
- The bot is a presentation client; it performs no trading analysis or order execution.
- A zero-signal snapshot means no signal was present in that published file; it is not proof that the engine is healthy or that no market setup exists.
- The current cloud publisher uses an ephemeral GitHub Actions workspace for its scan database. This snapshot does not provide durable lifecycle history or continuous monitoring.

## Upgrade path

Replace this interim adapter with the operational API client only after the engine has a canonical persisted signal/lifecycle source, service-layer read methods, authentication, durable storage and contract tests. Keep the bot's public command surface stable where possible.
