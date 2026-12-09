# Selective reading map

Always: AGENTS.md, .harness/state.json, current packet (if any), live HH1 directed message, exact SHA. If no .harness/project.json exists: START-HERE.md and ONBOARDING.md.

| Need | Read |
| --- | --- |
| Chat architect / resume | ARCHITECT.md |
| No repository/tools yet, or only a ZIP | START-HERE.md and BOOTSTRAP.md (optional step 0) |
| Initial project setup | ONBOARDING.md and templates/ |
| UI / Figma | DESIGN-TRIAGE.md first; then DESIGN-AND-FRONT-FIRST.md and .harness/design.json, indexed component entry |
| OpenCode task | EXECUTION.md and approved packet |
| Issue handoff / state transitions | HANDOFF.md |
| Gate plan / proof / CI | QUALITY.md; use CLI plan to inspect one gate |
| Context reset | CONTEXT.md |
| Core changes only | harness/ implementation and tests/ |

Project documents: docs/project/ (approved product, domain, architecture, UX and operations); .harness/requirements.json (stable IDs); .harness/roadmap.json (ordered work groups with status); .harness/state.json (single active pointer); .harness/gates.json (reviewed adapter registry); .harness/readiness.json (observed onboarding evidence); .harness/design.json (component index); .harness/packets/ (approved immutable task contracts); docs/work/evidence/ (final published proofs). Open only needed requirement IDs, components, packet and decisions. Do not routinely read the entire gate runner or all historical evidence.
