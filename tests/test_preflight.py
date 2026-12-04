"""Boundary checks for preparation and the Pre-flight milestone."""
import copy
import json
from types import SimpleNamespace

import pytest

from benchmarks.tau2_bench_lite import fresh_db_hash
from eval_runner import runner
from lab20 import preflight
from lab20.common import SLICES


def pilot_record():
    return {
        "task_id": "retail_000", "trial": 0, "attempt": 0, "status": "fail",
        "agent_tokens": {"input": 10, "cached_input": 0, "output": 2},
        "sim_tokens": {"input": 5, "output": 1}, "wall_clock_sec": 1.0,
        "initial_db_hash": fresh_db_hash(), "messages": [],
        "termination_reason": "user_stop",
    }


def write_pilot(path, records):
    (path / "results.jsonl").write_text(
        "".join(json.dumps(r) + "\n" for r in records), encoding="utf-8")


def test_pilot_accepts_task_failure_and_counts_distinct_tasks(tmp_path):
    rec = pilot_record()
    write_pilot(tmp_path, [rec, {**rec, "attempt": 1}])
    assert preflight.verify_pilot(tmp_path, 1) == []
    assert preflight.verify_pilot(tmp_path, 2)


@pytest.mark.parametrize("field,value", [
    ("trial", True), ("attempt", "0"), ("status", "unknown"),
    ("wall_clock_sec", False), ("messages", {}),
    ("agent_tokens", {"input": 1, "cached_input": 0}),
    ("sim_tokens", {"input": True, "output": 1}),
])
def test_pilot_reports_bad_field(tmp_path, field, value):
    rec = pilot_record()
    rec[field] = value
    write_pilot(tmp_path, [rec])
    problems = preflight.verify_pilot(tmp_path, 1)
    assert any(field in p and "retail_000" in p for p in problems)


def test_pilot_reports_missing_fields_and_environment_errors(tmp_path):
    rec = pilot_record()
    del rec["messages"]
    rec["status"] = "error"
    rec["termination_reason"] = "infra_error"
    rec["initial_db_hash"] = "dirty"
    write_pilot(tmp_path, [rec])
    problems = preflight.verify_pilot(tmp_path, 1)
    assert any("messages" in p for p in problems)
    assert any("environment" in p.lower() for p in problems)
    assert any("retail_000" in p and "trial=0" in p and "attempt=0" in p
               and "database" in p.lower() for p in problems)


def test_pilot_reports_missing_malformed_and_non_object_logs(tmp_path):
    assert preflight.verify_pilot(tmp_path, 1)
    (tmp_path / "results.jsonl").write_text("not json\n", encoding="utf-8")
    assert preflight.verify_pilot(tmp_path, 1)
    write_pilot(tmp_path, [None])
    assert preflight.verify_pilot(tmp_path, 1)


def test_fallback_success_breaks_streak_and_budget_boundary_is_strict():
    events = [
        {"ts": "2026-12-03T13:00:00+07:00", "ok": False},
        {"ts": "2026-12-03T13:14:00+07:00", "ok": False},
        {"ts": "2026-12-03T13:15:00+07:00", "ok": True},
        {"ts": "2026-12-03T13:16:00+07:00", "ok": False},
        {"ts": "2026-12-03T13:30:00+07:00", "ok": False},
    ]
    original = copy.deepcopy(events)
    decision, reason = preflight.should_fallback(list(reversed(events)), 15.0, 15.0)
    assert decision is False and "14.0" in reason
    assert events == original
    assert preflight.should_fallback([], 15.0, 15.0)[0] is False
    assert preflight.should_fallback([], 15.01, 15.0)[0] is True
    # After recovery, the historical longest streak still governs this contract.
    long_streak = [events[0], {"ts": "2026-12-03T13:16:00+07:00", "ok": False},
                   {"ts": "2026-12-03T13:17:00+07:00", "ok": True}]
    assert preflight.should_fallback(long_streak, 0, 15)[0] is True


@pytest.mark.parametrize("budget,expected_attempts", [(0.25, 1), (0.49, 1), (0.5, 2)])
def test_runner_budget_boundary_and_retry_state_isolation(tmp_path, monkeypatch, budget, expected_attempts):
    environments = []

    def episode(task, env, *args, **kwargs):
        assert "retry_contamination" not in env.db
        assert env.clock() == "2026-12-03T00:00:00Z"
        assert all(env is not old and env.clock is not old.clock for old in environments)
        environments.append(env)
        env.db["retry_contamination"] = True
        env.clock = lambda: "dirty clock"
        return SimpleNamespace(
            termination_reason="rate_limited" if len(environments) == 1 else "user_stop",
            agent_input=10, agent_cached=0, agent_output=1, sim_input=0, sim_output=0,
            wall_clock_sec=1.0, turns=1, messages=[],
        )

    monkeypatch.setattr(runner, "run_episode", episode)
    monkeypatch.setattr(runner.CostMeter, "attempt_total_usd", lambda self, rec: 0.25)
    summary = runner.run("tau2-bench-retail", SLICES / "retail_dev_task_ids.json",
                         2, budget, tmp_path, limit=2)
    assert summary["attempts"] == expected_attempts
    assert summary["stopped_early"] is True
    assert summary["spent_usd"] <= budget
    records = [json.loads(line) for line in (tmp_path / "results.jsonl").read_text().splitlines()]
    assert all(r["initial_db_hash"] == fresh_db_hash() for r in records)
    assert [r["attempt"] for r in records] == list(range(expected_attempts))
