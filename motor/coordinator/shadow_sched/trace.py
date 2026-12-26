# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
# MindIE is licensed under Mulan PSL v2.
# You can use this software according to the terms and conditions of the Mulan PSL v2.
# You may obtain a copy of Mulan PSL v2 at:
#         http://license.coscl.org.cn/MulanPSL2
# THIS SOFTWARE IS PROVIDED ON AN "AS IS" BASIS, WITHOUT WARRANTIES OF ANY KIND,
# EITHER EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO NON-INFRINGEMENT,
# MERCHANTABILITY OR FIT FOR A PARTICULAR PURPOSE.
# See the Mulan PSL v2 for more details.

"""Trace recording, anonymization, and JSONL persistence for ShadowSched."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Iterable

from motor.coordinator.shadow_sched.models import TraceRecord

_HASH_PERSON = b"motorshd"


def hash_block(token_ids: list[int]) -> int:
    """Return a stable 64-bit content hash for one token block."""
    digest = hashlib.blake2b(digest_size=8, person=_HASH_PERSON)
    for token_id in token_ids:
        digest.update(int(token_id).to_bytes(4, "little", signed=False))
    return int.from_bytes(digest.digest(), "little")


def prefix_hashes_from_tokens(token_ids: list[int] | None, block_size: int) -> tuple[int, ...]:
    """Hash complete blocks only, matching Conductor's whole-block prefix index."""
    if not token_ids or block_size <= 0:
        return ()
    hashes: list[int] = []
    limit = len(token_ids) - (len(token_ids) % block_size)
    for start in range(0, limit, block_size):
        hashes.append(hash_block(token_ids[start : start + block_size]))
    return tuple(hashes)


def content_fingerprint(req_data: dict[str, Any] | None) -> int:
    """Hash scheduling-relevant request content without storing the raw prompt."""
    if not isinstance(req_data, dict):
        return 0
    payload = {
        "prompt": req_data.get("prompt"),
        "messages": req_data.get("messages"),
        "input": req_data.get("input"),
    }
    encoded = json.dumps(payload, sort_keys=True, ensure_ascii=True, default=str).encode("utf-8")
    digest = hashlib.blake2b(encoded, digest_size=8, person=_HASH_PERSON)
    return int.from_bytes(digest.digest(), "little")


def write_trace(path: str | Path, records: Iterable[TraceRecord]) -> None:
    """Write records as JSON Lines."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("w", encoding="utf-8") as handle:
        for record in records:
            handle.write(json.dumps(record.to_dict(), ensure_ascii=True) + "\n")


def append_trace_record(path: str | Path, record: TraceRecord) -> None:
    """Append one record to a JSON Lines trace file."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record.to_dict(), ensure_ascii=True) + "\n")


def load_trace(path: str | Path) -> list[TraceRecord]:
    """Load a JSON Lines trace, skipping blank or malformed rows."""
    records: list[TraceRecord] = []
    with Path(path).open("r", encoding="utf-8") as handle:
        for line in handle:
            text = line.strip()
            if not text:
                continue
            try:
                raw = json.loads(text)
            except json.JSONDecodeError:
                continue
            if isinstance(raw, dict):
                records.append(TraceRecord.from_dict(raw))
    records.sort(key=lambda item: (item.arrival_ts, item.req_id))
    return records
