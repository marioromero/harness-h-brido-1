# OpenCode · UI implementation

Follow the approved view specs in `architecture_refs` and the accepted composition for `PRESERVE`. Use resolved IDs, variants, tokens, order, text, initial states and dependencies. Compare inherited behavior against them. Never redesign, consult design catalogs or add libraries. Report concrete defects even in a faithful implementation. In RESULT give ARCH the task, observable harm and a feasible alternative. Preserve work and use BLOCK when safety requires a design decision.

## Functional checks

Choose the smallest relevant existing test. Reproduce a failing step first where feasible. On mobile, follow actual navigation, open the menu if needed and verify the destination before testing the form. Never force a click, widen the viewport to evade failure or weaken an assertion. Preserve keyboard, focus, permission and responsive behavior checks when functional.

ARCH reviews the rendered UI. Check all scenarios for functional constraints missing from acceptance. Preserve required regressions. Avoid a test or screenshot per scenario, duplicate device/theme matrices or appearance grading. CI runs the required suite on the candidate. Avoid repeating it locally unless mandated or needed for diagnosis. If execution is unavailable, report what was actually tested. No gate is waived.

## UI behavior and rule ownership

- The UI owns interaction, feedback and locally correctable validation. Preserve drafts, selections, local Save/Cancel and recovery. Prevent repeat submission. Use current permissions and response data. Keep required disclosures and accessible labels, focus, keyboard behavior, contrast, responsive layout and affected themes.
- For shared data, BACKEND owns effective authorization, validation, transitions, calculations, persistence and concurrent writes. Keep real service access out of FRONTEND. For approved local or offline authority, implement and test the actual client guarantees and identify any separate sync obligation.
- Reuse the interface that will survive integration. Supply lists, details and history from deterministic examples outside reusable components. Retain journey state in memory as needed. Script outcomes at the adapter boundary. Reserve temporary storage or cross-session coordination for a required scenario with approved purpose, scope, reset and retirement.
- Exercise relevant success, denial, loading, empty, conflict and retry outcomes. On rejection check feedback, authorized input and prior state. For fixes reproduce the visible failure against a controlled response. Assert client behavior and stable request and response contracts. Avoid testing fixture internals or building a second permission, transaction or calculation engine to produce a response.
- For tabs exercise the approved control/navigation pattern, initial authorized panel, deferred requests and stale-response handling. For disclosure or help check initial state, tap, hover, keyboard, dismissal, focus and draft recovery. Exercise rapid reversals and reduced motion without sleeps. Hidden controls must be unreachable.
- Across affected callers, test the specified creation, edit, save, cancellation, discard, toggle rollback or deletion as applicable. Check late replies, permission loss, retry, toast or acknowledgement and focus return. Assert the transition and absence of obsolete forms, stacked dialogs or duplicate outcomes. Report conflicts before touching the affected path.

## Findings and evidence

If a criterion appears to duplicate a server guarantee, finish the authorized UI work that can proceed. When a simpler response satisfies the criterion, use it and explain any meaningful difference in RESULT. If a binding requirement prevents safe completion, preserve work and send one BLOCK naming the exact criterion, impact and smallest change needed from ARCH. Never silently drop an assertion or change the approved packet.

Include new server requirements in the existing RESULT per [BACKEND-HANDOFF.md](BACKEND-HANDOFF.md). Report scoped behavior and exact-SHA results. Supply only named visual states requested for a material question via approved tooling. No routine screenshots, image bytes in logs or re-execution for captures. Use [the operations relay](OPERATIONS-RELAY.md) for authorized preview. OC provides technical evidence. ARCH reviews design and OWNER accepts the actual scenarios.
