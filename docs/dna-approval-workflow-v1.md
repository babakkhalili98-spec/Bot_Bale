# DNA Change Approval — Bot_Bale Integration Design v1

**Status:** Proposed integration contract; not yet implemented.
**Engine authority:** AI_Signal_Engine.
**Bot role:** Notify, present evidence, collect an authenticated human decision, and display the engine's confirmed result.

## 1. User workflow

When the engine creates a pending DNA change approval request, Bot_Bale should notify the authorized owner in the configured messaging platform. The notification opens a detailed review containing:
- asset, market, timeframe and exact scope;
- proposal/request ID, creation time, expiry and current state;
- R&D validated-finding reference and experiment/run identifiers;
- sample count, test periods, methodology, out-of-sample results, uncertainty and data quality;
- supporting and contradicting evidence, limitations and regime dependence;
- current DNA version, proposed version and readable change diff;
- expected impact, affected features, rollback target and warnings.

The owner may choose:
1. **Approve this exact proposal**
2. **Reject**
3. **Request more research**

No response means no decision. The bot must never infer approval from silence, a conversational statement, or an AI-generated message.

## 2. Permission and confirmation

- Only a configured owner/admin identity may decide. Authorization must be enforced by the engine API, not only by hiding bot buttons.
- Map platform + chat + user identity to an engine principal using explicit configuration. Do not rely on display name or username alone.
- Bind the confirmation to the immutable request ID and proposal hash. If the proposal changes, require a new review.
- For approval, show a final confirmation step naming the asset, proposed DNA version and scope.
- Reject and request-research actions must also be authenticated and audited.
- Never accept an approval instruction from an ordinary AI conversation/tool call as a substitute for the explicit owner action.

## 3. Narrow API permissions

The existing Bot_Bale EngineClient is GET-only. Preserve that default. Add a separate, narrowly scoped approval client only after the engine publishes and implements its contract:
- GET pending approval requests;
- GET one request and its evidence;
- POST one decision enum (`approve`, `reject`, `request_research`) with request-bound idempotency key and optional comment;
- GET decision/activation status.

Do not add generic POST/PUT/PATCH/DELETE methods to the general engine client. Do not add any DNA editing, signal mutation, order, position, broker or trade-execution method.

## 4. State display

Display these states distinctly:
- Pending decision
- Approved; activation not yet confirmed
- Activating
- Active (only with engine activation receipt)
- Rejected
- Returned to R&D / more research requested
- Expired
- Blocked / version conflict / activation failure
- Superseded

The bot must not say “activated” merely because it successfully sent an approval request. It must wait for the engine's final status and receipt. If the engine is unavailable, retain the request locally only as a delivery/interaction record; the engine remains the source of truth.

## 5. Reliability and audit

- Deduplicate notifications by request ID and state version.
- Use polling/reconciliation as a fallback if push delivery is unavailable.
- Use request-bound idempotency keys; repeated button presses must not create repeated decisions or activations.
- Record platform, chat/user principal, request ID, action, timestamp, API request ID and engine result. Never store credentials in conversation history or logs.
- Provide commands/views for pending requests and approval history.
- Keep message content bounded; paginate long evidence and provide a concise summary plus full-detail view.
- Fail closed: network errors, unknown states, schema mismatch, stale proposal, missing evidence or authorization uncertainty must not send an approval.

## 6. Required engine contract

The engine must implement and document the approval API and state machine described in `AI_Signal_Engine/docs/DNA_HUMAN_APPROVAL_GATE.md`. Until then, Bot_Bale remains read-only and no decision buttons may be wired to a live endpoint.

## 7. Acceptance criteria

- An ordinary user cannot approve, reject or request research.
- The owner can review the complete proposal before deciding.
- Approval is bound to the exact proposal hash and DNA base version.
- No-response, rejection, and request-research never activate DNA.
- A successful API submission is not displayed as successful activation.
- Duplicate clicks are idempotent.
- A changed/stale proposal requires a new approval.
- The bot cannot change DNA directly or execute trades.
- Integration tests cover the full engine-to-bot workflow and failure cases.

This document specifies the intended integration. It does not claim that the engine routes, notification transport, or bot approval UI currently exist.
