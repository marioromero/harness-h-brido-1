# User experience
Status: DRAFT

<!-- ARCH records project decisions and justified exceptions only. For a headless project record why UI is inapplicable. -->

## People, tasks and access
Roles, devices, accessibility needs, themes, language, shared context and cross-view behavior. Reference the authoritative requirements and permissions.

## Shared patterns and exceptions
Identify approved component IDs in .harness/design.json, variants, terminology, focus, feedback, recovery and draft behavior for recurring needs. Define any project-specific constraints on visibility or loading. Link the relevant kit variants for dialogs, help, results and motion. Resolve gallery defaults using `docs/harness/ARCH-UX.md`. Resolve shared surface selection, responsive thresholds, keyboard behavior, density, formatting and recovery using the internal defaults. Put reusable instructions needed by OC in a scoped rule under docs/project/architecture/ and include its path in architecture_refs. Record approved exceptions once with scope, reason and authorization. Reference them in affected views.

## Individual views and acceptance
When a view needs design, use the [view template](../../templates/view-spec.md) under docs/project/architecture/views/ and link from packet.architecture_refs. Keep exact composition and deviations there. Reference project-specific preview settings in OPERATIONS.md and the existing acceptance contract in `docs/harness/HANDOFF.md`.

Prepare a direct entry, role and visible state for each selected check. Use deterministic adapter responses and only enough presentation state to reach the next step. Explain any essential local continuity. Check a shared control once and verify its placement in one real caller. Link authoritative guarantees and integration checks by requirement ID under `docs/harness/BACKEND-HANDOFF.md`. Preserve approved local and offline behavior.
