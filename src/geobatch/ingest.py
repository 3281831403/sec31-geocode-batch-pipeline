"""Intake for the 批量地理编码 pipeline.

Contract
--------
``SCHEMA``
    Record fields, in order: ('batch', 'source', 'precision', 'latency', 'matched', 'candidates').
``FACETS``
    The queryable families: ('source', 'precision', 'latb', 'matchb', 'yieldb').
``normalize_record(raw, meter=None) -> dict``
    Copy one raw record field by field, trimming text where it is text.
``normalize_request(raw, meter=None) -> dict``
    Copy one raw probe keeping the four names the rest of the run expects.
``ingest_batch(rows, meter=None, seen=None)`` / ``request_batch(requests, meter=None)``
    Split one batch into parsed items and refused ones.

Cost model
----------
A field costs one ``ingest_ops`` unit and a kept record one more.
"""

from __future__ import annotations

import string

SCHEMA = ('batch', 'source', 'precision', 'latency', 'matched', 'candidates')
FACETS = ('source', 'precision', 'latb', 'matchb', 'yieldb')
MAX_WANT = 6
MAX_ID = 18
ID_FIELD = 'batch'

RULES = {
    'batch': ('token', 18),
    'source': ('word', 12),
    'precision': ('code', ('rooftop', 'street', 'locality', 'region')),
    'latency': ('int', 1, 4000),
    'matched': ('int', 0, 900),
    'candidates': ('int', 1, 40),
}
FACET_CODES = {'latb': ('a0', 'a1', 'a2', 'a3'), 'matchb': ('b0', 'b1', 'b2', 'b3'), 'yieldb': ('c0', 'c1', 'c2', 'c3')}

_TOKEN = frozenset(string.ascii_letters + string.digits + "_-")
_WORD = frozenset(string.ascii_lowercase + string.digits + "_-")


class Rejected(ValueError):
    """Raised when a raw record or probe cannot be folded into its canonical form."""


def bump(meter, key, n=1):
    """Add ``n`` to ``meter[key]`` when a meter is supplied."""
    if meter is not None:
        meter[key] = meter.get(key, 0) + n


def _read(name, value):
    """Read one raw value through the rule published for its field."""
    return value


DEFAULTS = {'batch': '', 'source': '', 'precision': '', 'latency': 0, 'matched': 0, 'candidates': 0}


def normalize_record(raw, meter=None):
    """Copy one raw record field by field, trimming text where it is text."""
    if not isinstance(raw, dict):
        bump(meter, "ingest_ops", len(SCHEMA))
        raise Rejected("not-a-mapping")
    out = {}
    for name in SCHEMA:
        bump(meter, "ingest_ops")
        value = raw.get(name, DEFAULTS[name])
        if isinstance(value, str):
            value = value.strip().lower()
        out[name] = value
    return out


def normalize_request(raw, meter=None):
    """Copy one raw probe field by field."""
    if not isinstance(raw, dict):
        raise Rejected("not-a-mapping")
    return {name: raw.get(name) for name in ("rid", "facet", "key", "want")}


def _split(items, fold, charge, identity, seen=None):
    accepted = []
    rejected = []
    for position, raw in enumerate(items):
        try:
            item = fold(raw)
        except Rejected as exc:
            rejected.append({"index": position, "reason": str(exc)})
            continue
        charge()
        accepted.append(item)
    return {"accepted": accepted, "rejected": rejected}


def ingest_batch(rows, meter=None, seen=None):
    """Canonicalise a batch of records, dropping bad ones."""
    return _split(list(rows), lambda raw: normalize_record(raw, meter),
                  lambda: bump(meter, "ingest_ops"), ID_FIELD, seen)


def request_batch(requests, meter=None):
    """Canonicalise a batch of probes, dropping bad ones."""
    return _split(list(requests), lambda raw: normalize_request(raw, meter),
                  lambda: None, "rid", None)
