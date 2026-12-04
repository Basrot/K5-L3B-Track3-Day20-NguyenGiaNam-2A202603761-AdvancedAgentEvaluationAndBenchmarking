"""OFAT invariants and refusal of incomparable runs."""
import copy
import json

import pytest

from lab20 import ofat
from lab20.common import SLICES


def results_with_passes(passes):
    return [{**config, "summary": {"task_set_sha256": "same"},
             "records": [{"task_id": f"t{i // 2}", "trial": i % 2, "attempt": 0,
                          "status": "pass" if i < count else "fail"} for i in range(10)]}
            for config, count in zip(ofat.build_ofat_plan(), passes)]


def reference(passes=8):
    return {"task_set_sha256": "same", "trials": 10, "passes": passes, "pass_1": passes / 10}


def test_custom_plan_is_cumulative_and_does_not_mutate_inputs():
    local = {"harness": "h0", "simulator": "s0", "model": "m0"}
    ref = {"harness": "h1", "simulator": "s1", "model": "m1"}
    original = copy.deepcopy((local, ref))
    plan = ofat.build_ofat_plan(local, ref)
    assert [(p["harness"], p["simulator"], p["model"]) for p in plan] == [
        ("h0", "s0", "m0"), ("h1", "s0", "m0"), ("h1", "s1", "m0"), ("h1", "s1", "m1")]
    assert (local, ref) == original
    assert ofat.validate_ofat_plan(plan) == []


def test_validator_rejects_empty_missing_and_repeated_factors():
    assert ofat.validate_ofat_plan([])
    plan = ofat.build_ofat_plan()
    assert ofat.validate_ofat_plan(plan[:-1])
    del plan[1]["model"]
    assert ofat.validate_ofat_plan(plan)
    plan = ofat.build_ofat_plan()
    plan[3] = {**plan[2], "harness": "team", "changed_factor": "harness"}
    assert ofat.validate_ofat_plan(plan)


def test_final_error_counts_as_failure_and_logs_need_not_be_sorted():
    records = [{"task_id": "a", "trial": 0, "attempt": 3, "status": "error"},
               {"task_id": "a", "trial": 0, "attempt": 0, "status": "pass"},
               {"task_id": "a", "trial": 1, "attempt": 0, "status": "pass"}]
    assert ofat.score(records) == (1, 2)
    assert ofat.final_attempts([]) == {}


@pytest.mark.parametrize("problem", ["budget", "different_pairs", "all_incomplete"])
def test_run_ofat_checks_actual_complete_log_pairs(tmp_path, monkeypatch, problem):
    task_file = tmp_path / "tasks.json"
    task_file.write_text(json.dumps({"task_ids": ["a", "b"]}))
    calls = []

    def fake_run(benchmark, task_ids_file, n_trials, max_budget_usd, output_dir, **config):
        assert benchmark == "tau2-bench-retail" and task_ids_file == task_file
        assert n_trials == 2 and max_budget_usd == 15
        calls.append(config)
        output_dir.mkdir(parents=True)
        pairs = [(tid, trial) for tid in ["a", "b"] for trial in range(2)]
        if problem == "all_incomplete":
            pairs = pairs[:-1]
        elif problem == "different_pairs" and len(calls) == 2:
            pairs[-1] = ("unexpected", 1)
        records = [{"task_id": tid, "trial": trial, "attempt": 0, "status": "pass"} for tid, trial in pairs]
        (output_dir / "results.jsonl").write_text("".join(json.dumps(r) + "\n" for r in records))
        # Deliberately identical metadata: only inspection of logs can find bad pairs.
        return {"task_set_sha256": "same", "completed_trials": 4,
                "stopped_early": problem == "budget"}

    monkeypatch.setattr(ofat, "run_eval", fake_run)
    with pytest.raises(ValueError):
        ofat.run_ofat(task_file, 2, 15, tmp_path / "runs")


def test_explicit_empty_plan_is_rejected_before_execution(tmp_path, monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail("invalid plan must be rejected before running evaluations")
    monkeypatch.setattr(ofat, "run_eval", forbidden)
    with pytest.raises(ValueError):
        ofat.run_ofat(SLICES / "retail_dev_task_ids.json", 2, 15, tmp_path, plan=[])


def test_attribution_signed_deltas_and_nonzero_reference_residual():
    rows = ofat.attribution_table(results_with_passes([3, 6, 5, 7]), reference())
    assert all(set(row) == set(ofat.OFAT_COLUMNS) for row in rows)
    assert [r["delta_passes"] for r in rows[1:4]] == [3, -1, 2]
    assert rows[4]["delta_passes"] == 4 and rows[6]["delta_passes"] == 1
    assert rows[6]["delta_pass_1"] == 0.1
    text = ofat.commentary(rows)
    assert "Harness" in next(s for s in text.split(". ") if "priority #1" in s)
    assert "+" in text and "-" in text and "75.0%" in text


@pytest.mark.parametrize("problem", ["reference_count", "run_count", "pairs", "hash"])
def test_attribution_rejects_incomparable_results(problem):
    results, ref = results_with_passes([3, 6, 5, 7]), reference()
    if problem == "reference_count":
        ref["trials"] = 20
    elif problem == "run_count":
        results[2]["records"].pop()
    elif problem == "pairs":
        results[2]["records"][-1]["task_id"] = "different"
    else:
        results[2]["summary"]["task_set_sha256"] = "different"
    with pytest.raises(AssertionError):
        ofat.attribution_table(results, ref)


def test_zero_gap_commentary_does_not_divide_by_zero():
    rows = ofat.attribution_table(results_with_passes([3, 6, 2, 3]), reference())
    text = ofat.commentary(rows)
    assert "Simulator" in next(s for s in text.split(". ") if "priority #1" in s)
    assert "N/A" in text and "gap" in text


def test_negative_gap_keeps_signed_contributions():
    rows = ofat.attribution_table(results_with_passes([8, 6, 7, 3]), reference())
    assert rows[4]["delta_passes"] == -5
    assert sum(row["delta_passes"] for row in rows[1:4]) == -5
    text = ofat.commentary(rows)
    assert "-50.00 percentage points" in text
    assert "Model" in next(s for s in text.split(". ") if "priority #1" in s)
