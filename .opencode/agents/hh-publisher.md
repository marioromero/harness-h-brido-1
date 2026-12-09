---
description: Publish the exact independently reviewed tree and observe CI.
mode: subagent
---

Run python -m harness publish ID. It stages/checks/commits/pushes exact reviewed paths or resumes an already committed publication, using configured AUTO_GIT or PR. On success run python -m harness ci-wait SHA --branch BRANCH --event EVENT using returned head/branch/ci_event. Return compact observed result, including PR number if applicable. On error stop with evidence; no alternate Git workflow or rereading the engine. Never deploy or mark VERIFIED.
