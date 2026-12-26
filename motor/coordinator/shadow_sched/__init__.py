# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
# MindIE is licensed under Mulan PSL v2.
# You can use this software according to the terms and conditions of the Mulan PSL v2.
# You may obtain a copy of Mulan PSL v2 at:
#         http://license.coscl.org.cn/MulanPSL2
# THIS SOFTWARE IS PROVIDED ON AN "AS IS" BASIS, WITHOUT WARRANTIES OF ANY KIND,
# EITHER EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO NON-INFRINGEMENT,
# MERCHANTABILITY OR FIT FOR A PARTICULAR PURPOSE.
# See the Mulan PSL v2 for more details.

"""Motor ShadowSched: continual scheduling-policy search with shadow simulation."""

from motor.coordinator.shadow_sched.controller import PolicyRecommendation, run_policy_iteration
from motor.coordinator.shadow_sched.fidelity import FidelityReport, check_fidelity
from motor.coordinator.shadow_sched.models import PolicyCandidate, SimRunResult, TraceRecord
from motor.coordinator.shadow_sched.search import default_candidates, search_policies
from motor.coordinator.shadow_sched.simulator import ClusterSimulator, SimulatorConfig
from motor.coordinator.shadow_sched.trace import load_trace, write_trace

__all__ = [
    "ClusterSimulator",
    "FidelityReport",
    "PolicyCandidate",
    "PolicyRecommendation",
    "SimRunResult",
    "SimulatorConfig",
    "TraceRecord",
    "check_fidelity",
    "default_candidates",
    "load_trace",
    "run_policy_iteration",
    "search_policies",
    "write_trace",
]
