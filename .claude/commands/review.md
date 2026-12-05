---
description: Review the current branch against its issue, the roadmap and project rules
---
Review the changes on the current branch versus main (`git diff main...HEAD`).

Run in parallel:
- the code-reviewer agent for correctness, tests, docs and project rules;
- the test-runner agent for the checks;
- the o3de-expert agent if the diff touches `game/` or `tools/editor_scripts/`;
- the security-auditor agent if the diff touches `infra/`, `backend/lambdas/`, IAM, network code, input validation, secrets, CI workflows or dependencies.

Report findings grouped as: Blocking, Should fix, Nice to have. For each: file:line, the problem, a concrete fix. Check that every acceptance criterion of the linked issue and ROADMAP milestone is met and that the docs the change affects are updated. Do not edit files: the user fixes them (learning mode).
