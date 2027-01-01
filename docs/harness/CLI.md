# Local CLI — selective reference

Use the Python invocation recorded in profile.python_command (examples use python). From project root:

- python -m harness init --name "Project" --repo owner/project --branch main --ui web --database yes --opencode-major 2
  Use `--database yes` for a server DB, `no` for none, or `local` for a UI with client-only storage. A new UI with server DB starts with deferred connection evidence per [ADAPTERS.md](ADAPTERS.md).
- python -m harness status; doctor; ready; validate
  Both status and ARCH context expose `continuation` as a local hint. In ACTIVE read live HH1. For a pending review reconcile operations and confirm the prior evidence on the exact revision. Null action and actor mean finished only in COMPLETE or RELEASED.
- python -m harness context --actor ARCH (or OC) [--since SHA --retained PATH (repeatable)]
- python -m harness context --requirement R-001 (also --group, --decision, --component)
  For an active group with shared requirements, `context --group B-001` includes derived `contract_hashes` for the packet. Keep those paths in architecture_refs. Never copy the derived field back into the group.
- python -m harness context --excerpt src/form.ts saveDraft --excerpt tests/form.spec.ts "keeps pending edits"
  Optional read-only lookup for tracked UTF-8 working files within an active packet (1 MiB each). Repeat up to 16 pairs. Matches are literal and case-sensitive, grouped by file in first-request order with duplicate anchors collapsed. Each count includes all matching lines. Only the first three locations per anchor contribute windows of five lines before and seven after. For additional hits more_lines lists positions 4 through 15 and last_line identifies the final position beyond that limit. Overlaps merge. Each file shares the 16,000-character source budget equally. Long lines end in ... after clipping. Check omitted_lines and match locations before inferring absence. Use targeted reads for missing context. Never request sensitive material.
- python -m harness context --lines src/form.ts 41-47,90,105-109 --lines tests/form.spec.ts 211-229
  Choose either --excerpt or --lines per call. Both accept the same --trial ID DISPATCH_SHA and enforce identical scope, redaction and output budgets. Quote comma lists in PowerShell. Intervals are inclusive, one-based and merged per file. Use up to 16 selections, 16 intervals per selection and 300 lines per interval. Both modes return line_count. Ranges crossing the end of a file return available lines and trimmed_at_eof lists the original ranges. past_eof lists ranges starting after the last line, which contribute no text. Keep valid results from the batch. Check the file and use an anchor if a needed location is missing. Malformed, reversed, oversized or unauthorized requests still fail the batch. Recheck locations after edits. In excerpts, location_only lists reported positions without a returned row. clipped_lines identifies shortened rows. omitted_lines counts skipped rows within requested windows only. Zero does not guarantee every match was shown.
- python -m harness context --trial ID DISPATCH_SHA --excerpt src/form.ts saveDraft
  For a separately directed local inspection, supply the full dispatch SHA from ARCH. The clean tracked checkout must be on experiment.base_branch at that single-parent commit. Its only change from experiment.product_base_sha must be the approved trial packet. Use trial_only true, experiment.mode LOCAL_ONLY, explicit authority, exact allowed_paths and matching READY phase and next_group with ARCH next and no active packet. Reads committed blobs. This command grants no execution rights and does not validate delivery or historical receipts. For an existing project keep its own core and migration rules.
- python -m harness design-prompt
- python -m harness setup check|run|verify|publish (onboarding only)
- python -m harness baseline-clean
- python -m harness sync [--carry] (dirty carry applies only to an eligible profile-1 correction, see CHECKOUT.md)
- python -m harness handoff --actor ARCH --emit ID
  Read-only dispatch preflight on the clean approved branch. Returns the core version and either HEADER_READY or ALREADY_DISPATCHED. Correct failures in ARCH. See [HANDOFF.md](HANDOFF.md) for the separate CI and posting steps.
- python -m harness handoff --actor OC --claim
  Parse the JSON object independent of whitespace. Fresh and restored profile-2 work includes applicable file checks, planned components and full scenarios, including inherited constraints for literal edits. For local extensions consult the keys in consult_packet at message.ref. Read the complete source on any uncertainty. An ordinary resume omits work. For VISUAL profiles see [derived focus](DATA-SCHEMAS.md#visual-dispatch-in-profile-2). A fresh claim already includes the local preflight. Use standalone preflight only for diagnosis.
- python -m harness handoff --actor ARCH --diagnose
  For an unchanged profile-2 dispatch, inspect the live task, base, branch, PR and CI once. Use the canonical checkout at the dispatch base. This read-only observation cannot detect edits on another machine.
- python -m harness preflight ID; plan ID [--gate G-ID]
- python -m harness literal-check ID (claimed, unstaged) or bundle BASE (committed)
- python -m harness integration-check ID PR_NUMBER BASE_SHA HEAD_SHA (ARCH after merge on clean merge commit, before recording acceptance)
- python -m harness.operations reuse-preview PRIOR_ISSUE --request-file FILE --observation-file FILE (optional ARCH read-only check of known closed local preview with current observed content; see OPERATIONS-RELAY.md)
- python -m harness progress
- python -m harness credentials SQL.TEST [--ensure | --rotate FIELD | --edit]
  Private OWNER terminal only. Omit flags to check presence. Fill missing entries with `--ensure`, renew one known field with `--rotate`, or review existing entries with `--edit`. Supply no values as arguments. A trusted adapter must still verify target and permissions per [ADAPTERS.md](ADAPTERS.md).
- python -m harness db-check .harness/.run/observation.json
- python -m harness model primary --available NAME [--available OTHER --failed NAME --reason QUOTA]
- python -m harness audit warm (or cold), then audit EVENT at chosen milestones, then audit off
- python -m harness audit summarize --observation PATH (optional local analysis of normalized events, see OBSERVATIONS.md)
- python -m harness handoff --claim --restore-work (restore the scope after context loss in an existing OC claim)
- Optional local diagnostics or legacy publication only: python -m harness verify ID and proof ID
- Legacy only: python -m harness bind-review ID --response .harness/.run/ID/reviewer-response.json
- python -m harness recover ID
- python -m harness prune ID (optional; accepted inactive group, only local duplicates of exact committed successful evidence)
- python -m harness deliver ID [--body-file .harness/.run/ID/result.md] [--timeout 600]
- python -m harness ci-check SHA [--branch BRANCH --event push|pull_request]
- python -m harness ci-wait SHA [--branch BRANCH --event push|pull_request --timeout 600]
- python -m harness post ID --kind BLOCK --body-file .harness/.run/ID/block.md
- python -m harness ci; core-impact; product-mode; impact (CI usage)
- publish ID; prepare-publication ID; stage-publication ID; publish-check ID (diagnostic publication primitives; normal orchestrator uses deliver)

Semicolon-separated examples are separate commands. init creates DRAFT without overwrite. doctor requires an installed project and observes local tools. On the base template use status and validate. Project readiness validates structure. ARCH verifies the underlying evidence. context/plan read-only; preflight validates scope before coding. verify uses configured reuse automatically, prints failure tail and diagnostic path; bind-review binds actual delegated response. recover can fetch a published commit for inspection without moving HEAD or editing files. deliver --body-file - reads a sanitized summary from standard input. prune is explicit, never automatic; preserves pending work and failed diagnostics. deliver uploads only a topic in profile 2, observes exact CI before replying; no AI publisher. Exit 2 means pending, not failure. ci-check/ci-wait --allow-control is for structural dispatch evidence only, never product acceptance. See EXECUTION.md for normal flow, SETUP.md for onboarding, HANDOFF.md for transitions. No auto deploy.
