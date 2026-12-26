# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
# MindIE is licensed under Mulan PSL v2.
# You can use this software according to the terms and conditions of the Mulan PSL v2.
# You may obtain a copy of Mulan PSL v2 at:
#         http://license.coscl.org.cn/MulanPSL2
# THIS SOFTWARE IS PROVIDED ON AN "AS IS" BASIS, WITHOUT WARRANTIES OF ANY KIND,
# EITHER EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO NON-INFRINGEMENT,
# MERCHANTABILITY OR FIT FOR A PARTICULAR PURPOSE.
# See the Mulan PSL v2 for more details.

"""Offline policy and hyperparameter search over recorded traces."""

from __future__ import annotations

from motor.coordinator.shadow_sched.models import (
    POLICY_LOAD_BALANCE,
    POLICY_LOAD_GATED,
    POLICY_UNIFIED,
    PolicyCandidate,
    SimRunResult,
    TraceRecord,
)
from motor.coordinator.shadow_sched.simulator import ClusterSimulator, SimulatorConfig


def default_candidates() -> list[PolicyCandidate]:
    """Return the built-in search space over Motor's existing affinity knobs."""
    candidates = [
        PolicyCandidate(name="load_balance", mode=POLICY_LOAD_BALANCE),
        PolicyCandidate(name="unified_default", mode=POLICY_UNIFIED, load_weight=1.0),
        PolicyCandidate(name="unified_affinity_heavy", mode=POLICY_UNIFIED, load_weight=0.25),
        PolicyCandidate(name="unified_load_heavy", mode=POLICY_UNIFIED, load_weight=4.0),
        PolicyCandidate(name="unified_affinity_only", mode=POLICY_UNIFIED, load_weight=0.0),
        PolicyCandidate(
            name="unified_overload_filter",
            mode=POLICY_UNIFIED,
            load_weight=1.0,
            overload_tokens=4096.0,
        ),
        PolicyCandidate(name="load_gated_top2", mode=POLICY_LOAD_GATED, load_gate_topn=2),
        PolicyCandidate(name="load_gated_top4", mode=POLICY_LOAD_GATED, load_gate_topn=4),
        PolicyCandidate(
            name="unified_hit_gate",
            mode=POLICY_UNIFIED,
            load_weight=1.0,
            hit_rate_threshold=0.3,
        ),
    ]
    return candidates


def search_policies(
    records: list[TraceRecord],
    *,
    simulator_config: SimulatorConfig | None = None,
    candidates: list[PolicyCandidate] | None = None,
    top_k: int = 3,
) -> list[SimRunResult]:
    """Replay every candidate and return the best ``top_k`` by mean TTFT, then P90."""
    simulator = ClusterSimulator(simulator_config)
    pool = candidates if candidates is not None else default_candidates()
    ranked = [simulator.replay(records, candidate) for candidate in pool]
    ranked.sort(key=lambda item: (item.mean_ttft_ms, item.p90_ttft_ms, item.policy.name))
    return ranked[: max(1, top_k)]
