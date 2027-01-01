# Deterministic quality and efficiency

Core is generic Python stdlib + Git. Real product commands are reviewed project adapters in .harness/gates.json; the architect generates them during onboarding for the selected stack. No arbitrary command from a feature packet. Packets can select registered optional gate IDs and bounded typed file checks; complex behavior belongs in actual test suites. Never use echo/no-op or filtered test command as "full suite". Independently verify actual framework coverage and install/version configuration. New gate type is an exceptional core change. Use python -m harness plan <ID> or --gate <gate-id> for selective lookup. Historical packets remain immutable; new registry revisions must preserve referenced semantics.

Mandatory common controls: readiness and approved committed packet, active state and phase barrier, scope/protected paths, Git diff hygiene, full applicable test suite and build when UI, plus explicit additional required categories configured by project. All previously applicable required gates remain in later stages; no generic frontend-only skip of backend tests. CI executes product gates applicable to the current phase; use actual framework setup in generated workflow. Combine typecheck/build only when proven build includes the real typecheck. Keep one command for each identical execution; use targeted tests while coding, not duplicate final full suites. Put cheap checks first; mandatory failure stops remaining gates (NOT_RUN). Optional failure is visible, not fabricated PASS.

## Optional local diagnostics and legacy schema 1 publication only

Proof identity: SHA of current HEAD plus complete Git-visible tracked/untracked paths, contents, modes and deletions (retain HEAD names even after staged deletion), excluding only ignored .harness/.run and the exact active final report files. Never read real secrets. Candidate changed or fingerprint cannot be established => no publishable PASS. Report exact commands, durations and bounded/redacted summaries; keep detailed diagnostic extracts local if needed. Final reviewer record binds fingerprint and original report SHA256; the final report includes canonical Git blob IDs and modes for changed paths, and publisher checks exact staged blobs against the reviewed candidate and selected LF-normalized JSON evidence. After commit, verify those paths against the actual committed tree and remote published SHA. Proof TTL defaults to 2h (maximum 2h, shorter values allowed). Exact reuse disabled until project enables it after verifying runtime/lock/environment markers and isolation. Reuse is a performance hint, not authentication; independent review remains mandatory. Runtime changes, uncertain inputs, changed proof/outputs or expiry mean execute again. Git-visible symlinks and submodule pointers remain supported for fresh gates and Git identity, but disable local whole-candidate and incremental reuse because resolved dependencies may not be represented by the pointer. Keep any external inputs reproducible; a Git fingerprint does not attest to external mutable contents.

Incremental gate proof: project may opt in only for a measured expensive gate whose dependency scope is independently reviewed. Declare exact ignored source prefixes, runtime markers and required output files. Original executed PASS only, source scope and artifacts unchanged; no reuse chains or timestamp refresh; no generic backend-suite skipping. Default off; turn off if overhead exceeds benefit or dependency model uncertain. All other gates still run; final full candidate identity and independent QA remain. Do not claim runtime or token savings without measurement. On constrained hosts, diagnose confirmed resource failures instead of repeating optional local suites; rely on exact full authorized remote CI for required remote coverage. Missing or ambiguous evidence is not a PASS.

## Remote CI for project profiles

For isolated administrative edits, review the diff locally. Use the approved administrative route only if eligible. Record unexecuted product gates as NOT_RUN and keep any reuse receipt distinct. Mixed changes, runtime, gates, contracts, security or publication changes require their full applicable checks. A generator revision needs its own core regressions.

Always verify current contracts and the exact SHA before VERIFIED. Keep previously required coverage when new UI reopens FRONTEND. At onboarding install the reviewed stack through `templates/project-ci.yml.example` and run a full baseline. Initial readiness and configuration, stack or workflow changes require full checks.

