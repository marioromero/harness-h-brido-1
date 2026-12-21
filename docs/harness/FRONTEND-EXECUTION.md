# OpenCode UI implementation

Implement approved view specifications and existing accepted layout for PRESERVE work. Reuse approved design tokens and referenced component IDs from `.harness/design.json`. Do not select controls, rearrange hierarchy, invent visible text or redesign exceptions. If required UX decisions are missing, contradictory, inaccessible or infeasible, report BLOCK with the concrete gap/alternative for ARCH. Use only scoped approved kit extensions; do not add unapproved UI libraries.

## UI behavior and rule ownership

- Frontend owns interaction and feedback. Validate required fields, formats and values the user can correct locally. Preserve drafts, prevent accidental repeat clicks while a request is pending and display availability or permissions from the current response. Treat client checks as assistance because the underlying data can change before submission.
- For a server-backed workflow, backend owns authoritative validation, permissions, domain transitions, calculations, persistence and concurrency. Define the expected responses during planning. In FRONTEND, use small fixtures or synthetic adapter outcomes for the states the UI needs to show. Avoid adding a second rules engine or exhaustive domain tests to simulate those responses. Preserve useful existing mocks and accepted behavior when refining a packet.
- Exercise the user-visible result. For example, show an available time, submit a booking and simulate a conflict from the adapter. Verify the message and recovery, including preserving the previous booking if rescheduling fails. BACKEND verifies the integrity rule across competing requests and all relevant write paths. INTEGRATION verifies that the actual response gives the user the expected feedback and leaves the proper state intact.
- Keep real API, database and external-service implementation out of FRONTEND. For an explicitly approved local-only or offline workflow, assign rule ownership to the component that actually owns the data and test its guarantees there. When syncing to a shared server, define which decisions it must verify.

## Implementation invariants
- Preserve drafts/selections, prevent repeat submissions, keep local Save/Cancel and unsaved-change warnings as specified.
- Maintain accessible names, keyboard/focus behavior, contrast, responsive layout and affected themes. Implement specified loading, empty, error and recovery states. Preserve all permission, validation and audit contracts and applicable regression gates.
- Use the specified visible text; do not add filler or expose unauthorized actions. Preserve mandatory safety/legal/privacy text. Report missing material design instructions rather than inventing them.

- For specified entity tabs, reuse the approved control/navigation pattern and mount/request only the specified active panel data; test activation, deferred requests, permission boundaries, stale-response guards, draft/state retention and loading/error recovery. Preserve equivalent shared patterns across affected screens; report divergence to ARCH rather than redesigning.

## Findings and visual evidence
While building a workflow, notice any new server response, data rule or unresolved decision the UI needs. Include relevant findings in the existing RESULT using [BACKEND-HANDOFF.md](BACKEND-HANDOFF.md). Avoid repeating approved requirements or opening a separate task.

For view-defining or visually significant work, or when ARCH cannot inspect the candidate, capture the specified scenarios using approved tooling: exact candidate SHA, scenario, role/profile, initial/primary/expanded/error states, desktop/mobile and affected light/dark themes. Never use stale screenshots. Technical acceptance and CI, ARCH design review and owner visual acceptance are distinct. Do not certify design or owner acceptance, or publish an unverified preview. Follow the existing operations relay for an authorized preview.
