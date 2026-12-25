---
description: Run a hostile adversarial logic audit on uncommitted directory changes
---

Act as a Principal Staff Engineer performing a hostile, adversarial design audit on the current uncommitted changes in this workspace (`git diff` and `git status`).

1. First, run `git diff` in the terminal to inspect every modified and newly created file in the directory.
2. Do NOT summarize the code or check syntax/formatting.
3. Identify the top 3–5 semantic logic bugs, silent data-loss risks, or unintended side effects across these areas:
   - **Silent Context/Data Loss:** AST fallbacks, chunking boundaries without overlap, swallowed exceptions, or truncated payloads.
   - **State & Loop Hazards:** LangGraph state overwrites, missing `recursion_limit`, or React stale closures/race conditions.
   - **Side-Effect Blast Radius:** Unsafe file paths, destructive git/shell commands, or unvalidated LLM tool inputs.
   - **Boundary Inputs:** Empty lists, huge files, or malformed outputs passed to downstream nodes.

For each vulnerability found, output:
- **File & Line:** Where the flaw lives in the directory.
- **Failure Scenario:** Exact input that triggers silent failure.
- **Invariant Test:** A `pytest` or `vitest` assertion to add to our test suite to catch it permanently.
-