"""Reporting: fold answers and counters into one summary mapping.

Contract
--------
``FIELDS``
    Every name a summary carries.
``COUNTER_MAP``
    Summary names filled straight from the pipeline counters.
``build(answers, truth=None, metrics=None) -> dict``
    The operational summary of the last answer pass.
"""

from __future__ import annotations

FIELDS = ('offered', 'admitted', 'dropped', 'dropped_by_reason', 'asks',
          'answered', 'refused', 'matched', 'match_share', 'intake_cost',
          'index_cost', 'ask_cost', 'reads', 'warm', 'cold', 'cells', 'digest',
          'bytes')

COUNTER_MAP = {'offered': 'rows_seen', 'admitted': 'accepted',
               'dropped': 'rejected', 'asks': 'requests_seen',
               'answered': 'answered', 'refused': 'refused',
               'intake_cost': 'ingest_ops', 'index_cost': 'index_ops',
               'ask_cost': 'query_ops', 'reads': 'index_reads',
               'warm': 'cache_hits', 'cold': 'cache_misses'}

SEEN = FIELDS[0]
KEPT = FIELDS[1]
DISCARDED = FIELDS[2]
REASONS = FIELDS[3]
PROBES = FIELDS[4]
ANSWERED = FIELDS[5]
REFUSED = FIELDS[6]
MATCHED = FIELDS[7]
SHARE = FIELDS[8]
INTAKE = FIELDS[9]
INDEX_COST = FIELDS[10]
PROBE_COST = FIELDS[11]
READS = FIELDS[12]
WARM = FIELDS[13]
COLD = FIELDS[14]
KEYS_FIELD = FIELDS[15]
DIGEST = FIELDS[16]
BYTES = FIELDS[17]


def build(answers, truth=None, metrics=None):
    """Build the summary of one answer pass."""
    metrics = metrics or {}
    return {
        ANSWERED: len(answers),
        WARM: int(metrics.get("cache_hits", 0)),
        COLD: int(metrics.get("cache_misses", 0)),
        DIGEST: "",
        BYTES: 0,
    }
