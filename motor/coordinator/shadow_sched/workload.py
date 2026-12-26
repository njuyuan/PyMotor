# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
# MindIE is licensed under Mulan PSL v2.
# You can use this software according to the terms and conditions of the Mulan PSL v2.
# You may obtain a copy of Mulan PSL v2 at:
#         http://license.coscl.org.cn/MulanPSL2
# THIS SOFTWARE IS PROVIDED ON AN "AS IS" BASIS, WITHOUT WARRANTIES OF ANY KIND,
# EITHER EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO NON-INFRINGEMENT,
# MERCHANTABILITY OR FIT FOR A PARTICULAR PURPOSE.
# See the Mulan PSL v2 for more details.

"""Synthetic traces used to verify ShadowSched search and fidelity."""

from __future__ import annotations

from motor.coordinator.shadow_sched.models import TraceRecord
from motor.coordinator.shadow_sched.trace import hash_block


def build_reuse_burst_trace(
    *,
    request_count: int = 48,
    block_size: int = 4,
    prefix_blocks: int = 8,
    unique_tail_blocks: int = 2,
    interval_s: float = 0.01,
    output_tokens: int = 8,
) -> list[TraceRecord]:
    """Build a high-reuse burst: a few hot prefixes arrive faster than one endpoint can serve."""
    records: list[TraceRecord] = []
    hot_prefixes = []
    for prefix_id in range(2):
        tokens = [prefix_id + 1] * (prefix_blocks * block_size)
        hot_prefixes.append(
            tuple(hash_block(tokens[start : start + block_size]) for start in range(0, len(tokens), block_size))
        )
    for index in range(request_count):
        prefix = hot_prefixes[index % len(hot_prefixes)]
        tail_tokens = [
            1000 + index * unique_tail_blocks * block_size + offset for offset in range(unique_tail_blocks * block_size)
        ]
        tail = tuple(
            hash_block(tail_tokens[start : start + block_size]) for start in range(0, len(tail_tokens), block_size)
        )
        hashes = prefix + tail
        prompt_tokens = len(hashes) * block_size
        records.append(
            TraceRecord(
                req_id=f"syn-{index}",
                arrival_ts=index * interval_s,
                prompt_tokens=prompt_tokens,
                output_tokens=output_tokens,
                prefix_hashes=hashes,
            )
        )
    return records


def attach_production_ttft(records: list[TraceRecord], ttft_by_req: dict[str, float]) -> list[TraceRecord]:
    """Copy simulated TTFT onto traces so fidelity checks have a production baseline."""
    updated: list[TraceRecord] = []
    for record in records:
        updated.append(
            TraceRecord(
                req_id=record.req_id,
                arrival_ts=record.arrival_ts,
                prompt_tokens=record.prompt_tokens,
                output_tokens=record.output_tokens,
                prefix_hashes=record.prefix_hashes,
                content_fingerprint=record.content_fingerprint,
                ttft_ms=ttft_by_req.get(record.req_id),
                selected_instance_id=record.selected_instance_id,
                selected_endpoint_id=record.selected_endpoint_id,
                predicted_cached_tokens=record.predicted_cached_tokens,
                actual_cached_tokens=record.actual_cached_tokens,
            )
        )
    return updated
