# User experience
Status: DRAFT

<!-- ARCH records project decisions and justified exceptions only. For a headless project record why UI is inapplicable. -->

## People, tasks and access
Roles, devices, accessibility needs, themes, language, shared context and cross-view behavior. Reference the authoritative requirements and permissions.

## Shared patterns and exceptions
Identify approved component IDs in .harness/design.json, variants, terminology, focus, feedback, recovery and draft behavior for recurring needs. Define any project-specific constraints on visibility or loading. Identify the shared edit modal, direct-action toast and task acknowledgement patterns where applicable. Record any approved exceptions and their scope. Gallery defaults are examples. Resolve their suitability in context using `docs/harness/ARCH-UX.md`.

## Individual views and acceptance
When a view needs design, use the [view template](../../templates/view-spec.md) under docs/project/architecture/views/ and link from packet.architecture_refs. Keep exact composition and deviations there. Reference project-specific preview settings in OPERATIONS.md and the existing acceptance contract in `docs/harness/HANDOFF.md`.

For new work and fixes, keep the interaction real. Use synthetic examples, in-memory navigation state or controlled responses as needed. Explain when a task requires continuity across reloads or sessions. Link authoritative guarantees and integration checks by requirement ID under `docs/harness/BACKEND-HANDOFF.md`. Preserve approved local and offline behavior.
