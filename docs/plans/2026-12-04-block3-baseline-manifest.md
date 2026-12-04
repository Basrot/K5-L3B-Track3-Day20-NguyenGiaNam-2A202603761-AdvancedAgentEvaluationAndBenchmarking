# Block 3 Baseline and Manifest implementation plan

Goal: complete the 15 Block 3 TODOs, measure baseline on 45 clean tasks with n=4/k=4, classify failures, and generate a validated manifest for NguyenGiaNam.

Spec: lab20/metrics.py, failures.py and manifest.py docstrings; pipeline.py/report.py consumers; configs and submission requirements.

Approach: estimate per-task pass^k from final trials, use the prescribed task bootstrap and Wilson interval, price all attempts after alias-to-snapshot resolution, and retain simulator overhead separately. Classify failed final trials by the exact rule precedence and rank frequency × leverage. Build manifest from verified original pins/checksums/lockfile, immutable snapshots, actual harness commit and measured baseline; reject invalid contracts before writing.

- [x] Add meaningful boundary tests and run them before implementation.
- [x] Implement reliability and unit economics; verify retry accounting and cached input pricing.
- [x] Implement MECE failure rules, pre-action replay on an independent DB and priority ranking.
- [x] Implement budget cap, manifest assembly and validation; test rejection paths.
- [x] Run baseline and manifest with the existing pipeline, inspect outputs and explain actual metrics/failure priorities.
- [x] Run all tests, independently review, verify integrity and generate a report skeleton for review.

Review focus: all-k success versus at-least-one success; bootstrap sampling tasks rather than trials; recovered tool errors; no shared replay state between failures; malformed/nonfinite manifest values; original vs clean slice identity; accurate snapshot and installed version capture.

No changes to pinned benchmark/harness, model/pricing configs or reference data. No N21 fixes, commit, push or merge requested. A generated report is a draft; user-authored TEAM NOTE content must not be overwritten or misrepresented as the user's own work.

Evidence: baseline CLI completed 180 trials / 190 attempts, 85 solved, pass^1=0.4722222, pass^4=0.3333333 (task bootstrap CI [0.2, 0.4666667]). Failure distribution: infra70/tool9/context8/policy7/simulator1/Other0. Full cost USD2.4350844 and cap USD27.40. Manifest validation and report generation succeed. Full suite: 87 passed.

Boundary correction: added a failing test showing binary float cent rounding could turn USD0.07 into USD0.08; Decimal quantize after six-decimal rounding fixes it (RED→GREEN). No actual baseline metric changed.

Git environment correction: old CRLF checkout metadata incorrectly marked byte-identical protected files dirty. After approved index refresh and restricted renormalization, no staged content difference remains and harness dirty=False. No commit was made.

Independent review: no actionable findings; reviewer independently recomputed raw-log metrics, every failure label, and the manifest with its original timestamp. Scope excluded generalized malformed-log handling, N21 fixes, earlier-block review and user-authored report notes. Detailed explanation is in reports/block3_baseline_manifest_notes.md.
