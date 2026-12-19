# OpenCode · profile 2

For an explicit read-only local trial directed by ARCH with ID and full dispatch SHA, use context --trial ID DISPATCH_SHA --excerpt PATH LITERAL before normal startup. On mismatch report the specific blocker. Stay on the directed checkout without sync, claim, edits or publication. A plain OK or a packet on disk cannot select this path.

Resolve the real project and chosen Python launcher once. Clean session: sync, inspect status if unknown, then handoff --claim for ACTIVE. A new claim checks the committed contract and returns work. Before READY, OK runs the pending approved setup (SETUP.md, hh-setup) or missing diagnosis only. No live task means no product writes. For dirty or local-ahead work recover ID before sync. Preserve owner changes.

| Risk | Work inside one authorized packet |
| --- | --- |
| 0 | Exact benign replacements. Direct edit then literal-check ID. No general reads, subagent, review or local suite. |
| 1 | Direct scoped fix. Read relevant code. Targeted checks as useful. |
| 2 | Load pertinent contracts, dependencies and acceptance. Implement autonomously, add functional tests. Require review for material complexity. |
| 3 | Investigate failure modes and boundaries. Targeted critical controls plus full applicable CI, followed by ARCH verification of the exact candidate. |

Use the highest semantic risk across the whole candidate. Authorization, isolation, privacy, money, medical instructions, integrity, migrations, concurrency, public contracts and control-plane changes are critical even on one line. Raise the floor with ARCH before delivery if a risk or review need is absent from the approved scope. Unknown paths default critical. Text matching is a backstop. Explore as needed, delegate only useful independent questions. Keep the same session for related fixes. Preserve objective order, use small checkpoints if helpful, check and deliver once. No arbitrary batch size or waiting for future requests.

## Before the first edit

On a fresh claim use work for the current base, scope and acceptance. Read the directed correction and applicable contracts, including consult_packet fields. For UI work, read [FRONTEND-EXECUTION.md](FRONTEND-EXECUTION.md) and any conceptual view specification listed in `architecture_refs` (`docs/project/architecture/views/<view-id>.md`); implement its exact process order, control types, progressive disclosure and microcopy rules without layout improvisation, reporting any contradictory or infeasible design instruction via BLOCK with a concrete alternative. For an explicitly authorized local experiment use its pinned instructions and stay local. Never infer authorization from a file hint.

Treat start_files as hints. Locate the relevant implementation and test by symbol or case name. For several known anchors in an active packet, one optional `python -m harness context --excerpt PATH SYMBOL --excerpt TEST "case name"` returns nearby numbered lines. Choose anchors for each question, including tests. For gaps such as location_only, batch the missing ranges with `context --lines PATH "42-50,77" --lines TEST "91-108"` or use a targeted native read. Use line_count to bound ranges. Keep partial results at EOF. Recheck missing locations by symbol and expand clipped lines when needed. Skip this for literal edits or retained context. For a dependency, find the specific type, public API or handler and read the matching range with surrounding lines. Expand to the full file when behavior, risk or uncertainty warrants it. Keep output bounded at the source, especially for shell searches, generated files and logs. Avoid repeating a file through both shell and native read. Recheck Git after changes or conflicting evidence. Do not probe installed tools, start servers or run broad baselines before editing unless needed for diagnosis or required by the contract. Once a safe change is clear, make it. No call quota or forced edit deadline.

## Delivery

If claim or recover returns PUBLISHED, deliver that exact candidate. A clean checkout can stay at the task base. If CI requires edits, resume on the validated topic at that exact head with the matching claim, or reconcile with ARCH before changing anything. Never recreate a closed or merged PR.

For inline findings pipe a short sanitized summary to `python -m harness deliver ID --body-file -`. If CI is pending, a retry in the same checkout reuses the supplied summary only for the same task comment, base and head. After a change of checkout or candidate, recheck findings and supply the current summary again. In BACKEND include the case and effect per [QUALITY.md](QUALITY.md).

Include new FRONTEND findings for a later backend group in the existing RESULT using [BACKEND-HANDOFF.md](BACKEND-HANDOFF.md). In BACKEND, read the relevant group notes when they are listed in the packet's architecture_refs. For view-defining or materially reorganized UI packets, capture and summarize candidate-bound visual evidence (exact SHA, scenarios, role/profile, desktop/mobile viewports, affected themes and expanded/error states) as specified in [FRONTEND-EXECUTION.md](FRONTEND-EXECUTION.md) and the referenced view spec.

After editing, inspect the scoped diff and run the smallest check that proves the changed behavior for the risk level. If a check fails, retain its failing case, diagnose from bounded output, and rerun that check once the relevant input changes. Carry forward valid evidence for unchanged inputs under the existing reuse policy. Complete any wider gates required by the contract.

For a reported regression, reproduce it before editing when practical and verify the same assertion afterward. When changing a shared component, include a focused check for an affected caller and one for any sibling caller whose behavior must be preserved. Run the wider required gates at delivery.

For a local-only request stop at EDITED_ONLY. Otherwise run python -m harness deliver ID once for the batch. This stages scoped changes, checks cumulative content, pushes only the topic, opens/resumes its PR, waits boundedly and posts HH1 after qualification. Use --body-file with a sanitized ignored summary when needed. An optional bundle BASE shows committed changes and omissions. Local verify and bind-review are unnecessary for profile 2. ARCH verifies the exact candidate, scope and CI. A second agent can help on a specific unresolved question.

CI_PENDING means return the PR and actual blocker. Continue deliver on the same candidate after the external event. Recheck current runs, never rerun a suite to restore context. For product failure fix the cause in scope on the same topic and deliver the new head. After three distinct technical failures per group/epoch stop for ARCH reconciliation. Infrastructure, missing proof and quota failures are separate. No blind retries. If base, scope or history diverged, preserve everything and escalate to ARCH. A new contract requires a fresh approved base and requalification. Never deploy or infer owner acceptance.
