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
