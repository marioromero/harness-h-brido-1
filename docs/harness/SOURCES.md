# Integration references

Verify actual tool versions during onboarding; interfaces evolve.
- OpenCode agents: https://opencode.ai/docs/agents/
- V1/V2 migration: https://opencode.ai/docs/migrate-v1/
- Permissions: https://opencode.ai/docs/permissions/
- Commands: https://opencode.ai/docs/commands/
- Figma Make code export: https://help.figma.com/hc/en-us/articles/33649966245783-Edit-the-code-of-a-functional-prototype-or-web-app

The base supplies V1 and V2 config templates; validate effective local permissions and role delegation before READY. Instructions and permissions are workflow controls, not OS sandbox guarantees. No hard-coded model/provider. Project stack dependencies and CI setup must be chosen and validated for each project.

Remote evidence uses the GitHub REST workflow job list for a specific run attempt. Inspect the original run and steps when diagnosing mismatches.
https://docs.github.com/en/rest/actions/workflow-jobs
