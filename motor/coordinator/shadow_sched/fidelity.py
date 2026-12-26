# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
# MindIE is licensed under Mulan PSL v2.
# You can use this software according to the terms and conditions of the Mulan PSL v2.
# You may obtain a copy of Mulan PSL v2 at:
#         http://license.coscl.org.cn/MulanPSL2
# THIS SOFTWARE IS PROVIDED ON AN "AS IS" BASIS, WITHOUT WARRANTIES OF ANY KIND,
# EITHER EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO NON-INFRINGEMENT,
# MERCHANTABILITY OR FIT FOR A PARTICULAR PURPOSE.
# See the Mulan PSL v2 for more details.

"""Fidelity checks that compare simulated TTFT of the deployed policy with production."""

from __future__ import annotations

from dataclasses import dataclass

from motor.coordinator.shadow_sched.models import SimRunResult, TraceRecord


@dataclass(frozen=True)
class FidelityReport:
    """Windowed MAPE of simulated versus production mean TTFT."""

    mape: float
    window_count: int
    compared_requests: int
    threshold: float
    passed: bool
    reason: str

    def to_dict(self) -> dict[str, float | int | bool | str]:
        return {
            "mape": self.mape,
            "window_count": self.window_count,
            "compared_requests": self.compared_requests,
            "threshold": self.threshold,
            "passed": self.passed,
            "reason": self.reason,
        }


def check_fidelity(
    records: list[TraceRecord],
    simulated: SimRunResult,
    *,
    threshold: float = 0.08,
    window_seconds: float = 300.0,
) -> FidelityReport:
    """Compare deployed-policy simulation with recorded production TTFT.

    The check uses mean TTFT inside fixed windows. A missing production TTFT
    skips that request. If no comparable request remains, fidelity fails closed
    so a candidate is not recommended from an uncalibrated simulator.
    """
    production = {record.req_id: record.ttft_ms for record in records if record.ttft_ms is not None}
    paired: list[tuple[float, float, float]] = []
    for item in simulated.requests:
        prod = production.get(item.req_id)
        if prod is None:
            continue
        paired.append((item.arrival_ts, item.ttft_ms, float(prod)))
    if not paired:
        return FidelityReport(
            mape=1.0,
            window_count=0,
            compared_requests=0,
            threshold=threshold,
            passed=False,
            reason="no_production_ttft",
        )

    window = max(1.0, float(window_seconds))
    buckets: dict[int, list[tuple[float, float]]] = {}
    origin = min(item[0] for item in paired)
    for arrival, sim_ttft, prod_ttft in paired:
        index = int((arrival - origin) // window)
        buckets.setdefault(index, []).append((sim_ttft, prod_ttft))

    errors: list[float] = []
    for samples in buckets.values():
        sim_mean = sum(item[0] for item in samples) / len(samples)
        prod_mean = sum(item[1] for item in samples) / len(samples)
        denom = max(abs(prod_mean), 1e-6)
        errors.append(abs(sim_mean - prod_mean) / denom)
    mape = sum(errors) / len(errors)
    passed = mape <= threshold
    return FidelityReport(
        mape=mape,
        window_count=len(errors),
        compared_requests=len(paired),
        threshold=threshold,
        passed=passed,
        reason="ok" if passed else "mape_above_threshold",
    )
