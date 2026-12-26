# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
# MindIE is licensed under Mulan PSL v2.
# You can use this software according to the terms and conditions of the Mulan PSL v2.
# You may obtain a copy of Mulan PSL v2 at:
#         http://license.coscl.org.cn/MulanPSL2
# THIS SOFTWARE IS PROVIDED ON AN "AS IS" BASIS, WITHOUT WARRANTIES OF ANY KIND,
# EITHER EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO NON-INFRINGEMENT,
# MERCHANTABILITY OR FIT FOR A PARTICULAR PURPOSE.
# See the Mulan PSL v2 for more details.

"""CPU cluster simulator that replays traces under candidate scheduling policies."""

from __future__ import annotations

from dataclasses import dataclass

from motor.coordinator.shadow_sched.cache import PrefixCache
from motor.coordinator.shadow_sched.models import (
    POLICY_LOAD_BALANCE,
    POLICY_LOAD_GATED,
    PolicyCandidate,
    SimRequestResult,
    SimRunResult,
    TraceRecord,
)


@dataclass(frozen=True)
class SimulatorConfig:
    """Cluster shape and execution-time model used by one replay."""

    endpoint_count: int = 4
    block_size: int = 128
    cache_blocks_per_endpoint: int = 4096
    prefill_tokens_per_sec: float = 2040.0
    decode_tokens_per_sec: float = 80.0
    schedule_overhead_ms: float = 1.0


@dataclass
class _EndpointState:
    endpoint_id: int
    cache: PrefixCache
    busy_until: float = 0.0
    active_tokens: float = 0.0
    finish_events: list[tuple[float, float]] | None = None

    def __post_init__(self) -> None:
        if self.finish_events is None:
            self.finish_events = []


