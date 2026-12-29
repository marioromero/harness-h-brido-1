# OpenCode · UI implementation

Follow the approved view specs in `architecture_refs` and the accepted composition for `PRESERVE`. Use specified component IDs, variants, tokens, order, text, initial states and dependencies. Compare actual inherited behavior to those decisions. Never silently redesign or add libraries. Report a concrete defect even when the result matches the spec. Give ARCH the affected task, observable effect and a feasible alternative in the current RESULT. If safe completion requires a design decision, use BLOCK instead. Preserve work.

## UI behavior and rule ownership

- The UI owns interaction, feedback and locally correctable validation. Preserve drafts, selections, local Save/Cancel and recovery. Prevent repeat submission. Use current permissions and response data. Keep required disclosures and accessible labels, focus, keyboard behavior, contrast, responsive layout and affected themes.
- For shared data, BACKEND owns effective authorization, validation, transitions, calculations, persistence and concurrent writes. Keep real service access out of FRONTEND. For approved local or offline authority, implement and test the actual client guarantees and identify any separate sync obligation.
- Reuse the interface that will survive integration. Supply lists, details and history from deterministic examples outside reusable components. Use in-memory changes across navigation only as needed. Script outcomes at the adapter boundary. Reserve temporary storage or cross-session coordination for a required scenario with approved purpose, scope, reset and retirement.
- Exercise relevant success, denial, loading, empty, conflict and retry outcomes. On rejection check feedback, intact input and previous state. For fixes reproduce the visible failure against a controlled response. Assert client behavior and stable request and response contracts. Avoid testing fixture internals or building a second permission, transaction or calculation engine to produce a response.
- For disclosures and tasks on demand, verify visibility, activation, cancellation, return focus and draft retention as specified. For tabs use the approved control/navigation pattern. Check authorized panels, initial selection, deferred requests, stale responses and recovery. Keep unchanged callers consistent and flag divergences.

- Follow the approved edit and result patterns across equivalent callers. Exercise modal save, cancel, discard and retry, toast dismissal or acknowledgement and focus return as applicable. In existing regressions assert both the intended transition and absence of obsolete forms, duplicate outcomes or stacked dialogs. Flag conflicting instructions before implementing the affected path.

## Findings and evidence

If a criterion appears to duplicate a server guarantee, finish the authorized UI work that can proceed. When a simpler response satisfies the criterion, use it and explain any meaningful difference in RESULT. If a binding requirement prevents safe completion, preserve work and send one BLOCK naming the exact criterion, impact and smallest change needed from ARCH. Never silently drop an assertion or change the approved packet.

Include new server requirements in the existing RESULT per [BACKEND-HANDOFF.md](BACKEND-HANDOFF.md). Report scoped behavior and exact-SHA results. Supply only named visual states requested for a material question via approved tooling. No routine screenshots, image bytes in logs or re-execution for captures. Use [the operations relay](OPERATIONS-RELAY.md) for authorized preview. OC provides technical evidence. ARCH reviews design and OWNER accepts the actual scenarios.
