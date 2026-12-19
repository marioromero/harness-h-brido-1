# Active UI workflow and UX execution

Use approved design tokens and indexed reusable components from `.harness/design.json`. Build complete workflows against typed adapters with deterministic synthetic data during FRONTEND. Keep existing applicable regression gates. Full Figma/triage guidance is onboarding-only ([DESIGN-AND-FRONT-FIRST.md](DESIGN-AND-FRONT-FIRST.md)).

## UI behavior and rule ownership

- Frontend owns interaction and feedback. Validate required fields, formats and values the user can correct locally. Preserve drafts, prevent accidental repeat clicks while a request is pending and display availability or permissions from the current response. Treat client checks as assistance because the underlying data can change before submission.
- For a server-backed workflow, backend owns authoritative validation, permissions, domain transitions, calculations, persistence and concurrency. Define the expected responses during planning. In FRONTEND, use small fixtures or synthetic adapter outcomes for the states the UI needs to show. Avoid adding a second rules engine or exhaustive domain tests to simulate those responses. Preserve useful existing mocks and accepted behavior when refining a packet.
- Exercise the user-visible result. For example, show an available time, submit a booking and simulate a conflict from the adapter. Verify the message and recovery, including preserving the previous booking if rescheduling fails. BACKEND verifies the integrity rule across competing requests and all relevant write paths. INTEGRATION verifies that the actual response gives the user the expected feedback and leaves the proper state intact.
- Keep real API, database and external-service implementation out of FRONTEND. For an explicitly approved local-only or offline workflow, assign rule ownership to the component that actually owns the data and test its guarantees there. When syncing to a shared server, define which decisions it must verify.

## Conceptual view specifications and UX composition

- **Blueprint authority (`docs/project/architecture/views/<view-id>.md`):** Whenever a packet defines a new screen/modal workflow or materially reorganizes/extends an existing view, ARCH provides an `APPROVED` conceptual view specification authored from `templates/view-spec.md` (with zero source code) in `packet.architecture_refs`. Minor literal, copy, bug or adapter fixes that preserve an approved layout omit view-spec updates.
- **Process-based hierarchy:** Screen organization, reading sequence and tab order must follow the user's real workflow and antecedent decision dependencies (identifying who/what first, dependent options and conditional inputs next, availability/scheduling once constraints are known, total/summary review, confirmation)—never raw database columns, DTO property order or adapter convenience. Entry from a contextual trigger (such as a calendar slot or parent record) preloads known context without breaking the natural workflow order.
- **Progressive disclosure:** Optimize the primary layout for the everyday path. Keep secondary breakdowns collapsed initially under a clear view trigger, and hide exceptional or role-restricted operations (such as administrative overrides and mandatory reason inputs) behind discrete secondary triggers. Reveal exception controls compactly in context only when activated, allow canceling the exception without losing the surrounding draft, indicate active overrides subtly without raw audit clutter, and omit unauthorized triggers completely while preserving all permission, validation and audit guarantees.
- **Consistency without artificial uniformity:** Reuse approved tokens, interaction patterns and `design.json` controls so every screen belongs to one coherent product, while adapting composition to the workflow's nature (schedules, forms, detail records, settings). Avoid nested purposeless cards, arbitrary dividers, duplicate labels or bespoke per-screen styling. When extending an existing view, recompose the affected section holistically so cumulative fixes never degrade hierarchy or stack extra permanent fields, buttons and paragraphs.
- **OpenCode compliance:** Implement the exact element inventory, control nature, sequence, progressive-disclosure rules, responsive behavior and microcopy defined in the referenced view spec. Never improvise screen hierarchy, expose exceptional controls permanently or silently alter ARCH's design. If a view rule is technically infeasible, contradictory or harms accessibility/contracts, report the issue and propose a concrete alternative via `BLOCK` (or issue evidence) instead of redesigning unilaterally.

## Component selection policy

Select controls according to data growth, cardinality, frequency and error cost:

