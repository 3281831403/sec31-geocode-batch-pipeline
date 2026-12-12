"""Store in front of the counters.

Contract
--------
``Cache(index, capacity=DEFAULT_CAPACITY)``
    Store bound to one index, keeping the entries it was told to keep.
``lookup(kind, value, meter=None) -> {"n": int, "top": [str, ...]} | None``
    One ``query_ops`` unit per call plus ``cache_hits`` / ``cache_misses``.
``store(kind, value, stat, meter=None) -> None``
    Stores ``stat`` under its value.
``peek(kind, value) -> dict | None``
    Reads without touching the metrics.
``clear() -> None``
``entries() -> [(kind, value, n, [rid, ...]), ...]``
    Live entries.
``dump() -> bytes``
    Encoding of :meth:`entries`.
"""

from __future__ import annotations

import json

from .ingest import bump

DEFAULT_CAPACITY = 32
HEADER = b"GBC1"


class Cache:
    """Store of per-key counters."""

    def __init__(self, index, capacity=DEFAULT_CAPACITY):
        self._index = index
        self._capacity = max(1, int(capacity))
        self._items = {}

    def lookup(self, kind, value, meter=None):
        bump(meter, "query_ops")
        slot = self._items.get(value)
        if slot is None:
            bump(meter, "cache_misses")
            return None
        bump(meter, "cache_hits")
        return slot["stat"]

    def store(self, kind, value, stat, meter=None):
        self._items[value] = {"kind": kind, "stat": stat}

    def peek(self, kind, value):
        slot = self._items.get(value)
        return None if slot is None else slot["stat"]

    def clear(self):
        self._items.clear()

    def entries(self):
        return [(slot["kind"], value, slot["stat"]["n"], slot["stat"]["top"])
                for value, slot in self._items.items()]

    def dump(self, meter=None):
        payload = [[kind, value, n, list(top)]
                   for kind, value, n, top in self.entries()]
        return HEADER + json.dumps(payload, ensure_ascii=False,
                                   separators=(",", ":")).encode("utf-8")
