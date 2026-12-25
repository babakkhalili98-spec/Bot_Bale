# R&D to research-DNA approval bridge

The bot's `/rnd-report` command displays review candidates and their train,
validation, and untouched-OOS descriptive metrics. No result is imported into
research DNA automatically.

## Owner approval

Use the exact 16-character proposal ID shown in the report:

```text
/rnd-approve 0123456789abcdef
```

The command is registered on Bale and Telegram and is subject to the existing
owner-only `CommandRouter` access policy. Configure the relevant owner allowlist:

- `BOT_OWNER_IDS_BALE`
- `BOT_OWNER_IDS_TELEGRAM`

## GitHub write credential

To let the command submit the approval record, configure
`AI_SIGNAL_ENGINE_GITHUB_TOKEN` in the bot host's private environment (never in
this repository, a chat, or a committed `.env` file).

Use a fine-grained GitHub token restricted to
`babakkhalili98-spec/AI_Signal_Engine` with **Contents: Read and write** only.
The bot writes a single approval JSON file to the `development` branch under
`data/research/dna_approvals/`. The push triggers the R&D workflow, which checks
that the proposal ID still matches the latest report before importing the exact
reviewed metrics to `data/research/dna_evidence/`.

If the token or owner allowlist is missing, the command fails closed and does
not submit an approval.

## Scope of approval

This command authorizes transfer to the **research-DNA evidence store only**.
It does not change `core/dna_selector.py`, operational DNA, production scores,
signal ranking, thresholds, or order execution. Those require a separate
explicit approval after a separate evidence review.
