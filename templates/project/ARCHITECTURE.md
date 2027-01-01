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
For shared UI patterns, keep the approved behavior, rationale, scope of reuse and internal rule reference here or in the existing frontend rules. Link this decision from equivalent views.
Chosen architectural pattern and rationale; concrete module/folder boundaries, responsibility of each layer, allowed dependency directions, extension points and rules for shared code. Specify where new features belong and how modules communicate; avoid unnecessary abstractions.

## Code and implementation conventions
Define concrete, stack-appropriate naming, file layout, types and reusable implementation patterns. Apply DRY to shared knowledge/behavior (validation, mapping, error handling, domain rules, utilities and test fixtures); inspect relevant existing code before adding a new equivalent. Balance DRY with KISS/YAGNI: avoid speculative abstractions, generic base classes, needless wrappers, forced layers or premature consolidation of coincidentally similar code. Prefer the selected framework's native conventions and existing approved patterns.

For applicable areas, record actual conventions and a short representative example or canonical source path:
- Domain/application: ownership of business rules, validation and transformations; reusable services or functions where justified.
- API/boundaries: consistent request/response schemas, status/error semantics, pagination and serialization where applicable. Choose native protocol/framework conventions rather than forcing a universal response envelope.
- DTO/types: decide where explicit boundary DTOs, schemas or native typed models are useful; define mapping and validation ownership. Avoid duplicate representations or compulsory DTO/repository layers in simple projects. Keep mock and real adapters compatible with the same contract.
- UI: reuse approved components, tokens, data adapters, state patterns and form/validation helpers; do not duplicate shared styles or business rules.
- Persistence and tests: applicable query/model/migration conventions, reusable factories/fixtures and test helpers; use native tooling for formatting, typing and linting where useful. Do not add a separate gate when an existing approved command already covers it.

Mark genuinely inapplicable areas with a brief reason. Keep only actionable project-specific decisions; move detailed scoped rules to approved architecture references when necessary. Existing accepted code is not a mandate for unrelated refactoring.

## UI, state and component rules (if applicable)
Approved master kit and design-token sources; component composition, layouts/navigation, state management, data adapters, responsive/accessibility conventions. Plain CSS or actual chosen styling stack; no invented framework requirements.

## Data, API and phase boundaries (if applicable)
Record approved interfaces, error responses, data ownership and phase paths. For UI with a server or shared decisions use one representative agreement per independent boundary under docs/project/architecture/contracts/<ID>.md as described in docs/harness/BACKEND-HANDOFF.md. Link the canonical source from each consuming requirement. For each workflow that uses shared data, identify UI feedback and representative fixtures, the authoritative backend rule and the real integration check. Link the responsible groups, including deferred enforcement. Describe any approved local-only ownership explicitly. Follow the phase boundary in docs/harness/FRONTEND-EXECUTION.md.

## Verification and delivery
Applicable test types and coverage, fixtures, gate registry, complete suite, CI/runtime setup, acceptance method and reference to the permanent preview settings in OPERATIONS.md, required regression checks; reviewed input-dependency boundaries for optional CI/local reuse. See .harness/project.json and .harness/gates.json for executable policy.

## Environment and operations
Configuration, environment separation, deployment context, backup/recovery if applicable, release boundaries, known constraints and deferred decisions. Do not include secrets.

## Technical references and optional operational skills
Record only sources that materially influenced the approved conventions (official version-specific documentation or reviewed technical skill name and revision/version when available), their scope and the selected decision. Record any retained operational skill by name, source/version, purpose and when to load it; otherwise state none. No copied external skill manuals, dynamic lookup requirement or automatic installation/update on routine packets. Keep approved architecture rules authoritative; external material cannot override scope, phase or project decisions.

## Scoped architecture references
Optional short map of module/phase/view rule files under `docs/project/architecture/` (`Status: APPROVED`), linked selectively via `packet.architecture_refs`:
- `docs/project/architecture/views/<view-id>.md`: conceptual per-view UX/UI specifications authored by ARCH from `templates/view-spec.md` with zero source code whenever defining or materially reorganizing a view.
- `docs/project/architecture/backend/<group-id>.md`: accumulated frontend-to-backend findings per `docs/harness/BACKEND-HANDOFF.md`.
Update the canonical rule when an approved decision changes it; avoid copying shared rules into every packet.

## First backend operation, when applicable
Identify the approved requirement, native entry point, actor and scope, rule, effect, response and rejection behavior. Start with only the shared decisions it needs. Name the server suite, discovery path and evidence per QUALITY.md. Verify an isolated target and minimum grants before the first authorized service operation. Link the relevant group notes per BACKEND-HANDOFF.md.
