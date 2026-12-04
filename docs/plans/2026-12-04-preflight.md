# Preparation and Pre-flight implementation plan

Goal: complete preparation and the four Pre-flight TODOs on `feat/agent-evaluation-baseline`, with explanations and reproducible evidence.

Spec: README.md, CHECKPOINTS.md, and docstrings in eval_runner/runner.py and lab20/preflight.py.

Approach: extend the provided Python runner and validation functions. Keep the supplied benchmark, harness, slices, configuration, and lockfile intact. Use a local `.venv` with the exact lockfile versions. Work in the current checkout as requested; do not create another branch or worktree.

- [x] Read policy and at least five complete calibration trajectories; record provisional labels and quoted evidence before implementing any detector.
- [x] Set up `.venv`, copy the offline `.env` template, verify installed dependencies against requirements.lock.
- [x] Run existing Pre-flight public tests before implementation; add focused boundary tests for budget, attempt isolation, pilot schema, and interrupted failure streaks.
- [x] Implement runner budget admission and create a fresh RetailEnv (including its clock) inside every attempt.
- [x] Implement pilot schema/DB/environment checks, returning actionable problem strings.
- [x] Implement timestamp-sorted failure streaks; fallback only for a streak strictly longer than 15 minutes or spending strictly above budget.
- [x] Run focused tests and the real Pre-flight CLI, inspect reports/preflight.json and pilot logs, and review the diff for scope and input integrity.

Review focus: exact budget boundary; retries starting with clean DB and independent clock; booleans rejected for numeric log fields; missing/malformed pilot data reported; a successful health event breaks the failure streak. Existing tests for later blocks remain outside this milestone.

Budget limitation: the required admission rule uses the largest historical attempt cost, initially zero. It does not guarantee that an unexpectedly more expensive first/next attempt cannot exceed the cap. Preserve the lab's specified algorithm and explain this limitation.

No commit, push, or merge is part of this step.

Execution evidence: initial focused run had 21 failures and 3 passes (unimplemented TODOs and CRLF pin mismatches). After implementation and restoring exact original LF bytes, the focused run has 24 passes and 19 later-block tests deselected. `python -m lab20 preflight` returns `ok: true`; `pip check` reports no broken requirements.

Environment decision: use the desktop-bundled Python 3.12.16 to create a standard local venv because no standalone Python is installed. Add LF attributes for pinned input paths and restore those files from exact Git HEAD bytes only after checking differences are exclusively CRLF conversion. The checksums and pins are unchanged.

Independent review: no actionable findings. Reviewer reran all 14 new boundary tests successfully and verified protected inputs have no content diff.
