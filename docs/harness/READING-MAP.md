# Selective reading map

At session start: AGENTS.md and the relevant role contract. At each OK verify exact SHA, current state and directed HH1 task. During ACTIVE, the live valid HH1 chain outranks the committed next_actor checkpoint; do not infer waiting from state or an ordinary issue comment. A fresh profile 2 claim already checks these and the active packet. Treat read_now as a source list. A matching live claim covers the returned fields. Read missing extension keys by reference and the full current packet for any ambiguity. Avoid reading the same material via both paths. Resume or changed state requires current evidence. If no .harness/project.json exists: START-HERE.md and applicable bootstrap/onboarding step.

## Optional routing help
- Local: when helpful use `python -m harness context --actor ARCH` or `--actor OC` when starting a session or changing stage. For subsequent interactions use `--since <exact SHA of previously read instructions>` plus repeatable `--retained <path>` for actual retained docs to obtain only changed/newly applicable document hints. `reuse_if_retained` means reuse only if the document was actually read and remains available in this session; a new chat or compacted/lost context must read it. Never advance the reference SHA for an instruction that has not been read. The command is read-only and does not validate approval, run tests, or authorize work.
- GitHub-only chat: apply the same routing using the exact live state/packet, small relevant role/stage document set, and Git blob identities or compare metadata for previously read documents. If unchanged and retained, do not fetch the body again. If revisions cannot be checked, read the current relevant documents. Don't enumerate the full repository or load all history just to compare a handful of paths.
- For a requirement use `python -m harness context --requirement R-ID`; group `--group ID`, decision `--decision ID`, control `--component CONTROL-ID`, gate `python -m harness plan ID --gate G-ID`. A GitHub-only chat fetches `.harness/requirements/R-ID.json`, `.harness/groups/ID.json`, `.harness/decisions/ID.json` directly for schema-2 projects, and reads compact indexes only for planning/scope changes. No whole roadmap rewrites or full historical receipts. Use packet.components/new_components and state.progress_by_phase; no full design catalog or roadmap scan merely for progress. Other shared catalogs may use targeted file/range access; never pretend server-side filtering exists.
- Onboarding: consult completed readiness receipts; ask only unresolved questions and open the first incomplete step. Approved decisions are not repeated unless changed, contradicted, invalidated or material to a new task. Completed onboarding is not replayed each feature.
- Do not rerun valid proof or re-audit historical evidence merely to refresh context. Exact-candidate and CI checks remain mandatory. No separate memory database, persistent read ledger, telemetry agent or per-OK whole-repo audit.

| Need | Read |
| --- | --- |
| Chat architect / resume | ARCHITECT.md |
| No repository/tools yet, or only a ZIP | START-HERE.md and BOOTSTRAP.md (optional step 0) |
| Initial project setup | ONBOARDING.md; SETUP.md when local work needed |
| UI / Figma onboarding | DESIGN-TRIAGE.md, DESIGN-AND-FRONT-FIRST.md. Headless records N/A per ONBOARDING.md |
| ARCH: plan or review UI | ARCH-UX.md, applicable docs/project/UX.md rules, relevant approved views and kit entries. Use templates/view-spec.md only when authoring. Skip UI guidance for nonvisual NONE |
| OC, VISUAL profile | Use the supplied LOCAL or REUSE focus and referenced contracts. On REUSE go directly to the named caller and kit entry. For wider UI changes use FRONTEND-EXECUTION.md and approved views. |
| OC, legacy UI | Use FRONTEND-EXECUTION.md beyond benign literals. Keep inherited constraints. |
| Plan or reconcile a shared rule, capture a finding, or enter BACKEND | BACKEND-HANDOFF.md and only referenced contracts, selected by requirement and group |
| Plan or execute a backend group | The shared paths in architecture_refs and the matching docs/project/architecture/backend/<group-id>.md if relevant, linked by architecture_refs on the active BACKEND packet |
| OpenCode task | Claimed scope for literal edits. For wider tasks use EXECUTION.md and only relevant contracts |
| Issue handoff / state transitions | HANDOFF.md |
| Gate plan / proof / CI | QUALITY.md; use CLI plan to inspect one gate |
| Context reset | CONTEXT.md |
| Core changes only | harness/ implementation and tests/ |

Project documents: docs/project/ (approved product, domain, architecture, UX and operations, plus scoped rules under docs/project/architecture/views/<view-id>.md and docs/project/architecture/backend/<group-id>.md); .harness/requirements.json (stable IDs); .harness/roadmap.json (ordered group IDs only); .harness/groups/<ID>.json (one group state); .harness/decisions/<ID>.json (individual decisions); .harness/state.json (single active pointer); .harness/gates.json (reviewed adapter registry); .harness/readiness.json (observed onboarding evidence); .harness/design.json (component index); .harness/packets/ (approved immutable task contracts); docs/work/evidence/ (final published proofs). Open only needed requirement IDs, components, packet and decisions. Do not routinely read the entire gate runner or all historical evidence.
