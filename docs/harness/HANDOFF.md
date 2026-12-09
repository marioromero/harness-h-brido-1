# HH1 — compact GitHub relay

One active product issue [HH1] <group>. Create issue without TASK, commit approved packet/state with issue number, observe exact SHA and required CI, then post TASK. Separate [HH-ONBOARDING] for setup-only round trip. Never put secrets or full chats in comments.

Directed first line:
HH1|i=001|src=ARCH|dst=OC|kind=TASK|re=-|id=F-001|base=<40-hex>|ref=.harness/packets/F-001.json

Reply:
HH1|i=002|src=OC|dst=ARCH|kind=RESULT|re=001|id=F-001|base=<base>|head=<published-sha>|ref=.harness/packets/F-001.json

Kinds TASK, CORRECTION, RESULT, BLOCK, FEEDBACK, VISUAL_PENDING, ACCEPT, CLOSE. ARCH/OC/OWNER semantic roles, not independent authentication. Owner feedback is recorded by ARCH from actual user receipt. Sequence increments per issue and re references preceding line; reset state.last_consumed when opening a new issue. Do not use comments to override approved contracts.

OC uses handoff --claim to bind the current directed task and local checkpoint. recover ID distinguishes same worktree, exact committed local candidate, published candidate and sync required; never replay implementation to recover a missing RESULT. post ID --kind RESULT|BLOCK --body-file <local file> generates header, checks exact publication/CI for RESULT, and avoids duplicate replies. ARCH with GitHub-only access creates TASK/CORRECTION through connector using actual current issue/sequence/base. No extra generic approval.

Architect transitions:
- ONBOARDING -> READY only after actual preparation evidence and next_group.
- READY -> ACTIVE: approved packet, one issue, exact base TASK.
- ACTIVE -> PUBLISHED or BLOCKED from actual OC evidence.
- PUBLISHED -> VISUAL_PENDING if required, then verified group only after exact CI/QA and human acceptance. For PR policy, verify reviewed topic CI, merge with preserved ancestry/equivalent reviewed tree, verify exact merged default-branch CI before acceptance/VERIFIED. No implicit policy switch or auto deploy.
- Verified group: write group acceptance evidence, set evidence_ref and status VERIFIED, update state to READY with next_group (or COMPLETE), close issue, dispatch next approved task. Do not rewrite whole roadmap/history. New material scope decision retires/replaces affected records; preserve historical evidence.
- RELEASED separate from VERIFIED; explicit release/deployment authorization.

Publisher executes reviewed publication helper, not an improvised commit/push sequence. AUTO_GIT uses approved branch; PR uses hh/<packet> and leaves merge to architect. On interrupted push, the same reviewed commit resumes; after PR merge, safe sync returns to default branch only when ancestry is preserved. Exact-CI check uses configured workflows and required steps. Pending CI preserves current task; no repeated implementation. CI failure is a concrete blocker/correction, not invented SUCCESS. Keep final compact evidence in docs/work/evidence; local data in ignored .harness/.run.
