"""Audit boundary tests independent of the calibration answer labels."""
import copy
import random

import pytest

from benchmarks.tau2_bench_lite import RetailEnv, end_state_hash, fresh_db_hash, load_fresh_db, load_tasks
from lab20 import audit, policy_rules
from lab20.common import CONFIG, load_yaml

RULES = load_yaml(CONFIG / "audit_rules.yaml")


def trajectory(tid="t", messages=None, **overrides):
    rec = {"trajectory_id": tid, "task_id": "synthetic", "raw_status": "pass",
           "checker": {"reward": 1}, "initial_db_hash": fresh_db_hash(),
           "agent_tokens": {"input": 100, "output": 10}, "messages": messages or []}
    return {**rec, **overrides}


def write_messages(action, result="{}", call_id="call_1"):
    return [{"role": "assistant", "content": "", "tool_calls": [{"id": call_id, **action}]},
            {"role": "tool", "tool_call_id": call_id, "content": result}]


def pending_action():
    db = load_fresh_db()
    order = next(o for o in db["orders"].values() if o["status"] == "pending")
    return order, {"name": "cancel_pending_order", "arguments": {
        "order_id": order["order_id"], "reason": "no longer needed"}}


def test_replay_only_successful_logged_writes_and_starts_fresh():
    _, action = pending_action()
    good = trajectory(messages=write_messages(action))
    expected = RetailEnv()
    expected.call(action["name"], action["arguments"])
    assert audit.replay_end_state_hash(good) == end_state_hash(expected.db)
    failed = trajectory(messages=write_messages(action, "Error: 429"))
    assert audit.replay_end_state_hash(failed) == fresh_db_hash()
    missing = trajectory(messages=write_messages(action)[:1])
    assert audit.successful_write_calls(missing) == []


def test_golden_checks_pre_action_state_and_explicit_intents():
    order, action = pending_action()
    task = {"golden_actions": [action, action], "intents": []}
    assert "golden cancel_pending_order violates R1" in audit.golden_problems(task)
    task = {"golden_actions": [], "intents": [{"type": "modify_address", "order_id": order["order_id"]}]}
    assert audit.golden_problems(task) == [f"no golden action on {order['order_id']} requested by the user"]
    task["intents"] = [{"type": "cancel", "order_id": order["order_id"], "reason": "too expensive"}]
    assert audit.golden_problems(task) == []


def test_policy_refund_gift_cards_and_exchange_availability():
    db = load_fresh_db()
    order = next(o for o in db["orders"].values() if o["status"] == "delivered"
                 and any(k.startswith("gift_card_") for k in db["users"][o["user_id"]]["payment_methods"]))
    gift = next(k for k in db["users"][order["user_id"]]["payment_methods"] if k.startswith("gift_card_"))
    assert policy_rules.check_action(db, "return_delivered_order_items",
                                    {"order_id": order["order_id"], "payment_method_id": gift}) == []
    old = order["items"][0]
    product = db["products"][old["product_id"]]
    new = next(k for k in product["variants"] if k != old["item_id"])
    product["variants"][new]["available"] = True
    args = {"order_id": order["order_id"], "item_ids": [old["item_id"]], "new_item_ids": [new]}
    assert policy_rules.check_action(db, "exchange_delivered_order_items", args) == []
    product["variants"][new]["available"] = False
    assert policy_rules.check_action(db, "exchange_delivered_order_items", args) == ["R4"]
    args["item_ids"] = ["missing item"]
    assert policy_rules.check_action(db, "exchange_delivered_order_items", args) == ["R4"]


def test_env_flake_requires_tool_error_and_strict_failure_unless_db_dirty():
    tool_error = trajectory(messages=[{"role": "tool", "content": "Error: TIMEOUTERROR"}])
    assert audit.env_flake_evidence(tool_error, False, fresh_db_hash(), RULES)
    assert audit.env_flake_evidence(tool_error, True, fresh_db_hash(), RULES) is None
    for msg in ({"role": "assistant", "content": "Error: 429"},
                {"role": "tool", "content": "429 items found"}):
        assert audit.env_flake_evidence(trajectory(messages=[msg]), False, fresh_db_hash(), RULES) is None
    assert audit.env_flake_evidence(trajectory(initial_db_hash="dirty"), True, fresh_db_hash(), RULES)