| Mode | Eligibility and evidence |
| --- | --- |
| FULL (default) | Run all applicable product gates. Structural dispatch or configuration alone uses the baseline. Include active packet criteria on actual product changes, specific active publication evidence changes and unknown comparisons. The presence of a VERIFY file alone decides nothing. |
| CONTROL_ONLY | Use only for reviewed independent `ci.control` paths with a recorded basis. Validate the structural transition without a stack install. Sufficient only for dispatch under [HANDOFF.md](HANDOFF.md). |
| REUSED_ADMIN_ONLY | Optional `templates/project-ci-impact.yml.example` on an eligible single-parent administrative push. Require the original fully executed parent on the same branch and workflow within 24 hours, exact allowlist and configured job and step signatures. Identify original run and parent. No chaining, PR, manual or unknown input. |
| MERGE_REUSED | Separate opt-in under [ADAPTERS.md](ADAPTERS.md). Require exact PR base and candidate, identical tree, approved packet and risk, original full attempt, pinned inputs and reviewed independence. Preserve structural integration checks. Profile 2 requires FULL for critical changes and changed recheck paths. |

Both administrative shortcuts require additions or modifications to regular nonexecutable files. In profile 2 keep the allowlist disjoint from build inputs, tests, recheck paths and critical roots. Exclude project contracts, scoped architecture rules, evidence directories and documents consumed by builds or tests. CONTROL_ONLY permits approved control JSON and independent project Markdown or work files. Impact covers reviewed work Markdown or JSON only. Fall back to FULL on uncertainty. Never use blanket path filters.

Profile 2 push evidence must confirm both Validate project contracts and Validate candidate scope. Verify workflow installation and exact attempt metadata before adoption. For merge reuse require the observed push base, approved packet branch and one matching PR link. Record the original run, attempt, base, candidate, tree and basis. Reject truncated job lists, absent IDs, retries that change the observed attempt or completion after integration began.

The base workflow checks the harness on Linux and Windows for core changes, initial setup, manual runs or unknown comparisons. Avoid duplicate push and PR jobs for topic branches. No deployment in base CI.

Benchmark identical assertions and inventory with synthetic data on the actual host. Enable native parallel tests only after measuring equivalent coverage with compatible locks. Keep stack choices in the project. Local proof timings are distinct from context metrics. No automatic agents, persistent monitoring or scheduled benchmarks.

## Test each guarantee where it is enforced

Use the existing criteria and evidence. Preserve mandatory suites and categories. Add coverage only for the uncovered outcome in its phase.

| Check | Example for an unavailable resource |
| --- | --- |
| FRONTEND visual | A prepared conflict shows a readable explanation and the retained selection. |
| Essential interaction | Choose another option and reveal success. Verify affected focus, accessibility and responsive behavior. |
| Contract | Check the representative response shape consumed by the view. Reuse the typed example. |
| Simulated domain | No new rule engine or tests for whether a fictitious allocation was valid. |
| BACKEND authority | Compete for one resource with independent writes. Verify one winner, a conflict and one stored assignment. |
| INTEGRATION | Use the real adapter in isolation. Check mapping, recovery and final state. |

Keep client-owned guarantees and their tests. For legacy simulations use a separate approved migration. Map each assertion to a requirement, authority, consumer and replacement case. Preserve UI regressions and useful test doubles. Simplify fixtures or consolidate duplicates only with equivalent coverage. Transfer guarantees after actual BACKEND and INTEGRATION results are linked. Switch the binding, verify all affected consumers, then retire only proven duplicates. Keep gates and previous coverage until approval and evidence exist.

## Backend entry and evidence

For a server-backed project, include `backend` in `required_categories.BACKEND` and in `covers` alongside `test` on the mandatory full CI suite that discovers the server tests. A combined suite can carry both UI and server coverage in one invocation. Keep existing phase categories and critical gates. Remove the template default for projects without a server. Existing profiles can retain an equivalent specific server category with demonstrated coverage.

Once per discovery configuration, OC checks the native discovery paths and the named case. Use an isolated synthetic copy to break its assertion deliberately, confirm the registered command fails on that case, then restore and show success. Never publish the mutation. Recheck when discovery, runner or filters change. Record the case, command or gate ID, configuration and outcome in normal evidence. A category alone cannot prove discovery.

For the first actionable BACKEND packet, ARCH records one useful operation in the existing acceptance criteria. Trace entry, validated input, actor and scope, rule, write or read, response and verifiable effect. Build only the shared infrastructure it needs. Check a valid outcome and relevant denial or conflict, including re-reading stored data and asserting no unintended change. For a read, verify projection and isolation. For competing writes use a representative isolated engine and independent attempts. Report any untested guarantee. ARCH checks the named assertion, actual execution and exact CI before crediting the criterion. INTEGRATION verifies the real response, UI recovery and resulting state.
