# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
# MindIE is licensed under Mulan PSL v2.
# You can use this software according to the terms and conditions of the Mulan PSL v2.
# You may obtain a copy of Mulan PSL v2 at:
#         http://license.coscl.org.cn/MulanPSL2
# THIS SOFTWARE IS PROVIDED ON AN "AS IS" BASIS, WITHOUT WARRANTIES OF ANY KIND,
# EITHER EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO NON-INFRINGEMENT,
# MERCHANTABILITY OR FIT FOR A PARTICULAR PURPOSE.
# See the Mulan PSL v2 for more details.

"""One ShadowSched policy-development iteration: search, shadow-validate, recommend."""

from __future__ import annotations

from dataclasses import dataclass

from motor.coordinator.shadow_sched.fidelity import FidelityReport, check_fidelity
from motor.coordinator.shadow_sched.models import PolicyCandidate, SimRunResult, TraceRecord
from motor.coordinator.shadow_sched.search import default_candidates, search_policies
from motor.coordinator.shadow_sched.simulator import ClusterSimulator, SimulatorConfig


@dataclass(frozen=True)
class PolicyRecommendation:
    """Outcome of one continual policy-development iteration."""

    deployed: SimRunResult
    candidates: tuple[SimRunResult, ...]
    fidelity: FidelityReport
    recommended: SimRunResult | None
    accepted: bool
    reason: str

    def to_dict(self) -> dict:
        return {
            "deployed": self.deployed.to_dict(),
            "candidates": [item.to_dict() for item in self.candidates],
            "fidelity": self.fidelity.to_dict(),
            "recommended": None if self.recommended is None else self.recommended.to_dict(),
            "accepted": self.accepted,
            "reason": self.reason,
        }


def run_policy_iteration(
    records: list[TraceRecord],
    deployed_policy: PolicyCandidate,
    *,
    simulator_config: SimulatorConfig | None = None,
    candidates: list[PolicyCandidate] | None = None,
    top_k: int = 3,
    fidelity_threshold: float = 0.08,
    window_seconds: float = 300.0,
    min_mean_improvement: float = 0.0,
) -> PolicyRecommendation:
    """Search candidates offline, check deployed-policy fidelity, then recommend.

    A candidate is recommended only when:
    1. the deployed policy's simulated TTFT matches production within the MAPE gate;
    2. the candidate beats the deployed policy on the same simulated requests.
    """
    simulator = ClusterSimulator(simulator_config)
    deployed = simulator.replay(records, deployed_policy)
    fidelity = check_fidelity(
        records,
        deployed,
        threshold=fidelity_threshold,
        window_seconds=window_seconds,
    )
    searched = search_policies(
        records,
        simulator_config=simulator_config,
        candidates=candidates if candidates is not None else default_candidates(),
        top_k=top_k,
    )
    if not fidelity.passed:
        return PolicyRecommendation(
            deployed=deployed,
            candidates=tuple(searched),
            fidelity=fidelity,
            recommended=None,
            accepted=False,
            reason="fidelity_failed",
        )
    best = searched[0] if searched else None
    if best is None:
        return PolicyRecommendation(
            deployed=deployed,
            candidates=(),
            fidelity=fidelity,
            recommended=None,
            accepted=False,
            reason="no_candidate",
        )
    improved = best.mean_ttft_ms < deployed.mean_ttft_ms * (1.0 - min_mean_improvement)
    if not improved or best.policy.name == deployed_policy.name:
        return PolicyRecommendation(
            deployed=deployed,
            candidates=tuple(searched),
            fidelity=fidelity,
            recommended=None,
            accepted=False,
            reason="no_better_candidate",
        )
    return PolicyRecommendation(
        deployed=deployed,
        candidates=tuple(searched),
        fidelity=fidelity,
        recommended=best,
        accepted=True,
        reason="candidate_outperforms_deployed",
    )
