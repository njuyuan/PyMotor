# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
# MindIE is licensed under Mulan PSL v2.
# You can use this software according to the terms and conditions of the Mulan PSL v2.
# You may obtain a copy of Mulan PSL v2 at:
#         http://license.coscl.org.cn/MulanPSL2
# THIS SOFTWARE IS PROVIDED ON AN "AS IS" BASIS, WITHOUT WARRANTIES OF ANY KIND,
# EITHER EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO NON-INFRINGEMENT,
# MERCHANTABILITY OR FIT FOR A PARTICULAR PURPOSE.
# See the Mulan PSL v2 for more details.

"""Best-effort production trace recorder for ShadowSched."""

from __future__ import annotations

import threading
from typing import Any

from motor.common.logger import get_logger
from motor.coordinator.models.request import ReqState, RequestInfo
from motor.coordinator.shadow_sched.models import TraceRecord
from motor.coordinator.shadow_sched.trace import (
    append_trace_record,
    content_fingerprint,
    prefix_hashes_from_tokens,
)

logger = get_logger(__name__)

_WRITE_LOCK = threading.Lock()


def record_completed_request(router: Any) -> None:
    """Append one anonymized request record when ShadowSched tracing is enabled.

    Failures stay on the observation path: a write error never changes routing
    or the client response.
    """
    config = getattr(router, "config", None)
    shadow_cfg = getattr(config, "shadow_sched_config", None)
    if shadow_cfg is None or getattr(shadow_cfg, "enable", False) is not True:
        return
    req_info = getattr(router, "req_info", None)
    if not isinstance(req_info, RequestInfo):
        return
    try:
        block_size = getattr(shadow_cfg, "block_size", 128)
        if isinstance(block_size, bool) or not isinstance(block_size, int) or block_size <= 0:
            block_size = 128
        record = build_trace_record(router, req_info, block_size)
        path = getattr(shadow_cfg, "trace_path", "")
        if not isinstance(path, str) or not path:
            return
        with _WRITE_LOCK:
            append_trace_record(path, record)
    except Exception as exc:  # pragma: no cover - observation must not break serving
        logger.warning("shadow_sched trace record failed req_id=%s: %s", getattr(req_info, "req_id", ""), exc)


def build_trace_record(router: Any, req_info: RequestInfo, block_size: int) -> TraceRecord:
    """Build an anonymized trace row from a finished request."""
    arrive = float(req_info.status.get(ReqState.ARRIVE, 0.0) or 0.0)
    first = req_info.status.get(ReqState.FIRST_TOKEN_FINISH)
    ttft_ms = None
    if isinstance(first, (int, float)) and arrive > 0:
        ttft_ms = max(0.0, (float(first) - arrive) * 1000.0)
    token_ids = req_info.token_ids if isinstance(req_info.token_ids, list) else None
    if not token_ids and isinstance(getattr(req_info, "prompt_token_ids", None), list):
        token_ids = req_info.prompt_token_ids
    prompt_tokens = len(token_ids) if token_ids else 0
    hashes = prefix_hashes_from_tokens(token_ids, block_size)
    fingerprint = 0 if hashes else content_fingerprint(getattr(req_info, "req_data", None))
    resource = getattr(router, "_last_scheduled_resource", None) or getattr(router, "_forward_resource", None)
    instance = getattr(resource, "instance", None)
    endpoint = getattr(resource, "endpoint", None)
    predicted = None
    debug = getattr(req_info, "kv_affinity_debug", None)
    if isinstance(debug, dict) and instance is not None and endpoint is not None:
        rec = debug.get((instance.id, endpoint.id))
        if isinstance(rec, (tuple, list)) and rec:
            predicted = int((rec[4] if len(rec) > 4 else rec[0]) or 0)
    actual = _actual_cached_tokens(req_info)
    output_tokens = _output_tokens(req_info)
    return TraceRecord(
        req_id=str(req_info.req_id),
        arrival_ts=arrive,
        prompt_tokens=prompt_tokens,
        output_tokens=output_tokens,
        prefix_hashes=hashes,
        content_fingerprint=fingerprint,
        ttft_ms=ttft_ms,
        selected_instance_id=getattr(instance, "id", None),
        selected_endpoint_id=getattr(endpoint, "id", None),
        predicted_cached_tokens=predicted,
        actual_cached_tokens=actual,
    )


def _actual_cached_tokens(req_info: RequestInfo) -> int | None:
    details = getattr(req_info, "prompt_tokens_details", None)
    if isinstance(details, dict) and "cached_tokens" in details:
        try:
            return int(details.get("cached_tokens"))
        except (TypeError, ValueError):
            return None
    return None


def _output_tokens(req_info: RequestInfo) -> int:
    trace_obj = getattr(req_info, "trace_obj", None)
    count = getattr(trace_obj, "count_token", None)
    if isinstance(count, int) and count > 0:
        return count
    return 0
