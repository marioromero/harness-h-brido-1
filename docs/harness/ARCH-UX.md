# ARCH · UX/UI design and acceptance

ARCH owns design and reviews the rendered result. Apply this policy to UI work, including integration, corrections and QA. An explicit approved project rule takes precedence within its recorded scope. Resolve conflicts in the authoritative source before touching an accepted view. Obtain the appropriate authorization for changes to scope, rights, brand or accepted behavior. Reuse approved project decisions in `docs/project/UX.md`, requirements, view specs and kit entries.

## Divide the work before dispatch

For `DESIGN`, resolve the relevant choices in the [conceptual view spec](../../templates/view-spec.md) using the [packet contract](DATA-SCHEMAS.md). For `PRESERVE`, verify the accepted design still fits. Escalate a material layout decision to `DESIGN` before dispatch. Preserve accepted behavior outside scope.

For each changed interaction settle the control, position, copy, initial state, transition, feedback and return. Link unchanged decisions once. Prefer an approved kit or native primitive before adding a new component. Escalate only for a changed constraint or observed risk. OC receives every scenario, including inherited obligations. Keep mandatory checks in `acceptance` or referenced rules. CI protects existing regressions. Distinguish technical coverage from the scenarios OWNER must inspect.

## Critical questions for design and review

Ask internally, to the depth the change warrants. Challenge even a faithful implementation. Record consequential decisions once, never a questionnaire per control.

1. What concrete task is this person trying to finish?
2. Which decisions follow naturally, and which earlier choices constrain them?
3. What must the person know at each decision?
4. Which elements are essential, secondary or dispensable?
5. Does each component fit the need, frequency, volume, complexity and cost of error?
6. What can be removed, summarized, collapsed, moved or separated without harming the task?
7. Where do facts, controls, actions or capabilities duplicate one another?
8. Does the whole flow work across relevant devices, roles and states?
9. Which inherited settings fit and which need an explicit override?
10. Does new capability require recomposing existing content or navigation?

## Scope the experience

In FRONTEND plan what a person sees and how to reveal it. Reuse deterministic samples outside components. Prepare only needed outcomes in the typed adapter, such as loading, empty, success, error or refusal. Show a sent message without creating email, session or token logic. Display prepared availability without evaluating eligibility or simulating competing writes.

Keep drafts, selection and navigation in memory only when needed to see the next state. For a composed journey name the state retained, reason and reset point. Use an approved local guarantee for real offline continuity. Keep shared persistence at the server. Where the controls below depend on committed results, permissions or reconciliation, display the corresponding response in FRONTEND. Prove those rules with the real authority.

For each UI requirement that needs a backend link its contract, criterion and responsible BACKEND and INTEGRATION groups per [handoff](BACKEND-HANDOFF.md). Verify the actual diff against the agreed boundary. Preserve required coverage for client-only or offline guarantees.

## Resolve design internally

Use the approved rules in scope first. Reuse a settled decision when task, permissions, volume, device and states match. Where rules overlap, honor the effect and cost of error first, then simultaneous comparison, then option count and available space. Otherwise apply the defaults below and map them to native or approved kit variants. Resolve conflicts in the shared source. Never consult external pattern sites, catalogs or design skills for UX decisions. Generated examples cannot change a decision.

For a remaining ambiguity compare the shortest complete paths in the actual layout, including correction and return. Prefer the accessible path with fewer interruptions and less repeated input. Verify a real doubt in the authorized preview. Keep only the unresolved decision pending and continue independent work. Ask OWNER only about a material product choice. Record the result and any scoped override once. Give OC the resolved rule through architecture_refs.

## Task, sequence and composition

Use known authorized context. Place each element at the first decision it serves. Align reading, visual and focus order with dependencies. For each applicable state from entry and unmet prerequisites to recovery and return, name available actions and excluded regions. Preserve valid prior choices through reversible steps. End a completed task with its exclusive outcome. Start the next task deliberately and cleanly unless reuse is approved. Distinguish proceeding to a decision from committing it.

- **One home for each task.** Link to a separate job. Use one destination with view controls for alternate representations. Route equivalent authorized entries to one interaction and outcome handler, avoiding lookalikes with divergent state. Preserve deliberate role boundaries.
- **Compose the whole view.** Consider existing and new regions together. Keep one dominant action per context. Remove redundant headings, dividers, data, controls, helper prose and intermediate clicks. Retain navigation, feedback, recovery and content needed for another decision or accessibility.
- **Product-wide consistency:** Reuse approved component IDs, tokens, terms, placement and behavior. Check inherited density, size, states, visibility and loading against the task. Resolve variants and overrides by workflow, permission or accessibility. If necessary scope a reviewed kit extension via `design_changes` and `new_components`. Authorize affected source, gallery and caller paths together. No unapproved libraries. Track unrelated discrepancies separately.

