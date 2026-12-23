# User experience
Status: DRAFT

<!-- ARCH fills with project-specific UX/UI rules during onboarding.
Keep shared product rules here; author per-view conceptual blueprints
without source code under docs/project/architecture/views/<view-id>.md
from templates/view-spec.md when defining or reorganizing views. -->

## Applicable UI, devices, themes and accessibility
Target roles, viewports (desktop/mobile), interaction density, keyboard/focus rules, contrast and light/dark theme parity.

## Process-based workflows, component selection policy and progressive disclosure
Real-world task hierarchy, antecedent dependencies, project-adapted component selection rules (predictive autocompletes for growing catalogs, small-set controls, switches vs. categorical choices, proportional modals/popovers, collapsible details) and progressive disclosure of rare or role-restricted operations.

## Entity navigation and product-wide consistency
Record the canonical shared patterns and relevant exceptions. Apply `docs/harness/ARCH-UX.md` to independent entity categories, deferred panel loading and equivalent appearance/behavior across modules; resolve exact design in per-view specs.

## Microcopy economy and work-preservation rules
Permitted functional headings/labels/actionable errors/disclosures, omitted redundant copy, section-local Save/Cancel placement, unsaved-changes warnings and draft preservation across validation or conflict errors.

## Master kit reference and conceptual per-view specs
Approved `.harness/design.json` master kit, token sources and index of conceptual view specifications under `docs/project/architecture/views/<view-id>.md` (linked via `packet.architecture_refs` for view-defining or layout-changing packets).

## Candidate visual evidence, ARCH UX review and owner acceptance strategy
Three-level acceptance separation: technical/CI gates, ARCH Level-2 UX design review (against approved source/design, targeted rendered checks only as needed; no routine screenshots or image bytes in logs) and Owner Level-3 interactive acceptance on the configured permanent preview URL.
