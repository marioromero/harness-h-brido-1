# Architecture and stack
Status: DRAFT

<!-- ARCH fills with actual project-specific decisions during onboarding.
Keep this the concise shared contract; place longer module/phase rules
under docs/project/architecture/ and reference them in relevant packets.
Do not turn this template into mandatory framework-specific boilerplate.
Explain N/A when a concern does not apply. -->

## Runtime, dependencies and reproducible commands
Approved languages, frameworks, exact versions, packages/lockfiles, local and CI environment, dependency policy, actual run/build/test commands.

## Architecture and responsibilities
Chosen architectural pattern and rationale; concrete module/folder boundaries, responsibility of each layer, allowed dependency directions, extension points and rules for shared code. Specify where new features belong and how modules communicate; avoid unnecessary abstractions.

## Code and implementation conventions
Naming, file layout, types, error handling, validation, reusable patterns and examples of expected structure for the selected stack. State prohibited shortcuts or duplications that matter here; reference existing project conventions when applicable.

## UI, state and component rules (if applicable)
Approved master kit and design-token sources; component composition, layouts/navigation, state management, data adapters, responsive/accessibility conventions. Plain CSS or actual chosen styling stack; no invented framework requirements.

## Data, API and phase boundaries (if applicable)
Approved interfaces and schemas, validation and error contracts; domain/service/persistence responsibilities; mock contracts and replacement path from FRONTEND to BACKEND/INTEGRATION. Define permitted phase paths, fixture/data rules and integration boundaries. No real backend before front-first approval.

## Verification and delivery
Applicable test types and coverage, fixtures, gate registry, complete suite, CI/runtime setup, preview and acceptance method, required regression checks; reviewed input-dependency boundaries for optional CI/local reuse. See .harness/project.json and .harness/gates.json for executable policy.

## Environment and operations
Configuration, environment separation, deployment context, backup/recovery if applicable, release boundaries, known constraints and deferred decisions. Do not include secrets.

## Scoped architecture references
Optional short map of module/phase-specific rule files under docs/project/architecture/; link only relevant files from packet.architecture_refs. Update the canonical rule when an approved architecture decision changes it. Avoid copied rules in every packet.