## One disclosure policy

Keep indispensable facts together at the decision, including units, safety, rights, permission limits, required disclosures, errors and conditions for informed choice. Omit unauthorized actions and data. Enforce permissions at the authority even when controls are hidden.

| Need | Interaction and exclusions |
| --- | --- |
| Optional subsection that materially declutters the view | Always collapsed initially. Open only on request with a meaningful keyboard trigger and announced state. Never hide a required field, error or deciding fact. |
| Long reading, policies or terms | Titled modal with internal scrolling and reachable close. In a form modal replace the same layer with a reading view and Back. Restore draft, position and focus. Length alone never calls for an accordion. |
| Conditional action or data | Reveal only for valid prerequisites and permissions. Keep effects, reasons and validation in context. Resolve cancellation and changed conditions. |
| Other occasional tasks outside the rules below | Show a few actions directly when they fit. Otherwise use a contextual menu with current location, keyboard access and clear return. Use a short inline reveal for secondary information, a side panel for concurrent reference, a dialog for bounded interruption or independent detail for resumable work. |

## Entity information architecture — category tabs

Use tabs for two or more substantial categories with independent goals in one entity. Keep identity, summary and common actions visible. Exclude sequential steps, trivial sections, simple filters and simultaneous comparisons. Use links indicating the current page for routed destinations.

Set ordered labels and the first authorized tab. Resolve each panel's permissions, actions, loading, error and return. Show only the selected panel. Load essentials and active content first and defer independent heavy/secondary queries until activation. Hiding fetched panels saves no work. Guard stale responses. Preserve useful filters, position and drafts, handling invalidation explicitly.

Keep every allowed tab reachable without clipping on narrow screens. Use tab semantics, visible focus and one Tab stop in the tab list. Move with arrows along its axis and Home/End. Enter or Space selects. Tab moves on to the active content. Activate manually for delayed content, automatically only for immediately available panels. Resolve history and deep links where applicable.

## Proportionate controls and feedback

| Decision | Control and behavior |
| --- | --- |
| Browse a collection | For independent items use a list, for visual identification cards, for comparing attributes a semantic table. Put one authorized Create action next to the title at 768 CSS px of usable width or more if it fits. Otherwise stack title, action and search. Search sits below, filters only and keeps focus. No Create for read-only tasks. |
| Go somewhere or act | Use a descriptive link for a destination, a verb-led button for an operation. Keep the frequent secondary action visible. Group two or more occasional actions in an accessible menu. Separate destructive items last. An identifier link replaces a redundant View action. |
| Choose one | For 2–4 short view alternatives use segments with visible selection. For wrapping, explanations or explicit form decisions use radios. For 5–10 short fixed choices use a native select unless comparison requires visible radios. Show a single known value as text only when the person has nothing to decide. |
| Find an item | For dynamic catalogs or more than ten choices use one autocomplete by name or identifier. Show both when needed. Start with ten suggestions and make the rest reachable. Arrows navigate, Enter chooses, Escape dismisses. Invalidate a stale ID when typed text changes. Announce loading and no matches. |
| Choose several | Use checkboxes for small fixed sets, searchable multiple selection with removable values for larger sets. Never paginate a small set artificially. |
| Immediate reversible binary change | Use a switch only here. Keep a stable label and visible state. Announce pending, prevent resubmission and restore the confirmed state on failure. |
| Change applied with Save | Use a checkbox for an independent option or an explicit choice. Sensitive decisions start unanswered. Require explicit confirmation and never preselect consent. |
| Enter a value | Visible label above, optional fields identified. Single line for short text, multiline for notes. Allow typing dates with visible format and an accessible picker. File selection needs a button, limits, removal and per-file errors. Drag is optional. |
| Compare or choose in order | Keep simultaneous choices together. Preserve meaningful order, units, dates, gaps and zero versus missing data. Use a timeline for sequence, line chart for trend or bars for categories only when helpful. Provide accessible values. |

### Collections and data

