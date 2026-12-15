# Active UI workflow

Use approved design tokens and indexed reusable components. Build complete workflows against typed adapters with deterministic synthetic data during FRONTEND. Keep existing applicable regression gates.

## UI behavior and rule ownership

- Frontend owns interaction and feedback. Validate required fields, formats and values the user can correct locally. Preserve drafts, prevent accidental repeat clicks while a request is pending and display availability or permissions from the current response. Treat client checks as assistance because the underlying data can change before submission.
- For a server-backed workflow, backend owns authoritative validation, permissions, domain transitions, calculations, persistence and concurrency. Define the expected responses during planning. In FRONTEND, use small fixtures or synthetic adapter outcomes for the states the UI needs to show. Avoid adding a second rules engine or exhaustive domain tests to simulate those responses. Preserve useful existing mocks and accepted behavior when refining a packet.
- Exercise the user-visible result. For example, show an available time, submit a booking and simulate a conflict from the adapter. Verify the message and recovery, including preserving the previous booking if rescheduling fails. BACKEND verifies the integrity rule across competing requests and all relevant write paths. INTEGRATION verifies that the actual response gives the user the expected feedback and leaves the proper state intact.
- Keep real API, database and external-service implementation out of FRONTEND. For an explicitly approved local-only or offline workflow, assign rule ownership to the component that actually owns the data and test its guarantees there. When syncing to a shared server, define which decisions it must verify.

## Findings for backend

While building a workflow, notice any new server response, data rule or unresolved decision the UI needs. Include relevant findings in the existing RESULT using [BACKEND-HANDOFF.md](BACKEND-HANDOFF.md). Avoid repeating approved requirements or opening a separate task.

## Interface copy

Use headings, grouping and clear labels to show scope and action. Omit subtitles, captions and hints that repeat them. If removing a sentence changes no decision or action, remove it. Fix an unclear label first. Show essential constraints, consequences, errors and recovery where needed. Keep accessible names and required disclosures. Reveal optional help on demand. Check this in the existing visual review, including narrow layouts.

If a new control is missing, request a scoped reviewed kit extension (packet design_changes/new_components); reuse existing brand/tokens, don't repeat approved branding or introduce libraries. Existing accepted appearance/behavior changes require affected owner reacceptance.

After technical verification and exact CI, use the project's approved preview start/URL/stop method from ARCHITECTURE.md; verify the served candidate SHA and synthetic/approved data, do not deploy production. Provide an accessible preview of complete workflows with actual test scenarios, exact candidate SHA, applicable roles/viewports and mock limitations. Owner must inspect and explicitly accept those scenarios/version; record feedback or receipt with every required scenario string and accepted packet identity/blob (HANDOFF.md), never infer from unrelated OK. No approval per button. Integration with real backend requires fresh acceptance of affected integrated workflows. Full Figma/triage guidance is onboarding-only (DESIGN-AND-FRONT-FIRST.md).
