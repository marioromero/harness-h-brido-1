# Active UI workflow

Use approved design tokens and indexed reusable components; a mock is not production functionality. Implement coherent workflows with deterministic synthetic data behind typed mock adapters. For UI+backend requirements, contract tests cover interface/data/error behavior from FRONTEND. Do not create new real product backend, database, migrations or external-service integration during FRONTEND. Existing verified backend/integration regression gates still run after later UI scope changes.

## Interface copy

Use headings, grouping and clear labels to show scope and action. Omit subtitles, captions and hints that repeat them. If removing a sentence changes no decision or action, remove it. Fix an unclear label first. Show essential constraints, consequences, errors and recovery where needed. Keep accessible names and required disclosures. Reveal optional help on demand. Check this in the existing visual review, including narrow layouts.

If a new control is missing, request a scoped reviewed kit extension (packet design_changes/new_components); reuse existing brand/tokens, don't repeat approved branding or introduce libraries. Existing accepted appearance/behavior changes require affected owner reacceptance.

After technical verification and exact CI, use the project's approved preview start/URL/stop method from ARCHITECTURE.md; verify the served candidate SHA and synthetic/approved data, do not deploy production. Provide an accessible preview of complete workflows with actual test scenarios, exact candidate SHA, applicable roles/viewports and mock limitations. Owner must inspect and explicitly accept those scenarios/version; record feedback or receipt with every required scenario string and accepted packet identity/blob (HANDOFF.md), never infer from unrelated OK. No approval per button. Integration with real backend requires fresh acceptance of affected integrated workflows. Full Figma/triage guidance is onboarding-only (DESIGN-AND-FRONT-FIRST.md).
