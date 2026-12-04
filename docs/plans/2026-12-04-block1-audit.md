# Block 1 audit implementation plan

Goal: implement all 14 Block 1 TODOs on the existing branch, produce evidence-backed labels for the 60 supplied trajectories and the derived clean slice.

Spec: module/function docstrings in lab20/audit.py and lab20/policy_rules.py; README, CHECKPOINTS and config/audit_rules.yaml. Preparation notes already contain five manually read trajectories.

Approach: use the provided environment and strict checker unchanged. Encode R0–R4 against pre-action state, replay successful logged writes on a fresh environment, collect trajectory-level evidence, then group eligible trajectories by task to decide ambiguity. Apply precedence Env-Flake > Simulator-Drift > Ambiguous-Instruction > Checker-Bug > Valid. Adjudicate against supplied peer labels without mutating original rows; compute kappa before adjudication.

- [x] Add boundary tests and observe failures before implementing.
- [x] Implement policy, replay, golden validation, detectors and deterministic triage.
- [x] Implement two-pass labels with evidence, kappa, adjudication and task exclusions.
- [x] Run focused tests and the real audit command; inspect all 60 rows, exclusions and clean slice.
- [x] Review independently, verify pin/checksum integrity and save an explanation of actual findings.

Review focus: failed/unlogged writes do not replay; state before each golden action; simulator closing marker only before the final user stop; ambiguity excludes Env-Flake/Drift cases; final Exclude rows alone determine task exclusions, with ambiguity taking precedence for the reason. Tests use synthetic data and supplied public contracts rather than copying reference labels.

No benchmark/harness/reference edits, Block 2/3 implementation, commit, push or merge are part of this milestone.

Evidence: nine new audit boundary tests and seven Block 1 public tests pass. Cumulative preparation/Pre-flight/Block 1/integrity selection: 41 passed, 11 later-block tests deselected. The real audit CLI produces 60 rows, kappa 0.3571428571, five task exclusions and 45 clean task IDs. Final labels: Valid 38, Ambiguous-Instruction 6, Checker-Bug 7, Simulator-Drift 5, Env-Flake 4.

Independent review: no actionable findings; reviewer reran nine boundary tests and independently recomputed all audit artefacts. Malformed benchmark records and duplicate tool/peer IDs are outside the supplied input contract; authentication/confirmation are outside the explicit pre-action DB policy checker. They were not added to the lab implementation.

Explanation and concrete evidence are in reports/block1_audit_notes.md; the initial manual-reading notes remain separate to preserve chronology.
