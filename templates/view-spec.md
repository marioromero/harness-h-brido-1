# View specification — <View Title>
Status: DRAFT

<!-- ARCH authors and approves this concise, zero-source-code specification. Resolve design choices using ARCH-UX.md before dispatch. No HTML, Vue/JSX, CSS or utility classes. Keep exact user-visible text in product language. Include only relevant sections and refer to existing authoritative contracts. Minor fixes preserving current layout do not need a new spec. -->

## 1. Purpose, actors and entry context
Exact user job, roles/visibility, entry points and contextual preselection. Identify canonical location of related information and what does not belong on this screen. Link domain rules instead of copying them.

## 2. Process-based flow and decision hierarchy
Ordered user decisions and dependencies; identify primary/secondary zones. Distinguish independent destinations from alternate views of the same collection; specify shared state, summary/detail scope, sorting/filter defaults, meaningful status/counts and create vs search placement when relevant. For entity category tabs, specify persistent context, exact ordered labels/component, default/roles, panel contents and when data loads (initial vs. on activation), return/draft behavior and responsive keyboard/navigation. Otherwise omit. Do not restate element inventory.

## 3. Ordered screen composition and element inventory
One row per rendered element, in reading/tab order. Use exact labels and approved component IDs; no alternatives for OC to choose.

| Region / position | Element / exact label | Component ID, variant | Value / default | Behavior / dependency |
| --- | --- | --- | --- | --- |
| | | | | |

## 4. Progressive disclosure and exceptional operations
List initial visible elements, collapsed details, exact secondary triggers, role exceptions and reveal/cancel behavior. Omit if not applicable.

## 5. Permitted microcopy and visual economy
Specify any additional exact messages or mandatory disclosures; do not repeat labels above. No filler or implementation notices.

## 6. States, work preservation, accessibility and responsive behavior
Specify view-specific loading/empty/error/conflict behavior, concise mutation feedback, affected views/state refresh, draft retention, local Save/Cancel, focus/keyboard, narrow layout and affected themes. Refer to shared rules for unchanged behavior.

## 7. Anti-degradation plan and visual acceptance criteria
For existing views, name what is recomposed and what stays unchanged. Reference the analogous accepted screen/shared pattern and any justified difference; check equivalent appearance and behavior. For tabs, check selection, deferred loading, permissions and state recovery. Require observable end-to-end everyday tasks (including alternate view/mutation/return where relevant), not just individual controls; state exclusions and preserved behavior. List observable visual checks using packet.visual_scenarios by reference, without duplicating them. Scenarios are for actual preview acceptance, not a mandatory screenshot list.
