"""Probe answering: turn canonical probes into counted answers.

Contract
--------
``answer(index, cache, request, meter=None) -> {"rid": str, "total": int,
"head": [str, ...]}``
    ``total`` is the number of kept records sharing that family value and
    ``head`` the first ``want`` identifiers in the published order.
``answer_all(index, cache, requests, meter=None) -> [answer, ...]``
    One answer per probe, in input order.

Cost model
----------
One ``query_ops`` unit per kept record looked at.
"""

from __future__ import annotations

from .index import rank_of
from .ingest import ID_FIELD, bump


def answer(index, cache, request, meter=None):
    """Answer one probe by walking the kept records."""
    kind = request.get("facet")
    value = request.get("key")
    want = request.get("want")
    total = 0
    heads = []
    for record in getattr(index, "records", []):
        bump(meter, "query_ops")
        if record.get(kind) == value:
            total += 1
            heads.append((rank_of(record), record[ID_FIELD]))
    heads.sort()
    return {"rid": request.get("rid"), "total": total,
            "head": [rid for _rank, rid in heads][:int(want or 0)]}


def answer_all(index, cache, requests, meter=None):
    """Answer every probe in input order."""
    return [answer(index, cache, request, meter) for request in requests]
