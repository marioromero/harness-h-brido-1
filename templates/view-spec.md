# View specification — <View Title>
Status: DRAFT

<!-- Conceptual UX/UI blueprint authored and maintained exclusively by ARCH at:
docs/project/architecture/views/<view-id>.md (set Status: APPROVED before linking
in packet.architecture_refs).

STRICT NO-CODE RULE:
Never include source code, HTML tags, JSX/Vue/template markup, CSS rules,
utility classes or implementation snippets. Write this specification in clear,
exhaustive conceptual prose and structured lists/tables, as a senior UX/UI
designer explaining every element OpenCode must render, its control nature,
its exact order in the human workflow and its interactive behavior.

PROPORTIONALITY:
Create or update a view specification when defining a new screen/modal workflow
or materially reorganizing/extending an existing view. Do not create view specs
for minor literal edits, isolated copy tweaks, bug fixes or adapter adjustments
that preserve an already approved screen anatomy.

LANGUAGE:
Follow the project contract language policy (concise English by default, or the
project's chosen language when project policy specifies it). Always write exact
user-visible headings, labels, triggers and error messages verbatim in the
product's actual user-facing language. -->

## 1. Purpose, actors and entry context
- **Primary user goal:** What concrete task the user completes in this view.
- **Authorized roles and visibility boundaries:** Which roles access this view, what permissions alter available actions, and which controls must be completely absent (not merely disabled) for unauthorized roles.
- **Entry points and contextual preselection:** How the user arrives here (direct navigation, contextual slot, parent record, derived action) and which values arrive preselected without breaking the natural workflow hierarchy below.

## 2. Process-based flow and decision hierarchy
- **Real-world sequence:** Ordered steps matching how the user thinks and decides in daily work (never raw database columns, DTO property order or adapter structure).
- **Antecedent dependencies:** Explicit chain of which earlier selection filters, enables, calculates or constrains later choices (for example: subject/context first, dependent options and modality next, conditional details only when triggered, availability/scheduling once duration and constraints are known, summary/total review, final confirmation).
- **Visual priority:** Primary focal zone, supporting context and low-emphasis secondary metadata.

## 3. Ordered screen composition and element inventory
Describe the layout from top to bottom (and across columns/regions where applicable). List every semantic group and every web element OpenCode must render in reading and tab order:

1. **Region / Group 1 — <Functional Heading or Unheaded Group Purpose>**
   - **Element 1.1 — <Exact Visible Label or Element Name>**
     - *Control nature:* Exact control pattern per `docs/harness/FRONTEND-EXECUTION.md` Component Selection Policy and approved `.harness/design.json` component ID (e.g. predictive single autocomplete, predictive multi-autocomplete with removable chips, standard select, radio/segmented control, binary switch, checkbox, proportional modal, popover/menu, collapsible section, table/list/cards, workflow calendar).
     - *Displayed data and state:* Values shown, formatting, placeholder only if non-redundant, default state and scaling assumption (e.g. async-ready catalog search vs. fixed short list).
     - *Rules and dependencies:* Required vs. optional, local validation, and how changing this control updates dependent elements without silently discarding valid user input.
     - *Priority:* Primary input / secondary control / read-only summary.

2. **Region / Group 2 — <Functional Heading or Unheaded Group Purpose>**
   - *(Continue in exact top-to-bottom interaction order for all regions, summaries and action bars.)*

## 4. Progressive disclosure and exceptional operations
- **Initially visible (everyday path):** Exact set of controls and summary values visible on initial load so routine tasks remain fast and uncluttered.
- **Collapsed secondary details:** Breakdowns or reference details closed by default (exact trigger label, what appears when expanded, and distinction between viewing details vs. editing values).
- **Exceptional or role-restricted actions:** Rare overrides, adjustments, justifications or advanced options that must NOT appear as permanent form fields:
  - *Discrete trigger:* Exact secondary action label, placement and authorized role(s).
  - *Expanded inline/contextual controls:* Exact fields revealed only upon activation (e.g. adjusted value and mandatory reason) integrated compactly in context.
  - *Cancel and active-state indicator:* How canceling restores the configured value without losing the rest of the draft; how an active override is subtly indicated in the summary without exposing raw audit metadata.
  - *Preserved guarantees:* Underlying validation, permission and audit rules retained intact behind the simplified presentation.

## 5. Permitted microcopy and visual economy
- **Authorized visible text:** Exact view title, section headings, field labels, discrete action triggers, essential decision constraints, actionable error messages, required confirmations and mandatory legal/privacy/safety disclosures.
- **Explicitly prohibited noise:** No subtitles repeating titles, no obvious usage explanations, no technical/adapter/mock notices inside normal workflows, no duplicate display of values already visible nearby, no permanent instructions for rare exceptions and no decorative filler prose.

## 6. States, work preservation, accessibility and responsive behavior
- **Initial, loading and empty states:** What renders while waiting for adapter data or when a search/collection returns zero results.
- **Validation, conflict and error recovery:** Where actionable errors appear; strict preservation of user drafts and explicit selections when an operation fails or conflicts; pending-submit protection against accidental double clicks.
- **Local Save/Cancel and unsaved changes:** Placement of primary and secondary actions close to the modified section (avoiding distant global buttons for local edits), unsaved-changes warning rules and risk-proportional confirmations for destructive actions.
- **Accessibility and themes:** Keyboard tab sequence, visible focus rings, arrow/Enter/Escape behavior on predictive controls, modal focus trap and focus return, accessible names/ contrast and parity across light and dark themes.
- **Responsive / small-screen layout:** How multi-column regions, tables, calendars, modals or action bars adapt cleanly on narrow/mobile viewports without horizontal overflow or hidden primary actions.

## 7. Anti-degradation plan and visual acceptance criteria
- **Holistic recomposition (required when modifying an existing view):** How new requirements are absorbed by reorganizing the affected section as one coherent product screen—preventing cumulative visual degradation (no arbitrary extra cards, nested borders, stacked fields or excess buttons). State `Initial view definition` for brand-new views.
- **ARCH UX review and candidate visual evidence:** Required candidate-bound captures (exact SHA, role/profile, desktop + mobile, affected light/dark themes, initial state, primary flow, expanded progressive-disclosure exceptions and key error state) and layout quality checks ARCH verifies before involving the owner.
- **Owner visual scenarios:** Exact user-observable scenario strings mapped verbatim to `packet.visual_scenarios`.
