"""Frozen-contract identity, integrity and validation checks."""
import copy
import json
import shutil

import pytest

from lab20 import manifest
from lab20.common import ROOT


def valid_manifest():
    return {
        "team_name": "NguyenGiaNam", "frozen_at": "2026-12-04T16:00:00+07:00",
        "benchmark": {"repo_commit_sha": "a" * 40, "task_ids_sha256": "b" * 64, "audit_exclusions": []},
        "harness": {"git_commit_sha": "c" * 40, "system_prompt_sha256": "d" * 64, "dirty": False},
        "models": {"target_model": "agent-2026-10-01", "user_simulator": "sim-2026-08-20"},
        "protocol": {"k": 4, "n_trials": 4, "hard_budget_cap_usd_n21_n23": 20.0},
        "baseline_metrics": {"pass_1": .5, "pass_k": .25, "ci_95_pass_k": [.1, .4],
                             "cost_per_solved_task_usd": .01, "latency_per_solved_task_sec": 4,
                             "p95_latency_sec": 10, "eval_overhead_usd": 1},
    }


@pytest.mark.parametrize("section,key,value", [
    ("protocol", "k", True), ("protocol", "n_trials", 4.0),
    ("protocol", "hard_budget_cap_usd_n21_n23", float('inf')),
    ("baseline_metrics", "pass_1", float('nan')),
    ("baseline_metrics", "cost_per_solved_task_usd", -1),
    ("baseline_metrics", "ci_95_pass_k", [.3, .8]),
    ("benchmark", "audit_exclusions", [{"id": "x", "reason": "Env-Flake"}]),
    ("models", "user_simulator", "SIM-PREVIEW"),
    ("harness", "git_commit_sha", None),
])
def test_manifest_rejects_invalid_field_without_crashing(section, key, value):
    m = valid_manifest()
    assert manifest.validate_manifest(m) == []
    m[section][key] = value
    assert manifest.validate_manifest(m)


def test_manifest_missing_sections_and_timezone_are_invalid(tmp_path):
    assert manifest.validate_manifest({})
    m = valid_manifest()
    m['frozen_at'] = '2026-12-04T16:00:00'
    with pytest.raises(ValueError):
        manifest.write_manifest(m, tmp_path / 'manifest.yaml')
    assert not (tmp_path / 'manifest.yaml').exists()


def test_budget_does_not_add_a_cent_to_exact_decimal_amounts():
    plan = {'sprints': {'N21': {'full_runs': 1}}, 'regression_runs': 0, 'safety_margin': 0}
    assert manifest.compute_budget_cap(0.07, plan) == 0.07
    assert manifest.compute_budget_cap(0.070001, plan) == 0.08


def baseline_fixture():
    return {
        "reliability": {"N_tasks": 45, "pass_1": .5, "pass_k": .25,
                        "pass_1_wilson_ci": [.4, .6], "pass_k_bootstrap_ci": [.1, .4]},
        "economics": {"full_run_cost_usd": 2.2645258, "agent_cost_total_usd": 1.1,
                      "cost_per_solved_task_usd": .012345, "latency_per_solved_task_sec": 4.56789,
                      "p50_latency_sec": 3.456, "p95_latency_sec": 8.765,
                      "eval_overhead_usd": 1.1645258},
    }


def test_build_manifest_uses_actual_snapshots_hashes_environment_and_rounding(monkeypatch):
    monkeypatch.setattr(manifest, 'harness_commit_sha', lambda: {'sha': 'c'*40, 'source': 'git', 'dirty': False})
    baseline = baseline_fixture()
    original = copy.deepcopy(baseline)
    m = manifest.build_manifest('NguyenGiaNam', baseline, [], 4, 4,
                                frozen_at='2026-12-04T16:00:00+07:00')
    assert manifest.validate_manifest(m) == []
    assert 'latest' not in m['models']['target_model']
    assert 'latest' not in m['models']['user_simulator']
    assert m['benchmark']['total_tasks'] == 50 and m['benchmark']['evaluated_tasks'] == 45
    assert m['harness']['system_prompt_sha256'] == manifest.sha256_file(ROOT/'agent_harness/prompts/system_prompt_team.md')
    assert m['environment']['requirements_lock_sha256'] == manifest.sha256_file(ROOT/'requirements.lock')
    assert m['environment']['packages']['numpy'] == '2.4.3'
    assert m['protocol']['hard_budget_cap_usd_n21_n23'] == 25.48
    assert m['baseline_metrics']['cost_per_solved_task_usd'] == .0123
    assert m['baseline_metrics']['latency_per_solved_task_sec'] == 4.57
    assert baseline == original


def test_build_manifest_refuses_wrong_lockfile(monkeypatch):
    monkeypatch.setattr(manifest, 'check_lockfile', lambda path: {'ok': False, 'mismatches': ['wrong version']})
    with pytest.raises(ValueError, match='lockfile'):
        manifest.build_manifest('NguyenGiaNam', baseline_fixture(), [], 4, 4)


def test_build_manifest_refuses_tampered_benchmark(tmp_path, monkeypatch):
    bench = tmp_path / 'bench'
    shutil.copytree(ROOT/'benchmarks/tau2_bench_lite', bench)
    (bench/'policy.md').write_text('tampered')
    monkeypatch.setattr(manifest, 'BENCH_DIR', bench)
    with pytest.raises(ValueError, match='benchmark'):
        manifest.build_manifest('NguyenGiaNam', baseline_fixture(), [], 4, 4)


def test_build_manifest_refuses_tampered_original_slice(tmp_path, monkeypatch):
    slices = tmp_path / 'slices'
    shutil.copytree(ROOT/'slices', slices)
    path = slices/'retail_dev_task_ids.json'
    data = json.loads(path.read_text())
    data['task_ids'].pop()
    path.write_text(json.dumps(data))
    monkeypatch.setattr(manifest, 'SLICES', slices)
    with pytest.raises(ValueError, match='checksum'):
        manifest.build_manifest('NguyenGiaNam', baseline_fixture(), [], 4, 4)
