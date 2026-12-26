# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
# MindIE is licensed under Mulan PSL v2.
# You can use this software according to the terms and conditions of the Mulan PSL v2.
# You may obtain a copy of Mulan PSL v2 at:
#         http://license.coscl.org.cn/MulanPSL2
# THIS SOFTWARE IS PROVIDED ON AN "AS IS" BASIS, WITHOUT WARRANTIES OF ANY KIND,
# EITHER EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO NON-INFRINGEMENT,
# MERCHANTABILITY OR FIT FOR A PARTICULAR PURPOSE.
# See the Mulan PSL v2 for more details.

"""Data contracts for ShadowSched traces, policies, and simulation results."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


POLICY_LOAD_BALANCE = "load_balance"
POLICY_UNIFIED = "unified"
POLICY_LOAD_GATED = "load_gated"
KNOWN_POLICY_MODES = (POLICY_LOAD_BALANCE, POLICY_UNIFIED, POLICY_LOAD_GATED)


@dataclass(frozen=True)
class TraceRecord:
    """One anonymized production request used for offline replay and fidelity checks."""

    req_id: str
    arrival_ts: float
    prompt_tokens: int
    output_tokens: int = 0
    prefix_hashes: tuple[int, ...] = ()
    content_fingerprint: int = 0
    ttft_ms: float | None = None
    selected_instance_id: int | None = None
    selected_endpoint_id: int | None = None
    predicted_cached_tokens: int | None = None
    actual_cached_tokens: int | None = None

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["prefix_hashes"] = list(self.prefix_hashes)
        return payload

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> "TraceRecord":
        hashes = raw.get("prefix_hashes") or ()
        return cls(
            req_id=str(raw.get("req_id", "")),
            arrival_ts=float(raw.get("arrival_ts", 0.0) or 0.0),
            prompt_tokens=max(0, int(raw.get("prompt_tokens", 0) or 0)),
            output_tokens=max(0, int(raw.get("output_tokens", 0) or 0)),
            prefix_hashes=tuple(int(item) for item in hashes),
            content_fingerprint=int(raw.get("content_fingerprint", 0) or 0),
            ttft_ms=_optional_float(raw.get("ttft_ms")),
            selected_instance_id=_optional_int(raw.get("selected_instance_id")),
            selected_endpoint_id=_optional_int(raw.get("selected_endpoint_id")),
            predicted_cached_tokens=_optional_int(raw.get("predicted_cached_tokens")),
            actual_cached_tokens=_optional_int(raw.get("actual_cached_tokens")),
        )


@dataclass(frozen=True)
class PolicyCandidate:
    """One searchable scheduling policy and its hyperparameters."""

    name: str
    mode: str = POLICY_UNIFIED
    load_weight: float = 1.0
    overlap_credit: float = 1.0
    prefill_load_scale: float = 1.0
    load_gate_topn: int = 2
    hit_rate_threshold: float = 0.0
    overload_tokens: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> "PolicyCandidate":
        mode = str(raw.get("mode", POLICY_UNIFIED) or POLICY_UNIFIED)
        if mode not in KNOWN_POLICY_MODES:
            mode = POLICY_UNIFIED
        topn = int(raw.get("load_gate_topn", 2) or 2)
        return cls(
            name=str(raw.get("name", mode)),
            mode=mode,
            load_weight=float(raw.get("load_weight", 1.0) or 0.0),
            overlap_credit=float(raw.get("overlap_credit", 1.0) or 0.0),
            prefill_load_scale=float(raw.get("prefill_load_scale", 1.0) or 0.0),
            load_gate_topn=max(1, topn),
            hit_rate_threshold=float(raw.get("hit_rate_threshold", 0.0) or 0.0),
            overload_tokens=float(raw.get("overload_tokens", 0.0) or 0.0),
        )


@dataclass(frozen=True)
class SimRequestResult:
    """Per-request outcome of one simulated replay."""

    req_id: str
    arrival_ts: float
    ttft_ms: float
    endpoint_id: int
    matched_tokens: int
    wait_ms: float
    prompt_tokens: int


@dataclass
class SimRunResult:
    """Aggregate serving metrics for one policy replay."""

    policy: PolicyCandidate
    mean_ttft_ms: float
    p90_ttft_ms: float
    p99_ttft_ms: float
    mean_matched_tokens: float
    request_count: int
    requests: list[SimRequestResult] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "policy": self.policy.to_dict(),
            "mean_ttft_ms": self.mean_ttft_ms,
            "p90_ttft_ms": self.p90_ttft_ms,
            "p99_ttft_ms": self.p99_ttft_ms,
            "mean_matched_tokens": self.mean_matched_tokens,
            "request_count": self.request_count,
        }


def _optional_float(value: object) -> float | None:
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _optional_int(value: object) -> int | None:
    if value is None or value == "":
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None