| User decision / need | Preferred control pattern |
| --- | --- |
| Select one entity from a potentially large or growing catalog | Predictive single autocomplete (integrated search + selection; async-ready adapter contract, never a raw unbounded `<select>` or redundant search + select + duplicate list) |
| Select multiple entities from a growing catalog | Predictive multi-autocomplete with removable selected items/chips |
| Choose among a few small, stable, known options | Standard select, radio group or segmented control suited to space and comparison need |
| Compare mutually exclusive choices simultaneously (manageable set) | Radio buttons or segmented control |
| Toggle a clear binary on/off feature or state | Switch (never use a switch for two independent categories requiring an explicit choice) |
| Select independent options or confirm an explicit statement | Checkbox |
| Run a derived contextual task without cluttering the main view | Modal (sized proportionally to content; never cram a complex form into a narrow default modal), popover or contextual menu by complexity |
| Inspect secondary details or advanced metadata | Collapsible disclosure section (never hide information essential for a safe primary decision) |
| Browse or manage record collections | Table, list or cards matched to record density, with bounded pagination and search over the target set |
| Inspect and pick temporal availability | Workflow-matched calendar/time selector clearly distinguishing free, occupied and blocked slots without artificial time restrictions |
| Trigger a rare or administrative exception | Discrete secondary action with inline progressive disclosure |
| Confirm a destructive or high-impact irreversible operation | Contextual confirmation proportional to risk |

If a required control is missing from `.harness/design.json`, request or use a scoped reviewed kit extension (`packet.design_changes` / `new_components`); reuse existing brand/tokens without introducing unapproved UI libraries.

## Interface copy, work preservation and accessibility

- **Microcopy economy:** Every visible text element must justify its presence. Keep functional headings, clear field labels, relevant values/states, indispensable constraints, actionable errors, necessary confirmations and required legal, clinical, privacy or safety disclosures. Omit subtitles/captions that repeat headings, obvious usage explanations, technical/adapter/mock notices inside normal forms, repeated values already visible, permanent explanations of rare exceptions and filler prose. If removing a sentence changes no user decision or action, remove it; fix an unclear label first.
- **State and draft preservation:** Place Save and Cancel actions close to the modified section rather than behind distant global buttons. Warn before discarding unsaved edits when appropriate. Never silently clear drafts, reset explicit user selections, lose input on conflict/validation errors or trigger jarring reloads/reordering.
- **Accessibility and themes:** Maintain full keyboard operability (logical tab order, visible focus, arrow/Enter/Escape handling in autocompletes, modal focus containment and focus return), accessible labels, contrast compliance, consistent light and dark themes, loading/empty/error states and clean responsive behavior on narrow/mobile screens.

## Findings for backend

While building a workflow, notice any new server response, data rule or unresolved decision the UI needs. Include relevant findings in the existing RESULT using [BACKEND-HANDOFF.md](BACKEND-HANDOFF.md). Avoid repeating approved requirements or opening a separate task.

## Candidate visual evidence, stable preview and three-level acceptance

Keep the three levels of verification strictly separate:
1. **Technical acceptance:** contract validation, automated tests and exact-SHA CI.
2. **ARCH UX/UI design review:** before asking the owner to inspect, ARCH evaluates visual hierarchy, workflow sequence, density, component selection, progressive disclosure, microcopy economy, responsive layout, theme parity and accessibility. For view-defining or visually significant packets (or whenever ARCH cannot inspect `localhost` directly), OpenCode produces verifiable candidate-bound visual captures using existing project/browser tooling (no unapproved external services or dependencies), covering initial state, primary flow, expanded progressive-disclosure exceptions, relevant error states, desktop and mobile viewports, and light/dark themes when affected—identifying exact commit SHA, scenario, role/profile and state (never stale screenshots).
3. **Owner visual acceptance:** after technical and ARCH UX reviews pass, serve the exact authorized SHA on the project's **configured permanent loopback preview URL and port** from `docs/project/ARCHITECTURE.md` / `OPERATIONS.md` via `HH-OPS PREVIEW` ([OPERATIONS-RELAY.md](OPERATIONS-RELAY.md)), visibly marked MOCK / SYNTHETIC during FRONTEND without rotating ports across fixes or deploying to production. Present a concise checklist of complete scenarios, synthetic test accounts/roles, viewports, mock boundaries and exact SHA. Owner must inspect and explicitly accept those scenarios/version; record feedback or receipt with every required `visual_scenarios` string and accepted packet identity/blob ([HANDOFF.md](HANDOFF.md)), never inferring approval from CI or an unrelated OK. Existing accepted appearance/behavior changes and later INTEGRATION with the real backend require fresh owner acceptance of affected workflows.
