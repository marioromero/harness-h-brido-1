# Local CLI — selective reference

Python 3.11+, Git, GitHub CLI, actual approved stack. Use compatible python/python3/py -3 executable. From project root (ID examples are placeholders):

- python -m harness init --name "Project" --repo owner/project --branch main --ui web --database yes --opencode-major 2
- python -m harness status; doctor; ready; validate
- python -m harness context --actor ARCH (or OC) [--since SHA]
- python -m harness context --requirement R-001 (also --group, --decision, --component)
- python -m harness design-prompt
- python -m harness baseline-clean; sync
- python -m harness handoff --actor OC --claim
- python -m harness preflight ID; plan ID [--gate G-ID]
- python -m harness verify ID --reuse; proof ID
- python -m harness bind-review ID --response .harness/.run/ID/reviewer-response.json
- python -m harness recover ID
- python -m harness publish ID (publisher only)
- python -m harness ci-check SHA [--branch BRANCH --event push|pull_request]
- python -m harness ci-wait SHA [--branch BRANCH --event push|pull_request --timeout 600]
- python -m harness post ID --kind RESULT|BLOCK --body-file .harness/.run/ID/result.md
- python -m harness ci; core-impact; impact (CI usage)
- prepare-publication ID; stage-publication ID; publish-check ID (diagnostic primitives; normal publisher uses publish)

Each semicolon separates commands, not one shell instruction. init creates DRAFT project files without overwrite. doctor observes actual environment and connectivity; readiness validates structure and references, not human truth. context/plan read-only selective lookup. preflight checks scope and plan before coding. verify executes actual gates and writes local proof; REUSE_OFF explains invalid/off policy. bind-review binds actual delegated response, not a new review. recover is read-only. publish is the only reviewed commit/push operation; no deploy or force. ci-wait uses a bounded local loop and returns compact JSON; exit 2 means pending, not failure. post is the directed reply operation; no duplicate implementation. CI always validates current contracts; core-impact selects harness regression, optional impact defaults full. Read EXECUTION.md for ordinary sequence.