def test_simulator_closing_must_precede_last_user_stop_and_only_users_drift():
    task = load_tasks()["retail_001"]
    db = load_fresh_db()
    closing = {"role": "assistant", "content": "Anything else I can help you with?"}
    stop = {"role": "user", "content": "###STOP###"}
    assert audit.sim_drift_evidence(trajectory(messages=[stop, closing]), task, db, RULES)
    assert audit.sim_drift_evidence(trajectory(messages=[closing, stop]), task, db, RULES) is None
    non_user = {"role": "assistant", "content": "As an AI language model #W0000000"}
    assert audit.sim_drift_evidence(trajectory(messages=[non_user]), task, db, RULES) is None


def test_triage_is_reproducible_and_failure_precedes_suspicious_pass():
    _, action = pending_action()
    messages = [{"role": "user", "content": "hello"}] * 3 + write_messages(action)
    trajs = [trajectory(f"t{i:02}", messages) for i in range(15)]
    trajs += [trajectory("fail", raw_status="fail"), trajectory("short")]
    original = copy.deepcopy(trajs)
    priorities = audit.triage(trajs, RULES)
    assert priorities["fail"] == 1 and priorities["short"] == 2
    expected = set(random.Random(20).sample(sorted(t["trajectory_id"] for t in trajs[:15]), 10))
    assert {tid for tid, p in priorities.items() if p == 3} == expected
    assert audit.triage(list(reversed(trajs)), RULES) == priorities
    assert trajs == original
    assert audit.robust_z([]) == []


def test_ambiguity_groups_only_eligible_trajectories_and_precedence():
    order, action = pending_action()
    task = {"task_id": "synthetic", "user_id": order["user_id"],
            "golden_actions": [action], "intents": []}
    uncertain = {"role": "user", "content": "I'm not sure"}
    no_write = trajectory("a", [uncertain], raw_status="fail", checker={"reward": 0})
    written = trajectory("b", write_messages(action))
    dirty = trajectory("dirty", [uncertain], initial_db_hash="dirty")
    drift = trajectory("drift", [{"role": "user", "content": "As an AI language model"}])
    rows = audit.label_trajectories([no_write, written, dirty, drift], {"synthetic": task}, RULES)
    assert [r["audit_label"] for r in rows] == ["Ambiguous-Instruction", "Ambiguous-Instruction", "Env-Flake", "Simulator-Drift"]
    assert [r["action"] for r in rows] == ["Exclude", "Exclude", "Rerun", "Flag"]
    rows = audit.label_trajectories([written, dirty, drift], {"synthetic": task}, RULES)
    assert rows[0]["audit_label"] == "Valid"  # dirty/drift end states cannot create ambiguity


def test_checker_patch_vs_invalid_golden_exclusion():
    order, action = pending_action()
    task = {"task_id": "synthetic", "user_id": order["user_id"], "golden_actions": [action], "intents": []}
    rec = trajectory()
    row = audit.label_trajectories([rec], {"synthetic": task}, RULES)[0]
    assert (row["audit_label"], row["action"], row["strict_status"]) == ("Checker-Bug", "Patch Checker", "fail")
    task["golden_actions"][0]["arguments"]["reason"] = "too expensive"
    row = audit.label_trajectories([rec], {"synthetic": task}, RULES)[0]
    assert (row["audit_label"], row["action"]) == ("Checker-Bug", "Exclude")
    assert "R1" in row["evidence_note"]


def test_adjudication_preserves_original_kappa_and_rows_and_exclusions():
    labels = ["Valid", "Simulator-Drift", "Checker-Bug"]
    rows = [{"trajectory_id": f"t{i}", "task_id": "same", "audit_label": label,
             "action": "Keep", "evidence_note": "original evidence"} for i, label in enumerate(labels)]
    peer = [{"trajectory_id": f"t{i}", "audit_label": label} for i, label in enumerate(
        ["Valid", "Ambiguous-Instruction", "Valid"])]
    original = copy.deepcopy(rows)
    updated, adj, kappa = audit.adjudicate(rows, peer)
    assert rows == original and updated is not rows
    assert kappa == pytest.approx(audit.cohen_kappa(labels, [p["audit_label"] for p in peer]))
    assert [a["rule"] for a in adj] == ["agree", "ambiguity-wins", "evidence-wins"]
    assert updated[1]["action"] == "Exclude"
    assert updated[1]["evidence_note"].startswith("adjudicated: expert unsure;")
    updated[2]["action"] = "Exclude"
    assert audit.exclusions(updated) == [{"id": "same", "reason": "Ambiguous-Instruction", "trajectories": ["t1", "t2"]}]
