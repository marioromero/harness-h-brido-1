# HH-OPS — operational relay, profile 2

OK advances authorized operations, setup or product work. If no operation is open, ARCH continues the next authorized product step. On result, ARCH verifies the outcome and advances within existing authorization. ARCH must not ask the owner to copy operational prompts. Only while READY, next_actor ARCH and no active packet or HH1 issue, ARCH can create one open issue titled [HH-OPS] <name>. No concurrent product dispatch or second operation. No roadmap credit, product acceptance or state mutation. Issue body is JSON only, not executable instructions.

PREVIEW example (replace both sample SHAs with actual full revisions):

```json
{"schema":1,"kind":"PREVIEW","base":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","target_branch":"trial/agenda","target_sha":"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb","port":8126,"path":"/preview"}
```

DIAGNOSTIC has the same identity fields without port/path. TESTS has gate_ids instead of port/path; only named gates already approved in the target registry. No arbitrary commands, source edits, real data, credentials, installs, dependency changes, deployments, spending or merges. Product fixes go through HH1. Ask OWNER for unresolved material choices.

OC on OK: find the clean canonical worktree of the real project; preserve dirty or experimental worktrees. Safely sync canonical checkout under existing rules. If READY, run python -m harness.operations claim using the configured launcher. For OPERATION_PENDING, OPERATION_BLOCKED or OPERATION_REPLIED, do not claim product work. For pending work locate or create an isolated worktree at the exact target branch/SHA, verify origin, branch, SHA and clean tracked/untracked state. Do not switch or reset an existing dirty checkout. Use the existing synthetic local test environment only.

PREVIEW: follow the project's existing local preview procedure, bind all servers to loopback, verify the requested URL and process identity, keep the servers running. Do not kill unrelated processes or substitute ports. No tests or installs. DIAGNOSTIC: observe actual tools/process/repo without secrets. TESTS: run only approved named gates in synthetic isolation, no arbitrary shell text or source edits. If unsafe, unavailable, or ambiguous, BLOCK.

One OC session only; on resume check existing process/evidence and avoid repeating completed work. This relay is not a distributed lock. Return actual target SHA and compact sanitized observations, URL or blocker, no sensitive data. From canonical checkout run python -m harness.operations reply ISSUE --kind RESULT|BLOCK --body-file FILE (choose actual kind, ignored file). ARCH verifies and closes issue before next dispatch. If stale revision blocks reply, stop and report; ARCH reconciles. Never infer owner visual acceptance. Existing pre-rollout checkouts must first safely sync to updated canonical revision. Explicitly directed local trials and onboarding retain their own contracts.
