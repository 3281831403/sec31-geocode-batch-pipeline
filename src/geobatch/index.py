"""Counted cells, one per family and value.

Contract
--------
``KINDS``
    Ordered tuple of the queryable families the counters cover.
``BANDS``
    For each folded family the source field, the fold edges and the published
    codes.  One folded family is folded over two numeric fields.
``key_of(kind, record) -> str``
    The value one canonical record contributes to one family.
``RANK_FIELD`` / ``RANK_SIGN``
    The published order: 'matched' first, then the identifier.
``TOP``
    Number of leading identifiers a key keeps.
``Index.add(record, meter=None) -> None``
    Folds one canonical record into the counters.
``Index.examine(kind, value, meter=None) -> {"n": int, "top": [str, ...]}``
    ``{"n": 0, "top": []}`` for a key that was never seen.
``Index.entries() -> int`` / ``Index.keys() -> [(kind, value), ...]``
    Number of stored keys and the stored key list.
``Index.dump() -> bytes`` / ``Index.load(data) -> Index``
    Encoding of the counters together with the records they came from.
"""

from __future__ import annotations

import json

from .ingest import ID_FIELD, bump

KINDS = ('source', 'precision')
TOP = 6
HEADER = b"GBI1"

BANDS = {
    'latb': ('latency', (60, 400, 1600), ('a0', 'a1', 'a2', 'a3')),
    'matchb': ('matched', (120, 400, 700), ('b0', 'b1', 'b2', 'b3'))
}
CMP_KIND = 'yieldb'
CMP_MODE = 'mul'
CMP_FIELDS = ('matched', 'candidates')
CMP_EDGES = (1500, 6000, 18000)
CMP_CODES = ('c0', 'c1', 'c2', 'c3')

RANK_FIELD = 'matched'
RANK_SIGN = -1


def _band(value, edges, codes):
    for edge, code in zip(edges, codes):
        if value < edge:
            return code
    return codes[-1]


def key_of(kind, record):
    """Value a canonical record contributes to ``kind``."""
    rule = BANDS.get(kind)
    if rule is not None:
        source, edges, codes = rule
        return _band(int(record[source]), edges, codes)
    if kind == CMP_KIND:
        left = int(record[CMP_FIELDS[0]])
        right = int(record[CMP_FIELDS[1]])
        if CMP_MODE == "mul":
            value = left * right
        elif CMP_MODE == "diff":
            value = abs(left - right)
        else:
            value = left + right
        return _band(value, CMP_EDGES, CMP_CODES)
    return record[kind]


def rank_of(record):
    """Rank of one record: the identifier the row was filed under."""
    return (record[ID_FIELD],)


def _offer(head, record):
    """Keep the first ``TOP`` identifiers a key sees."""
    token = record[ID_FIELD]
    if token not in head and len(head) < TOP:
        head.append(token)


class Index:
    """Counters keyed by ``(family, value)``."""

    def __init__(self):
        self._stats = {}
        self.records = []
        self.version = 0

    def add(self, record, meter=None):
        self.records.append(record)
        bump(meter, "index_ops", 8)
        for kind in KINDS:
            bump(meter, "index_ops")
            value = key_of(kind, record)
            cell = self._stats.get((kind, value))
            if cell is None:
                cell = [0, []]
                self._stats[(kind, value)] = cell
            cell[0] += 1
            _offer(cell[1], record)
        self.version += 1

    def entries(self):
        return len(self._stats)

    def keys(self):
        return list(self._stats)

    def examine(self, kind, value, meter=None):
        cell = self._stats.get((kind, value))
        if cell is None:
            return {"n": 0, "top": []}
        return {"n": int(cell[0]), "top": list(cell[1])}

    def dump(self, meter=None):
        cells = [[kind, value, cell[0], list(cell[1])]
                 for (kind, value), cell in self._stats.items()]
        payload = {"records": self.records, "cells": cells}
        return HEADER + json.dumps(payload, ensure_ascii=False,
                                   separators=(",", ":")).encode("utf-8")

    @classmethod
    def load(cls, data):
        if not data.startswith(HEADER):
            raise ValueError("bad index header")
        payload = json.loads(data[len(HEADER):].decode("utf-8"))
        instance = cls()
        instance.records = list(payload.get("records", []))
        for kind, value, n, top in payload.get("cells", []):
            instance._stats[(kind, value)] = [int(n), list(top)]
        return instance
