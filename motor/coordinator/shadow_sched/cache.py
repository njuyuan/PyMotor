# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
# MindIE is licensed under Mulan PSL v2.
# You can use this software according to the terms and conditions of the Mulan PSL v2.
# You may obtain a copy of Mulan PSL v2 at:
#         http://license.coscl.org.cn/MulanPSL2
# THIS SOFTWARE IS PROVIDED ON AN "AS IS" BASIS, WITHOUT WARRANTIES OF ANY KIND,
# EITHER EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO NON-INFRINGEMENT,
# MERCHANTABILITY OR FIT FOR A PARTICULAR PURPOSE.
# See the Mulan PSL v2 for more details.

"""Per-endpoint prefix cache used by the ShadowSched cluster simulator."""

from __future__ import annotations

from collections import OrderedDict


class PrefixCache:
    """LRU prefix cache keyed by block-hash sequences.

    Matching follows contiguous prefix reuse: the first missing block stops the
    walk. Capacity is counted in stored blocks; inserting a sequence evicts the
    least-recently used sequences until the new blocks fit.
    """

    def __init__(self, capacity_blocks: int) -> None:
        self._capacity = max(1, int(capacity_blocks))
        self._sequences: OrderedDict[tuple[int, ...], int] = OrderedDict()
        self._used_blocks = 0

    @property
    def used_blocks(self) -> int:
        return self._used_blocks

    def match_blocks(self, prefix_hashes: tuple[int, ...], content_fingerprint: int = 0) -> int:
        """Return the longest contiguous cached prefix length in blocks."""
        if prefix_hashes:
            best = 0
            best_key: tuple[int, ...] | None = None
            for cached in self._sequences:
                depth = _common_prefix_len(prefix_hashes, cached)
                if depth > best:
                    best = depth
                    best_key = cached
                if best == len(prefix_hashes):
                    break
            if best_key is not None:
                self._sequences.move_to_end(best_key)
            return best
        if content_fingerprint:
            key = (content_fingerprint,)
            if key in self._sequences:
                self._sequences.move_to_end(key)
                return 1
        return 0

    def insert(self, prefix_hashes: tuple[int, ...], content_fingerprint: int = 0) -> None:
        """Cache a completed prefill prefix and evict LRU sequences if needed."""
        key = prefix_hashes if prefix_hashes else ((content_fingerprint,) if content_fingerprint else ())
        if not key:
            return
        if key in self._sequences:
            self._sequences.move_to_end(key)
            return
        needed = len(key)
        if needed > self._capacity:
            key = key[: self._capacity]
            needed = len(key)
        while self._sequences and self._used_blocks + needed > self._capacity:
            _evicted, evicted_len = self._sequences.popitem(last=False)
            self._used_blocks -= evicted_len
        self._sequences[key] = needed
        self._used_blocks += needed


def _common_prefix_len(left: tuple[int, ...], right: tuple[int, ...]) -> int:
    limit = min(len(left), len(right))
    index = 0
    while index < limit and left[index] == right[index]:
        index += 1
    return index
