# Local CLI

Python 3.11+ (Windows py -3 or configured python executable), Git, GitHub CLI for connectivity/impact, approved project tools. From repo root:

- python -m harness init --name "Project" --repo owner/project --branch main --ui web --database yes --opencode-major 2
- python -m harness status
- python -m harness context --actor ARCH (or OC) [--since <last-read-sha>]
- python -m harness context --requirement R-001 (or --component CONTROL-ID)
  Context routing and lookup are read-only; reuse hints require actual retained content. No tests or approvals are run.
- python -m harness doctor
- python -m harness ready
- python -m harness validate (structural state, active packet and resolved plan)
- python -m harness preflight F-001 (before coding)
- python -m harness baseline-clean (after committed setup build/test)
- python -m harness design-prompt (requires approved UI triage; renders the tailored Figma Make prompt)
- python -m harness sync
- python -m harness handoff --actor OC
- python -m harness plan F-001 [--gate G-ID]
- python -m harness verify F-001 --reuse
- python -m harness proof F-001
- python -m harness prepare-publication F-001
- python -m harness publish-check F-001
- python -m harness ci
- python -m harness impact

init creates missing dynamic files and compatible OpenCode configuration, refuses to overwrite. It generates DRAFT state, not approval. Chat architect with GitHub-only access can create identical files from templates/project/ and selected config, then OC checks them locally. Doctor observes actual versions, origin, branch, remote SHA and gh authentication; no installs, credential output or DB connection. Readiness validates structured records/files, not human truth; architect checks evidence. Sync fast-forward only on correct clean branch. Plan read-only, does not execute commands or create evidence. Verify records local proof and compact report under ignored .harness/.run. Review record is supplied from an independent reviewer using templates/review.json; prepare-publication validates, copies final reports; stage explicit paths, then publish-check. No command commits, pushes or deploys. CI executes configured full project plan without local reuse. Impact only for CI; defaults to full. See QUALITY.md.
