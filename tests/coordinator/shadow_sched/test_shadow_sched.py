# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
# MindIE is licensed under Mulan PSL v2.
# You can use this software according to the terms and conditions of the Mulan PSL v2.
# You may obtain a copy of Mulan PSL v2 at:
#         http://license.coscl.org.cn/MulanPSL2
# THIS SOFTWARE IS PROVIDED ON AN "AS IS" BASIS, WITHOUT WARRANTIES OF ANY KIND,
# EITHER EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO NON-INFRINGEMENT,
# MERCHANTABILITY OR FIT FOR A PARTICULAR PURPOSE.
# See the Mulan PSL v2 for more details.

"""ShadowSched trace, simulator, search, fidelity, and recorder behavior."""

from types import SimpleNamespace
from unittest.mock import MagicMock

from motor.config.coordinator import CoordinatorConfig, ShadowSchedConfig
from motor.coordinator.models.request import ReqState, RequestInfo
from motor.coordinator.shadow_sched.__main__ import main
from motor.coordinator.shadow_sched.cache import PrefixCache
from motor.coordinator.shadow_sched.controller import run_policy_iteration
from motor.coordinator.shadow_sched.fidelity import check_fidelity
from motor.coordinator.shadow_sched.models import POLICY_UNIFIED, PolicyCandidate, TraceRecord
from motor.coordinator.shadow_sched.recorder import build_trace_record, record_completed_request
from motor.coordinator.shadow_sched.search import search_policies
from motor.coordinator.shadow_sched.simulator import ClusterSimulator, SimulatorConfig
from motor.coordinator.shadow_sched.trace import load_trace, prefix_hashes_from_tokens, write_trace
from motor.coordinator.shadow_sched.workload import attach_production_ttft, build_reuse_burst_trace


def test_prefix_cache_matches_contiguous_blocks_and_evicts_lru():
    cache = PrefixCache(capacity_blocks=3)
    cache.insert((1, 2, 3))
    assert cache.match_blocks((1, 2, 9)) == 2
    cache.insert((4, 5, 6))
    assert cache.match_blocks((1, 2, 3)) == 0
    assert cache.match_blocks((4, 5, 6)) == 3


def test_trace_roundtrip_keeps_hashes_without_raw_prompt(tmp_path):
    hashes = prefix_hashes_from_tokens([1, 2, 3, 4, 5], block_size=2)
    assert len(hashes) == 2
    record = TraceRecord(req_id="r1", arrival_ts=1.5, prompt_tokens=5, prefix_hashes=hashes, ttft_ms=12.0)
    path = tmp_path / "trace.jsonl"
    write_trace(path, [record])
    loaded = load_trace(path)
    assert loaded[0].prefix_hashes == hashes
    payload = path.read_text(encoding="utf-8")
    assert '"prompt":' not in payload
    assert '"messages":' not in payload


def test_search_prefers_load_aware_policy_on_reuse_burst():
    records = build_reuse_burst_trace()
    config = SimulatorConfig(
        endpoint_count=4, block_size=4, cache_blocks_per_endpoint=256, prefill_tokens_per_sec=200.0
    )
    deployed = PolicyCandidate(name="unified_affinity_only", mode=POLICY_UNIFIED, load_weight=0.0)
    affinity_only = ClusterSimulator(config).replay(records, deployed)
    ranked = search_policies(records, simulator_config=config, top_k=1)
    assert ranked[0].mean_ttft_ms < affinity_only.mean_ttft_ms
    assert ranked[0].policy.load_weight != 0.0 or ranked[0].policy.mode != POLICY_UNIFIED


def test_iteration_recommends_only_when_fidelity_passes():
    records = build_reuse_burst_trace()
    config = SimulatorConfig(
        endpoint_count=4, block_size=4, cache_blocks_per_endpoint=256, prefill_tokens_per_sec=200.0
    )
    deployed = PolicyCandidate(name="unified_affinity_only", mode=POLICY_UNIFIED, load_weight=0.0)
    simulated = ClusterSimulator(config).replay(records, deployed)
    labeled = attach_production_ttft(records, {item.req_id: item.ttft_ms for item in simulated.requests})
    accepted = run_policy_iteration(
        labeled,
        deployed,
        simulator_config=config,
        fidelity_threshold=0.08,
        window_seconds=0.05,
    )
    assert accepted.accepted is True
    assert accepted.recommended is not None
    assert accepted.recommended.mean_ttft_ms < accepted.deployed.mean_ttft_ms

    drifted = attach_production_ttft(records, {item.req_id: item.ttft_ms * 4 for item in simulated.requests})
    rejected = run_policy_iteration(
        drifted,
        deployed,
        simulator_config=config,
        fidelity_threshold=0.08,
        window_seconds=0.05,
    )
    assert rejected.accepted is False
    assert rejected.reason == "fidelity_failed"
    assert check_fidelity(drifted, simulated, threshold=0.08, window_seconds=0.05).passed is False


def test_recorder_writes_anonymized_trace_only_when_enabled(tmp_path):
    req = RequestInfo(req_id="req-1", req_data={"prompt": "secret"}, req_len=6, api="v1/completions")
    req.token_ids = [11, 12, 13, 14]
    req.update_state(ReqState.FIRST_TOKEN_FINISH)
    path = tmp_path / "shadow.jsonl"
    disabled = SimpleNamespace(
        config=CoordinatorConfig(),
        req_info=req,
        _last_scheduled_resource=None,
        _forward_resource=None,
    )
    record_completed_request(disabled)
    assert not path.exists()

    mocked = SimpleNamespace(config=MagicMock(), req_info=req, _last_scheduled_resource=None, _forward_resource=None)
    record_completed_request(mocked)
    assert not path.exists()

    enabled_cfg = CoordinatorConfig()
    enabled_cfg.shadow_sched_config = ShadowSchedConfig(enable=True, trace_path=str(path), block_size=2)
    resource = SimpleNamespace(instance=SimpleNamespace(id=7), endpoint=SimpleNamespace(id=3))
    enabled = SimpleNamespace(
        config=enabled_cfg,
        req_info=req,
        _last_scheduled_resource=resource,
        _forward_resource=None,
    )
    record_completed_request(enabled)
    loaded = load_trace(path)
    assert loaded[0].req_id == "req-1"
    assert loaded[0].selected_instance_id == 7
    assert loaded[0].prefix_hashes == prefix_hashes_from_tokens([11, 12, 13, 14], 2)
    assert "secret" not in path.read_text(encoding="utf-8")
    built = build_trace_record(enabled, req, 2)
    assert built.ttft_ms is not None and built.ttft_ms >= 0


def test_verify_cli_accepts_synthetic_reuse_burst():
    assert main(["verify"]) == 0
