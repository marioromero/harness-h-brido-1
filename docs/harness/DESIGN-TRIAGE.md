# Adaptive design triage — before the Figma Make prompt

**Purpose:** determine the smallest coherent visual system and appropriate frontend/styling technology for this project. Do not assume every UI needs Tailwind, a framework, component library, dark mode, dashboard or multiple gallery pages. Do not ask the owner to select a package without explaining the practical tradeoff.

The chat architect leads a short adaptive interview only for material unknowns. Use prior product answers and provided visual references first. Ask roughly 3–6 concise questions if sufficient; not a fixed questionnaire. A very simple project may need fewer.

## Investigate

1. **Visual direction:** clean/minimal, functional compact, editorial/brand-led, rich/polished, playful or other? Examples/brand assets if available, colors, light/dark needs, typography, animation tolerance. Ask in everyday language; offer a recommendation if owner has no preference. Do not copy a third-party design or assets without rights.
2. **Real use:** audience, devices, screen density, navigation complexity, frequency of use, touch/keyboard, accessibility/localization. Distinguish a small landing/form from a dense business app, a mobile-first tool, a data-heavy dashboard or a consumer-facing experience. Prioritize usability over decorative sophistication.
3. **Control inventory:** derive recurring component types/variants and complete interaction states from approved workflows (forms, tables, search, filters, pagination, dialogs, data visualization, upload, feedback, etc.). Choose one page of reusable examples for a small UI, multiple categorized gallery pages only if inventory/layout diversity justifies it. No actual feature pages or business flows in the design-system deliverable.
4. **Technical constraints:** existing/planned framework, deploy/hosting constraints, static vs interactive, SSR vs SPA, mobile/native needs, developer familiarity, library licensing, package weight/performance, available design/code export. Confirm actual stack compatibility and necessary build tools; do not force a framework to match Figma output.
5. **Styling and component architecture:** propose the least-complex approach that satisfies actual use and future maintenance. Examples, not fixed choices:

| Project characteristics | Candidate approach |
| --- | --- |
| Small static pages, simple forms, limited controls | Semantic HTML + plain CSS, shared CSS variables/classes; zero UI-library dependency |
| Moderate reusable UI, scoped styles needed | Plain CSS with modules/scoped styles, or an existing preprocessor only if useful |
| Repeated responsive composition and large reusable component inventory | Utility CSS (e.g. Tailwind) if compatible and materially reduces maintenance; standardize variants and tokens |
| Complex accessible interaction primitives, data grids, date pickers | Reviewed compatible component/headless library when actual requirements justify it; CSS or utilities as appropriate |
| Strong existing product design system | Reuse the existing stack/tokens/components; no new library unless gap demonstrated |
| Native/mobile UI | Platform-native reusable components or compatible cross-platform toolkit; Figma web export can be visual reference rather than runtime dependency |

CSS methodology is separate from choosing React/Vue/Svelte/Angular/server-rendered HTML/native platform. Use existing compatible tools where possible. For each proposed dependency, state why necessary, version compatibility, license, approximate complexity/cost and alternatives; avoid duplicate CSS/UI libraries. Owner approves material dependency/cost and visual choices. Technical decisions within those choices are delegated.

## Record before generating the prompt

Populate .harness/design.json.triage (status APPROVED; actor OWNER, receipt, observed_at; visual_direction, audience_devices, interaction_density, accessibility, styling, frontend_target, rationale, controls, control_details, tokens_direction, gallery_structure, dependencies, export_strategy). Each dependency has name/version_constraint/purpose/license; an empty array is valid and expected for simple CSS. Controls is an explicit list of stable component IDs; each has a control_details entry with description and applicable states/variants. tokens_direction captures the chosen visual tokens (colors, typography, spacing, focus, breakpoints) without forcing unnecessary variants. Copy controls to required_controls. Capture approval of the recommended visual direction and material library choices. No owner approval fabricated from silence. Do not ask again for already approved decisions.

The architect then generates one customized Figma Make prompt using DESIGN-AND-FRONT-FIRST.md, either with the read-only command `python -m harness design-prompt` or by rendering the same approved fields when the chat has only GitHub access. The command refuses missing triage. It outputs Spanish for Spanish project locales, English otherwise; the architect localizes as needed, explicitly specifying selected styling, allowed dependencies (or none), target platform, controls and variants, tokens, gallery size/structure and export strategy. It must say master template/component catalog, not complete feature screens. The owner only pastes the generated prompt into Figma, imports the returned code and inspects the gallery; the architect/OpenCode setup scope handles compatibility.

Do not set master kit APPROVED or readiness PASS before actual code, component mapping, runnable gallery, and explicit owner acceptance. If owner wants headless, record NOT_APPLICABLE with reason. If visual direction changes later, version the triage and kit through a reviewed design update; reaccept affected UI.
