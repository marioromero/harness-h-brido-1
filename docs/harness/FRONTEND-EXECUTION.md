# Active UI workflow

Use approved design tokens and indexed reusable components; a mock is not production functionality. Implement coherent workflows with deterministic synthetic data behind typed mock adapters. For UI+backend requirements, contract tests cover interface/data/error behavior from FRONTEND. Do not create new real product backend, database, migrations or external-service integration during FRONTEND. Existing verified backend/integration regression gates still run after later UI scope changes.

If a new control is missing, request a scoped reviewed kit extension (packet design_changes/new_components); reuse existing brand/tokens, don't repeat approved branding or introduce libraries. Existing accepted appearance/behavior changes require affected owner reacceptance.

After technical verification and exact CI, provide an accessible preview of complete workflows with actual test scenarios, exact candidate SHA, applicable roles/viewports and mock limitations. Owner must inspect and explicitly accept those scenarios/version; record feedback or receipt, never infer from unrelated OK. No approval per button. Integration with real backend requires fresh acceptance of affected integrated workflows. Full Figma/triage guidance is onboarding-only (DESIGN-AND-FRONT-FIRST.md).
