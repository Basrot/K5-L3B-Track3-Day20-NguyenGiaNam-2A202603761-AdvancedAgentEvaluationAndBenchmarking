"""Baseline statistics, economics and failure precedence boundaries."""
import copy
import math

import numpy as np
import pytest

from benchmarks.tau2_bench_lite import load_fresh_db, load_tasks
from lab20 import failures, metrics
from lab20.common import CONFIG, FAILURE_BUCKETS, OTHER_BUCKET, load_yaml

RULES = load_yaml(CONFIG / "audit_rules.yaml")
REGISTRY = load_yaml(CONFIG / "models.yaml")
PRICING = load_yaml(CONFIG / "pricing.yaml")


def record(status="fail", **extra):
    return {"task_id": "x", "trial": 0, "attempt": 0, "status": status,
            "termination_reason": "user_stop", "messages": [],
            "config": {"target_model": REGISTRY['targets']['team']['alias'],
                       "user_simulator": REGISTRY['simulators']['ref']['alias']},
            "agent_tokens": {"input": 100, "cached_input": 50, "output": 20},
            "sim_tokens": {"input": 100, "output": 20}, "wall_clock_sec": 2.0, **extra}


def writes(action, outcomes):
    msgs = []
    for i, outcome in enumerate(outcomes):
        msgs += [{"role": "assistant", "content": "", "tool_calls": [{"id": f"c{i}", **action}]},
                 {"role": "tool", "tool_call_id": f"c{i}", "content": outcome}]
    return msgs


def test_pass_k_and_counts_use_final_attempts():
    recs = [record("pass", trial=i) for i in range(4)]
    recs.append(record("error", trial=3, attempt=1))
    assert metrics.per_task_counts(recs) == {"x": (3, 4)}
    assert metrics.pass_hat_k(3, 4, 4) == 0
    assert metrics.pass_hat_k(3, 4, 2) == 0.5
    assert metrics.reliability(recs, 4)["pass_k"] == 0


def test_bootstrap_exact_task_sampling_and_wilson_endpoints():
    values = [0, 0.25, 1, 0.75]
    rng = np.random.default_rng(20261203)
    means = np.asarray(values)[rng.integers(0, 4, size=(2000, 4))].mean(axis=1)
    assert metrics.bootstrap_ci(values) == pytest.approx(np.percentile(means, [2.5, 97.5]))
    assert metrics.wilson_ci(0, 10)[0] == pytest.approx(0)
    assert metrics.wilson_ci(10, 10)[1] == pytest.approx(1)


def test_economics_include_failed_attempts_but_solved_trial_latency_only():
    recs = [record("error", wall_clock_sec=10), record("pass", attempt=1, wall_clock_sec=5),
            record("fail", trial=1, wall_clock_sec=100)]
    econ = metrics.unit_economics(recs, REGISTRY, PRICING)
    assert econ["n_attempts"] == 3 and econ["n_trials"] == 2 and econ["n_solved"] == 1
    assert econ["p50_latency_sec"] == econ["p95_latency_sec"] == 15
    assert econ["latency_per_solved_task_sec"] == 115
    assert econ["cost_per_solved_task_usd"] == pytest.approx(3 * metrics.agent_cost_usd(recs[0], REGISTRY, PRICING))
    assert econ["full_run_cost_usd"] == pytest.approx(econ["agent_cost_total_usd"] + econ["eval_overhead_usd"])
    zero = metrics.unit_economics([record()], REGISTRY, PRICING)
    assert math.isinf(zero["cost_per_solved_task_usd"]) and math.isinf(zero["latency_per_solved_task_sec"])


def test_failure_precedence_recovery_and_replay_do_not_mutate_db():
    db = load_fresh_db()
    task = next(t for t in load_tasks().values() if t["category"] == "cancel")
    action = task["golden_actions"][0]
    task = {**task, "golden_actions": [action]}
    good = writes(action, ["{}"])
    original = copy.deepcopy(db)
    # Failure-only classification tests; success-like writes can still be in a failed record.
    assert failures.classify_failure(record(messages=writes(action, ["Error: invalid args"])), task, RULES, db)[0] == FAILURE_BUCKETS[1]
    assert failures.classify_failure(record(messages=writes(action, ["Error: bad args", "{}"])), task, RULES, db)[0] == OTHER_BUCKET
    assert failures.classify_failure(record(messages=writes(action, ["{}", "Error: bad args"])), task, RULES, db)[0] == FAILURE_BUCKETS[1]
    assert failures.classify_failure(record(messages=good), task, RULES, db)[0] == OTHER_BUCKET
    assert failures.classify_failure(record(messages=good), task, RULES, db)[0] == OTHER_BUCKET
    assert db == original
    uncertain = [{"role": "user", "content": "I'm not sure"}] + writes(action, ["Error: bad args"])
    assert failures.classify_failure(record(messages=uncertain), task, RULES, db)[0] == FAILURE_BUCKETS[3]
    assert failures.classify_failure(record("error", messages=uncertain), task, RULES, db)[0] == FAILURE_BUCKETS[4]


def test_failure_policy_pre_action_and_truncation_state_other():
    db = load_fresh_db()
    task = next(t for t in load_tasks().values() if t["category"] == "cancel")
    action = task["golden_actions"][0]
    assert failures.classify_failure(record(messages=writes(action, ["{}", "{}"])), task, RULES, db)[0] == FAILURE_BUCKETS[0]
    trunc = [{"role": "tool", "tool_call_id": "read", "content": "[truncated by harness]"}]
    assert failures.classify_failure(record(messages=trunc), task, RULES, db)[0] == FAILURE_BUCKETS[4]
    assert failures.classify_failure(record(), task, RULES, db)[0] == FAILURE_BUCKETS[2]
    assert failures.classify_failure(record(messages=trunc + writes(action, ["{}"])), task, RULES, db)[0] == OTHER_BUCKET


def test_priority_ties_use_count_and_empty_failures_have_zero_share():
    rows = [{"bucket": FAILURE_BUCKETS[0]}] * 6 + [{"bucket": FAILURE_BUCKETS[4]}] * 4
    ranked = failures.prioritise(rows, load_yaml(CONFIG / "fix_leverage.yaml"))
    assert ranked[0]["bucket"] == FAILURE_BUCKETS[0]
    assert ranked[0]["priority_score"] == ranked[1]["priority_score"] == 0.36
    assert all(r["share"] == r["priority_score"] == 0 for r in failures.prioritise([], load_yaml(CONFIG / "fix_leverage.yaml")))
