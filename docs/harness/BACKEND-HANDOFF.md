# Shared decisions and backend handoff

## From the first shared decision to an actual operation

Use the existing architecture and requirement records. In profile 2 with `frontend_mode: VISUAL`, link each UI requirement that needs a backend to its approved contract, even with one consumer. Reuse the same contract across requirements sharing a boundary. Keep presentation details in their group. A representative contract defines what the adapters exchange. It does not create a physical model, table, service connection or migration.

1. Identify consumers by requirement and group ID. Reconcile names, identifiers, types, units, nullability, links, actors and authorization, validation ownership, states, errors and historical values with DOMAIN and the approved decisions. Name the responsible implementation, dependencies, one representative input and outcome, the adapter mapping and one check per relevant phase. Link the canonical source where a schema already exists. Avoid duplicating models in notes or components.
2. Before the first affected dispatch, place each independently changing shared agreement in an approved scoped rule at `docs/project/architecture/contracts/<ID>.md`. Use the exact canonical path in each consuming requirement's `spec_refs`. Use an uppercase harness ID, such as `C-ITEM`. Use exactly one standalone `Status: APPROVED` line, put references below and include the actual criteria. Keep volatile status and evidence in the existing group notes and receipts.
3. In profile 2, `python -m harness context --group B-001` returns a derived `contract_hashes` map for participating groups. Include those paths in the packet's `architecture_refs` alongside relevant notes and views. Copy only the map into the packet. A GitHub-only ARCH can derive it from the exact raw UTF-8 file bytes, replacing CRLF with LF before SHA-256 and using lowercase hex. No local access or digest tool means obtain the same verified map via authorized setup before dispatch. Never guess the hash. Omit or leave empty when no such agreement applies.
4. The existing validation and dispatch path compares the union of links and hashes for the current packet, corrections and active VERIFIED groups. A conflicting path, missing file or altered agreement stops dispatch. This does not establish that prose or code is correct. ARCH checks meaning. OC checks the consumed types and prepared response needed for the current state. Cover actual enforcement at its authority. Reuse existing suites.
5. At the last visual acceptance, reconcile findings and contracts against the real consumers. Respect every phase barrier. Resolve any deferred TEST prerequisite under [ADAPTERS.md](ADAPTERS.md). In the first BACKEND group, exercise one useful vertical operation as in [QUALITY.md](QUALITY.md). Verify its effect and a relevant rejection at the authority. Extend that contract only when later modules need it. INTEGRATION checks actual mapping, recovery and persisted effect with the approved adapter. Keep earlier regression coverage.

Headless work begins with the first server operation. Client-only projects test the actual local guarantees. For offline sync, assign local change and remote reconciliation separately. Purely local details need no server contract. Legacy projects can keep their reviewed links until a safe adoption point.

## When a screen or agreement changes

Check affected requirements, screens, adapter dependencies, pending work, accepted groups and integration checks first. For a presentation-only correction keep the shared agreement and server evidence unchanged. Reopen the affected UI and integrated acceptance where required. For changed meaning or structure, stop dispatch on the old base, reconcile work and record the approved scope decision. Replan affected consumers together. Preserve their old packet, receipts, history and correction budget. Use the established supersession and replacement flow when a verified group must change. Return affected visual work to FRONTEND first. Update dependencies, counters and milestones in the same transition and retain the highest earlier regression coverage. Never replace hashes inside published packets.

A scope retirement must retain the old requirement's `spec_refs` and OWNER decision. Only links exclusive to that retired requirement leave current coverage. Adding a link to an already accepted group requires explicit reopening. Do not silently backfill historical hashes. For a compatible extension that is independently owned, keep the old contract stable and link the new decision only from new consumers.

## Group findings

Use one accumulating file per backend group, `docs/project/architecture/backend/<group-id>.md`. Create it only when a frontend finding changes what backend needs to build or verify. Groups can receive findings from several frontend packets. The existing group ID identifies the intended feature.

## Capture during the existing FRONTEND result

OpenCode reports a short **Backend findings** section in its normal RESULT when existing work exposes a new API response, domain edge case, permission boundary, data guarantee or unresolved business choice. Capture the affected workflow and requirement if known, the observable result and one concrete verification case. Use the packet or existing evidence as the source. If the result already covers the same finding, reference it. Pure UI findings stay in the frontend work. Skip the section when there is nothing new.

OpenCode stays within its approved write scope. It sends these observations in the existing relay. It does not implement backend behavior, open another task or edit the backend notes directly. An already dispatched packet retains its exact base.

## Consolidate and consume

ARCH checks the finding against the approved requirement, decisions and corresponding backend group. At the next normal control commit on the canonical branch, add or update the entry for the affected rule. Merge duplicates from corrections. Link existing canonical rules and evidence so the entry records only the meaningful detail. Keep sensitive or production data out.

For each pending obligation include requirement ID, source, status, observable criterion, responsible group and evidence to collect. Identify both the backend enforcement and the integration response where applicable. Keep common rules in the linked contract. Use `Pending decision` for unresolved questions and `Ready` for confirmed observations. Set `Covered` and link actual evidence once the check is implemented, or `Superseded` and link the replacement. Git keeps the history. Keep unrelated groups in separate files.

Before dispatching a BACKEND packet, ARCH looks for the file named for that group, resolves any question that materially affects the task, and incorporates relevant approved observations into scope or acceptance. Mark the file `Status: APPROVED` when ARCH has reviewed it and confirmed any rules promoted into the packet. Pending entries remain questions and cannot authorize implementation. Add the reviewed file to the packet's existing `architecture_refs` when it has relevant observations. The claim already exposes that reference, and the implementer reads only that group's notes and applicable requirements. Link real-response checks to the corresponding integration work using its own acceptance criteria.

Approved requirements and decisions govern what is implemented. These notes carry discoveries forward alongside domain, data and security contracts. If a note differs from an approved rule, reconcile it before using it. Absence of notes leaves normal dispatch available.

## Example of consolidation

A FRONTEND RESULT reports “R-012, reserve the last place, conflict after another user confirms, preserve the draft.” A correction mentions a double click. ARCH compares the actual guarantees. The pending-button behavior stays in UI. If both reports describe the same contested allocation, maintain one entry in B-012.md keyed by requirement, operation and rule. Add the new source to that entry.

> **Ready** · R-012 · Reserve the last place · F-012 and F-012-C01
> Given two eligible attempts for one place, exactly one allocation persists. Verify the losing response and re-read the stored count. I-012 checks the conflict message and draft with the real adapter.

Only promote this example when approved by the project. A question such as whether the losing user joins a waiting list stays **Pending decision** and outside acceptance. Link the actual case and exact successful run before marking the rule **Covered**. For the first backend operation follow [QUALITY.md](QUALITY.md).