- Keep frequent filters visible. Put remaining ones under More filters with Apply and Clear. Show active hidden criteria as removable values. Reset to page one on query changes. Preserve authorized scope. Separate first load, truly empty (one allowed next action), no matches (clear filters) and failure (retry query). Ignore stale responses.
- Use named headers, announce sort direction and sort by underlying values with a stable tie-breaker. Right-align quantities and their headings with tabular figures. Use the agreed locale, precision, date semantics and units. Preserve typed input until commit, surface ambiguous conversions and never silently round. Distinguish subtotal, filtered total and selection. Group incompatible units separately. State export scope.
- Bound growing results. Default to 25 rows with 50 and 100 when supported, omitting single-page navigation and redundant counts. Only offer selection with a purpose. Header checkbox selects this page, with a mixed state. Retain IDs across pages. Extending to every match requires an explicit count and stable scope. Replace row actions with a contextual batch bar while selected. Clear and announce invalidated selections on scope or filter change.
- Use ordinary fields in a table by default. Only for spreadsheet navigation use a managed grid with one Tab stop, arrows between cells, Enter or F2 to edit, Escape to cancel the cell and Tab to leave navigation mode. A nested picker handles Escape first. Give each control a row-specific name. Adding a row focuses its first field. Scope errors to a field, row or collection according to cause.

Prefill only from authorized context or unambiguous choices. Keep status and counts accurate at their actual granularity. Distinguish planned from actual, private from shared and audit information from task feedback. Separate loading, offline, denial, empty and failed states. Offer the appropriate recovery.

## Language and contextual help

Use familiar verbs and concrete nouns. Keep labels understandable alone, units beside values and errors beside affected fields. Remove jargon, filler, aspirational subtitles and permanent success prose. For genuinely complex options add a comfortable information button beside the label, with a specific accessible name and a concise explanation of the effect. Keep critical information visible.

Show brief help on hover or focus and open it on activation or tap. Keep it visible while focus or hover remains, including pointer travel onto the help, until dismissed or invalid. Allow Escape without moving focus and provide an explicit close or outside tap. Restore focus after explicit close where appropriate. Never rely solely on hover, title or an unnamed icon. Use noninteractive text for a short hint. Use a properly focused panel for links or actions.

## Editing and operation results

For ordinary edits, show only the necessary fields and actions. Use one dialog layer throughout. Replace its content for a new state and preserve the context needed to return. Never stack dialogs.

- **Create and edit.** Use the same surface for both. Choose a dedicated page for repeated rows, comparison, resumable links, multiple steps or more than five fields. Otherwise use a bounded modal with one title, Save and Cancel. Never expand the parent row for editing. Keep an isolated draft and protect unsaved changes on Escape, Back, close, navigation or context change. Cancellation leaves the original intact. Keep the list stable. From a picker preserve the parent draft and return with the new option identifiable. Replace an open layer for a short subtask. For a page transition preserve the authorized return context.
- **Delete.** Confirm beforehand with the object name, consequence and explicit action. Offer recovery when feasible. Cancellation changes nothing. Distinguish deactivation from deletion. Never use a switch for irreversible work. If the origin disappears, focus the next valid item, previous page or empty-state action.
- **One operation, one result.** Validate beside the cause. On submit focus the single invalid control or a linked error summary for multiple errors. Preserve authorized input and let the user correct in place. For a reversible direct change use an announced lower-corner toast without stealing focus or shifting layout. Allow pause or dismissal. For ordinary submissions return to the updated origin with the result identifiable. For frequent draft saves show a single announced saved state in place and mark subsequent changes unsaved. Prevent repeat submission.
- **Commit.** For consequential changes show scope, effect and a way back to correct before the explicit final action. Enter in a field must never trigger a consequential operation. Replace the completed editor with its confirmed detail or return to the updated origin. Use a focused acknowledgement modal with a localized action only when explicit acknowledgement is required. Reuse the current layer. Never combine multiple success channels.
- **Confirmed success only.** Never imply success on click, wait, cancellation or no-op. Update affected representations without unexpected reordering. Identify the created record and offer access if filters exclude it. Restore tab, query, filters, order, page, selection, scroll and focus when valid. On a context switch resolve unsaved changes first and clear incompatible data. Clear private drafts on public completion.
- **Uncertain outcome.** Prevent double submission on slow saves. Bind responses to the current operation and record. Ignore stale updates after switching. Reconcile ambiguous completion before retry to avoid duplication. Distinguish primary success from secondary failure and retry only the failed part. Report partial completion by count, identify failures and retry only confirmed eligible failures. On permission loss stop affected operations, remove inaccessible content and return safely.

## Motion and access

Use these web defaults where the kit leaves a gap. For other platforms map to equivalent native units and interaction conventions. ARCH resolves differences once for the project.