class ClusterSimulator:
    """Replay a request trace on a simulated prefill cluster.

    Logical time follows recorded arrival timestamps. Each endpoint tracks live
    load, a local prefix cache, and a busy-until clock. TTFT is queue wait plus
    uncached prefill time. The simulator never sleeps on wall-clock time.
    """

    def __init__(self, config: SimulatorConfig | None = None) -> None:
        self.config = config or SimulatorConfig()

    def replay(self, records: list[TraceRecord], policy: PolicyCandidate) -> SimRunResult:
        endpoints = [
            _EndpointState(
                endpoint_id=index,
                cache=PrefixCache(self.config.cache_blocks_per_endpoint),
            )
            for index in range(max(1, self.config.endpoint_count))
        ]
        results: list[SimRequestResult] = []
        for record in records:
            self._release_finished(endpoints, record.arrival_ts)
            matched = [self._matched_tokens(endpoint, record) for endpoint in endpoints]
            chosen = self._select_endpoint(endpoints, matched, record, policy)
            result = self._dispatch(chosen, record, matched[chosen.endpoint_id])
            results.append(result)
        return _summarize(policy, results)

    def _release_finished(self, endpoints: list[_EndpointState], now: float) -> None:
        for endpoint in endpoints:
            remaining: list[tuple[float, float]] = []
            for finish_ts, tokens in endpoint.finish_events or []:
                if finish_ts <= now:
                    endpoint.active_tokens = max(0.0, endpoint.active_tokens - tokens)
                else:
                    remaining.append((finish_ts, tokens))
            endpoint.finish_events = remaining

    def _matched_tokens(self, endpoint: _EndpointState, record: TraceRecord) -> int:
        blocks = endpoint.cache.match_blocks(record.prefix_hashes, record.content_fingerprint)
        if record.prefix_hashes:
            return min(record.prompt_tokens, blocks * self.config.block_size)
        if blocks > 0:
            return record.prompt_tokens
        return 0

    def _select_endpoint(
        self,
        endpoints: list[_EndpointState],
        matched: list[int],
        record: TraceRecord,
        policy: PolicyCandidate,
    ) -> _EndpointState:
        eligible = self._apply_overload_filter(endpoints, policy)
        if policy.mode == POLICY_LOAD_BALANCE or self._below_hit_threshold(matched, record, policy):
            return min(eligible, key=lambda item: (item.active_tokens, item.endpoint_id))
        if policy.mode == POLICY_LOAD_GATED:
            topn = max(1, policy.load_gate_topn)
            gated = sorted(eligible, key=lambda item: (item.active_tokens, item.endpoint_id))[:topn]
            return max(gated, key=lambda item: (matched[item.endpoint_id], -item.active_tokens, -item.endpoint_id))
        return min(
            eligible,
            key=lambda item: (
                self._unified_score(item, matched[item.endpoint_id], record, policy),
                item.endpoint_id,
            ),
        )

    def _apply_overload_filter(
        self,
        endpoints: list[_EndpointState],
        policy: PolicyCandidate,
    ) -> list[_EndpointState]:
        if policy.overload_tokens <= 0:
            return endpoints
        kept = [item for item in endpoints if item.active_tokens <= policy.overload_tokens]
        return kept or endpoints

    def _below_hit_threshold(
        self,
        matched: list[int],
        record: TraceRecord,
        policy: PolicyCandidate,
    ) -> bool:
        if policy.hit_rate_threshold <= 0 or record.prompt_tokens <= 0:
            return False
        best = max(matched) if matched else 0
        return (best / float(record.prompt_tokens)) <= policy.hit_rate_threshold

    def _unified_score(
        self,
        endpoint: _EndpointState,
        matched_tokens: int,
        record: TraceRecord,
        policy: PolicyCandidate,
    ) -> float:
        prefill_cost = max(0.0, record.prompt_tokens - policy.overlap_credit * matched_tokens)
        return policy.prefill_load_scale * prefill_cost + policy.load_weight * endpoint.active_tokens

    def _dispatch(self, endpoint: _EndpointState, record: TraceRecord, matched_tokens: int) -> SimRequestResult:
        start = max(record.arrival_ts, endpoint.busy_until)
        wait_s = max(0.0, start - record.arrival_ts)
        uncached = max(0, record.prompt_tokens - matched_tokens)
        prefill_s = uncached / max(self.config.prefill_tokens_per_sec, 1e-6)
        decode_s = record.output_tokens / max(self.config.decode_tokens_per_sec, 1e-6)
        ttft_ms = (wait_s + prefill_s) * 1000.0 + self.config.schedule_overhead_ms
        finish_ts = start + prefill_s + decode_s
        charge = float(uncached if uncached > 0 else record.prompt_tokens)
        endpoint.active_tokens += charge
        endpoint.busy_until = finish_ts
        if endpoint.finish_events is not None:
            endpoint.finish_events.append((finish_ts, charge))
        endpoint.cache.insert(record.prefix_hashes, record.content_fingerprint)
        return SimRequestResult(
            req_id=record.req_id,
            arrival_ts=record.arrival_ts,
            ttft_ms=ttft_ms,
            endpoint_id=endpoint.endpoint_id,
            matched_tokens=matched_tokens,
            wait_ms=wait_s * 1000.0,
            prompt_tokens=record.prompt_tokens,
        )


def percentile(values: list[float], pct: float) -> float:
    """Return a nearest-rank percentile; empty input yields 0."""
    if not values:
        return 0.0
    ordered = sorted(values)
    if len(ordered) == 1:
        return ordered[0]
    rank = min(len(ordered) - 1, max(0, int(round((pct / 100.0) * (len(ordered) - 1)))))
    return ordered[rank]


def _summarize(policy: PolicyCandidate, results: list[SimRequestResult]) -> SimRunResult:
    ttfts = [item.ttft_ms for item in results]
    matched = [float(item.matched_tokens) for item in results]
    count = len(results)
    return SimRunResult(
        policy=policy,
        mean_ttft_ms=(sum(ttfts) / count) if count else 0.0,
        p90_ttft_ms=percentile(ttfts, 90.0),
        p99_ttft_ms=percentile(ttfts, 99.0),
        mean_matched_tokens=(sum(matched) / count) if count else 0.0,
        request_count=count,
        requests=results,
    )
