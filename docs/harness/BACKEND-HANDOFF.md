# Backend handoff from frontend

Use one accumulating file per backend group, `docs/project/architecture/backend/<group-id>.md`. Create it only when a frontend finding changes what backend needs to build or verify. Groups can receive findings from several frontend packets. The existing group ID identifies the intended feature.

## Capture during the existing FRONTEND result

OpenCode reports a short **Backend findings** section in its normal RESULT when existing work exposes a new API response, domain edge case, permission boundary, data guarantee or unresolved business choice. Capture the affected workflow and requirement if known, the observable result and one concrete verification case. Use the packet or existing evidence as the source. If the result already covers the same finding, reference it. Pure UI findings stay in the frontend work. Skip the section when there is nothing new.

OpenCode stays within its approved write scope. It sends these observations in the existing relay. It does not implement backend behavior, open another task or edit the backend notes directly. An already dispatched packet retains its exact base.

## Consolidate and consume

ARCH checks the finding against the approved requirement, decisions and corresponding backend group. At the next normal control commit on the canonical branch, add or update the entry for the affected rule. Merge duplicates from corrections. Link existing canonical rules and evidence so the entry records only the meaningful detail. Keep sensitive or production data out.

Use a short heading per workflow and record the source, status, expected behavior and verification. Use `Pending decision` for unresolved questions and `Ready` for confirmed observations. Set `Covered` and link actual evidence once the check is implemented, or `Superseded` and link the replacement. Git keeps the history. Keep unrelated groups in separate files.

Before dispatching a BACKEND packet, ARCH looks for the file named for that group, resolves any question that materially affects the task, and incorporates relevant approved observations into scope or acceptance. Mark the file `Status: APPROVED` when ARCH has reviewed it and confirmed any rules promoted into the packet. Pending entries remain questions and cannot authorize implementation. Add the reviewed file to the packet's existing `architecture_refs` when it has relevant observations. The claim already exposes that reference, and the implementer reads only that group's notes and applicable requirements. Link real-response checks to the corresponding integration work using its own acceptance criteria.

Approved requirements and decisions govern what is implemented. These notes carry discoveries forward alongside domain, data and security contracts. If a note differs from an approved rule, reconcile it before using it. Absence of notes leaves normal dispatch available.

## Example of consolidation

A FRONTEND RESULT reports “R-012, reserve the last place, conflict after another user confirms, preserve the draft.” A correction mentions a double click. ARCH compares the actual guarantees. The pending-button behavior stays in UI. If both reports describe the same contested allocation, maintain one entry in B-012.md keyed by requirement, operation and rule. Add the new source to that entry.

> **Ready** · R-012 · Reserve the last place · F-012 and F-012-C01
> Given two eligible attempts for one place, exactly one allocation persists. Verify the losing response and re-read the stored count. I-012 checks the conflict message and draft with the real adapter.

Only promote this example when approved by the project. A question such as whether the losing user joins a waiting list stays **Pending decision** and outside acceptance. Link the actual case and exact successful run before marking the rule **Covered**. For the first backend operation follow [QUALITY.md](QUALITY.md).
