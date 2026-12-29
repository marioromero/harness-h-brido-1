# View specification - <View Title>
Status: DRAFT

<!-- ARCH uses ARCH-UX.md before approval. Keep only resolved, relevant decisions in product language. No source code, extra questionnaire or duplicate of shared rules. Link unchanged decisions. Cite shared research once in frontend architecture and keep only local rationale and relevant sources here. -->

## 1. Purpose, actors and entry context
Task and observable outcome, permitted roles, entry and return, known context. Identify the canonical home for related work and relevant exclusions.

## 2. Process-based flow and decision hierarchy
Order decisions by dependency. Name what must be known at each point and which regions serve it. Resolve destinations versus alternate representations, collection/detail, ordering, actionable summaries and status where relevant.

## 3. Ordered screen composition and element inventory
Show retained elements in reading and focus order. Make purpose and placement clear from the decision served. Use approved IDs, precise choices and exact labels. Check inherited settings and name relevant overrides. Reference an unchanged shared pattern once.

| Region / position | Element / exact label | Component ID and variant | Initial value and visibility | Decision served / dependency |
| --- | --- | --- | --- | --- |
| | | | | |

## 4. Progressive disclosure and exceptional operations
Only where applicable, resolve trigger, condition, permission, reveal, cancel and return. Resolve optional sections (initially closed), reading and help in context. Name any same-layer transition and focus target. For independent categories define shared context, ordered labels, initial authorized tab, panel actions and data (initial vs. on activation), access, navigation and state recovery. Reference the inventory.

## 5. Permitted microcopy and visual economy
Only additional exact messages, units and indispensable disclosures. Give optional help a specific accessible name and brief text. Omit repeated labels and filler.

## 6. States, work preservation, accessibility and responsive behavior
Resolve loading, empty, error, conflict, retry, feedback, cross-view updates, draft retention, local Save/Cancel, keyboard, narrow layouts and themes where behavior differs from shared rules. Name the committed result, return destination, focus fallback and any relevant motion or touch behavior. Link scoped exceptions. Explain which changes remain visible during navigation. Specify persistence across reloads or sessions only when the task depends on it.

## 7. Anti-degradation plan and visual acceptance criteria
For existing views, identify what stays, moves, combines or disappears and why. Reference the analogous accepted screen/shared pattern and justified differences. Link packet.visual_scenarios once. Cover observable outcomes of the complete affected flow, including pre-existing controls, secondary paths, return, permission feedback and deferred loading as applicable. Identify representative responses and what the person sees or can do next, including what must be absent at each applicable transition; resolve exclusive committed outcome vs draft, failure/retry, clean new task and genuine return where applicable. Link the state/absence and evidence rules in `docs/harness/ARCH-UX.md` rather than duplicating them. Link shared guarantees by requirement ID. Scenarios do not mandate captures.
