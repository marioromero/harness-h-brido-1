# Setup-only execution (before READY)

Architect leads onboarding; product packets remain blocked. A GitHub-only chat cannot perform local installs or claim to have tested them.

ARCH creates [HH-ONBOARDING], commits an approved .harness/setup.json from templates/setup.json and the reviewed gate registry. List actual allowed paths for scaffold, .gitignore, project CI, isolated tests and master gallery; no business features or production data. Each approved command has id, argv, timeout_s, optional cwd/env. Record profile.python_command (python, python3 or py -3), then use it throughout this project. Separate setup plans are possible when Figma export arrives later. No extra generic owner approval.

Setup, init and doctor do not collect private values. Use synthetic configuration and disposable CI services. At the first authorized service check follow [the private owner procedure](ADAPTERS.md#credentials). A required TEST metadata check uses a read-only identity. Leave server writer access for the approved backend operation. Report only the pending action and a sanitized verification receipt. Resume the checkpoint after verification.

With a directed setup plan tell the owner to enter OK in OpenCode. Use hh-setup for actual setup work. /hh-setup is an optional recovery shortcut.
1. Check correct repo and sync clean workspace, then python -m harness setup check. For interrupted setup publication, inspect existing local report and resume setup publish; do not regenerate scaffold.
2. Run python -m harness setup run. Approved commands are checkpointed and completed commands on same base skipped. Prepare remaining scoped shell/gallery/config/fixture files. Report missing prerequisite if runtime unavailable.
3. Run python -m harness setup verify. Actual locally available mandatory baseline gates, remote-only marked NOT_RUN until CI, candidate/blob identity; generated outputs must not dirty source. No repeat of unchanged verified work merely for handoff.
4. Run python -m harness setup publish. Checks tested candidate, stages scoped files, commits/pushes once or recovers same commit. Isolated PR on topic hh/setup-<id>. ARCH merges reviewed setup after full CI. Use ci-wait with exact returned SHA/branch/event. Baseline must be full, not CONTROL_ONLY. If NO_CHANGES, observe actual existing baseline or execute real baseline workflow.
5. Report setup ID, SHA, gate results, CI and gallery access to onboarding issue. ARCH independently observes evidence; owner approves rendered gallery if UI. Never mark READY from setup helper.

Set shell tool timeout above approved command or total gate timeout. If interrupted, inspect local progress before retrying. No permanent setup activity after READY. Normal product work uses OK.