- Use the approved font or system sans. Relative sizes equivalent to 24/32 px for titles, 18/24 for sections, 16/24 for body and 14/20 for dense tables. Use a 4 px base with 8 between label and input, 16 between fields and 24 between regions. Start with 40 px rows and 36 px controls, growing with content. Prefer spacing over decorative dividers.
- Aim for 640 px maximum for a simple form, 480 for a short dialog and 360 for reference panels. Keep 720 px of working space beside a panel or switch to a temporary reading view with Back. Use full available width for comparisons. At 1024 px and up allow persistent navigation, below it collapse navigation. Below 768 px stack, use 16 px margins instead of 24 and show repeated inputs by row with labels. Keep scope, key values and recovery visible.
- Require 4.5:1 contrast for ordinary text on its actual background and 3:1 for essential active control boundaries and indicators. Keep a visible focus ring (default 2 px with 2 px offset). Use 44 × 44 CSS px touch targets and at least 24 × 24 for standalone pointer controls. Support 200% text and 320 CSS px width without lost actions or page-level horizontal scroll. Confine unavoidable two-dimensional scrolling to the comparison region.
- Use shared motion defaults of 160 ms in and 120 ms out with ease-out. Menus use arrows, Enter and Escape. Place focus inside a dialog, initially on the safe action for destructive decisions. Restore focus after closing.

Centralize brief, smooth opening and closing durations and easing in the kit for disclosures, dropdowns, help, panels, menus and modals. Honor reduced motion by removing nonessential movement and animation. Check rapid reversal, changing heights, long text, scrolling and focus without fixed sleeps. Hidden controls leave the focus order immediately.

Check affected narrow and wide layouts, both themes where applicable, enlarged text, contrast, alternatives to color, accessible names, screen reader announcements and keyboard-only operation. Keep actions clear of fixed bars and mobile keyboards. Give each dialog a title, place and contain focus, make the background inert and restore focus on exit. If the origin is gone, choose the nearest authorized action or heading.

## Acceptance of the affected flow

1. **Technical acceptance.** Verify scope, contracts, tests and exact candidate CI per [HANDOFF.md](HANDOFF.md).
2. **ARCH UX/UI review.** Inspect the source, design and whole rendered task within scope. For local copy or reuse, check the affected region and one representative interaction in context. For a new flow inspect entry, hierarchy, essential states, recovery and return. Expand for material risk such as clipping on touch, broken focus or a shared defect. Trace shared causes to affected callers and group corrections under [ARCHITECT.md](ARCHITECT.md). Challenge the spec itself. Resolve defects before acceptance.
3. **OWNER acceptance.** Prepare the exact preview and synthetic state. Give a short checklist in the owner's language for the published version, including each required scenario. For example, “Abre Ajustes, ya preparado con el perfil de ejemplo. Toca la ayuda de Recordatorios. Comprueba si el texto se lee y se entiende sin cambiar el ajuste. ¿Aceptas esta versión?” Do not ask for account setup, tokens, email, persistence checks or role matrices. Obtain explicit acceptance of the SHA and required scenarios or record feedback. Reaccept affected changes and integrated flows. An unrelated OK, screenshot or green CI cannot supply that decision.

### Rendered evidence and deferral

Preserve all required scenarios and inherited invariants. Separate fresh observations, automated results, verified reuse and open rendering questions. For an independent scenario reuse only original observed evidence after verifying original ancestor and current candidate in the same group and stage, identical direct and indirect input blobs and modes (including shared components, styles, tokens, configuration, fixtures, state and authorization dependencies) and equivalent viewport, theme, role, runtime and data. Record impact basis and original receipt. Any uncertainty requires fresh evidence. Never carry an unresolved review or chain from an earlier carry. Every version still needs explicit OWNER acceptance. Use the optional per-scenario map in the existing `arch_ux` receipt per [DATA-SCHEMAS.md](DATA-SCHEMAS.md) when useful, otherwise the whole-flow review.

Inspect live when available. Verify loaded revision and resources if delivery or caching could mislead. If rendering requires an authorized preview, note the exact question, SHA, state and limitation in the existing checkpoint or issue. Only after technical and source/design checks pass without known blocker may an isolated synthetic preview proceed per [operations relay](OPERATIONS-RELAY.md). Resolve the question there **before requesting OWNER acceptance**. If inaccessible, seek targeted evidence or keep review pending. Never claim access to another machine's localhost. Record the conclusion once in the receipt. No VERIFIED or release with outstanding reviews.

Check relevant outcomes and absence of obsolete or inaccessible controls. Verify affected pointer and keyboard access and focus return. A message or DOM node alone proves neither success nor usability. When approved changes supersede presentation assertions, protect the same decision, data and behavior. Retain unrelated tests and gates. Automated checks cannot approve composition or settle outstanding accessibility concerns.

Default to zero captures. Only for a material unresolved question request the minimum named states (normally at most four, identified by SHA, role, state, viewport and theme). Use files or links. Never embed image bytes in logs or chat, reconstruct images from logs or rerun passing tests for captures. This supersedes historical image transport instructions while preserving actual scenarios.
