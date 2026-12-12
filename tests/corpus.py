"""Deterministic 批量地理编码 batch for one seed.

The checks and the entry point name the same seed and the same sizes, so they
see exactly the same records and probes; the ground truth here never imports the
package under test.
"""

import random

PREFIX = 'gb'
ID_FIELD = 'batch'
WORD_FIELD = 'source'
CODE_FIELD = 'precision'
N1 = 'latency'
N2 = 'matched'
N3 = 'candidates'

WORDS = ('parcel', 'census', 'postal', 'cadastral', 'survey', 'poi')
CODES = ('rooftop', 'street', 'locality', 'region')
VALUES = {'latency': (25, 180, 900, 3200), 'matched': (30, 260, 540, 820), 'candidates': (3, 12, 24, 36)}
RANGES = {'latency': (1, 4000), 'matched': (0, 900), 'candidates': (1, 40)}

FACETS = ('source', 'precision', 'latb', 'matchb', 'yieldb')
FACET_POOLS = {'source': WORDS, 'precision': CODES, 'latb': ('a0', 'a1', 'a2', 'a3'), 'matchb': ('b0', 'b1', 'b2', 'b3'),
               'yieldb': ('c0', 'c1', 'c2', 'c3')}

BANDS = {'latb': ('latency', (60, 400, 1600), ('a0', 'a1', 'a2', 'a3')), 'matchb': ('matched', (120, 400, 700), ('b0', 'b1', 'b2', 'b3'))}
CMP_KIND = 'yieldb'
CMP_MODE = 'mul'
CMP_FIELDS = ('matched', 'candidates')
CMP_EDGES = (1500, 6000, 18000)
CMP_CODES = ('c0', 'c1', 'c2', 'c3')
RANK_FIELD = 'matched'
RANK_SIGN = -1

MAX_WANT = 6
MAX_ID = 18
WORDLEN = 12


def band(value, edges, codes):
    """Code of ``value`` in one folded family."""
    for edge, code in zip(edges, codes):
        if value < edge:
            return code
    return codes[-1]


def canonical(row):
    """Canonical form of one record, worked out without the package."""
    record = {
        ID_FIELD: str(row[ID_FIELD]).strip(),
        WORD_FIELD: str(row[WORD_FIELD]).strip().lower(),
        CODE_FIELD: str(row[CODE_FIELD]).strip().lower(),
    }
    for name in (N1, N2, N3):
        record[name] = int(row[name])
    return record


def key_of(facet, record):
    """Value a canonical record contributes to one family."""
    rule = BANDS.get(facet)
    if rule is not None:
        source, edges, codes = rule
        return band(record[source], edges, codes)
    if facet == CMP_KIND:
        left = record[CMP_FIELDS[0]]
        right = record[CMP_FIELDS[1]]
        if CMP_MODE == "mul":
            value = left * right
        elif CMP_MODE == "diff":
            value = abs(left - right)
        else:
            value = left + right
        return band(value, CMP_EDGES, CMP_CODES)
    return record[facet]


def rank_key(record):
    """Published order of one canonical record."""
    return (RANK_SIGN * int(record[RANK_FIELD]), record[ID_FIELD])


def cell_count(rows):
    """Distinct ``(family, value)`` cells a batch produces."""
    cells = set()
    for raw in rows:
        record = canonical(raw)
        for facet in FACETS:
            cells.add((facet, key_of(facet, record)))
    return len(cells)


def probe_form(request):
    """Canonical form of one probe."""
    return {
        "rid": str(request["rid"]).strip(),
        "facet": str(request["facet"]).strip().lower(),
        "key": str(request["key"]).strip().lower(),
        "want": int(request["want"]),
    }


def _cells(rows):
    cells = {facet: {} for facet in FACETS}
    for raw in rows:
        record = canonical(raw)
        for facet in FACETS:
            cells[facet].setdefault(key_of(facet, record), []).append(record)
    out = {facet: {} for facet in FACETS}
    for facet in FACETS:
        for key, records in cells[facet].items():
            records.sort(key=rank_key)
            out[facet][key] = [record[ID_FIELD] for record in records]
    return out


def exact_answers(rows, requests):
    """Exact answer for every probe: ``rid -> (total, head)``."""
    cells = _cells(rows)
    out = {}
    for raw in requests:
        request = probe_form(raw)
        ids = cells[request["facet"]].get(request["key"], ())
        out[request["rid"]] = (len(ids), tuple(ids[:request["want"]]))
    return out


def quality(answers, truth):
    """Return ``(correct, accuracy)`` over the answers that carry a truth."""
    correct = 0
    seen = 0
    for answer in answers:
        wanted = truth.get(answer.get("rid"))
        if wanted is None:
            continue
        seen += 1
        if (int(answer["total"]) == int(wanted[0])
                and list(answer["head"]) == list(wanted[1])):
            correct += 1
    return correct, (float(correct) / seen if seen else 0.0)


def make_stream(seed, rows, requests, dirty=0.35, probe_dirty=0.25, focus=None):
    """Return ``(rows, probes)`` for one seed."""
    rnd = random.Random(seed)
    words = WORDS if focus is None else WORDS[:max(1, focus)]
    feed = []
    for position in range(rows):
        row = {
            ID_FIELD: "%s%05d" % (PREFIX, position),
            WORD_FIELD: words[rnd.randrange(len(words))],
            CODE_FIELD: CODES[rnd.randrange(len(CODES))],
        }
        for name in (N1, N2, N3):
            row[name] = VALUES[name][rnd.randrange(len(VALUES[name]))]
        if rnd.random() < dirty:
            shape = rnd.randrange(3)
            if shape == 0:
                row[WORD_FIELD] = row[WORD_FIELD].upper()
            elif shape == 1:
                row[WORD_FIELD] = " " + row[WORD_FIELD].upper() + " "
            else:
                row[CODE_FIELD] = row[CODE_FIELD].upper()
        feed.append(row)
    probes = []
    for position in range(requests):
        facet = FACETS[position % len(FACETS)]
        choices = FACET_POOLS[facet]
        key = choices[rnd.randrange(len(choices))]
        if rnd.random() < probe_dirty:
            key = " " + key.upper() + " "
        probes.append({
            "rid": "q%04d" % position,
            "facet": facet,
            "key": key,
            "want": 1 + position % MAX_WANT,
        })
    return feed, probes


def broken_rows(count):
    """Records a strict reader must refuse."""
    shapes = (
        lambda row: {name: value for name, value in row.items() if name != WORD_FIELD},
        lambda row: dict(row, **{WORD_FIELD: "bad word!"}),
        lambda row: dict(row, **{CODE_FIELD: "notacode"}),
        lambda row: dict(row, **{N1: RANGES[N1][1] + 1}),
        lambda row: dict(row, **{N1: RANGES[N1][0] - 1}),
        lambda row: dict(row, **{N1: str(VALUES[N1][0])}),
        lambda row: dict(row, **{ID_FIELD: "z" * (MAX_ID + 1)}),
        lambda row: dict(row, **{N2: RANGES[N2][1] + 1}),
        lambda row: dict(row, **{N3: RANGES[N3][0] - 1}),
        lambda row: dict(row, **{ID_FIELD: "has space"}),
    )
    out = []
    for position in range(count):
        base = {
            ID_FIELD: "%su%05d" % (PREFIX, position),
            WORD_FIELD: WORDS[0],
            CODE_FIELD: CODES[0],
        }
        base[N1] = VALUES[N1][0]
        base[N2] = VALUES[N2][0]
        base[N3] = VALUES[N3][0]
        out.append(shapes[position % len(shapes)](base))
    return out


def broken_requests(count):
    """Probes a strict reader must refuse."""
    shapes = (
        lambda req: {name: value for name, value in req.items() if name != "facet"},
        lambda req: dict(req, facet="nonsense"),
        lambda req: dict(req, want=0),
        lambda req: dict(req, want=MAX_WANT + 1),
        lambda req: dict(req, want="3"),
        lambda req: dict(req, key=11),
        lambda req: {name: value for name, value in req.items() if name != "rid"},
        lambda req: dict(req, facet=CMP_KIND, key="z9"),
    )
    out = []
    for position in range(count):
        facet = FACETS[position % len(FACETS)]
        base = {"rid": "j%04d" % position, "facet": facet,
                "key": FACET_POOLS[facet][position % len(FACET_POOLS[facet])],
                "want": 3}
        out.append(shapes[position % len(shapes)](base))
    return out


def edge_good():
    """Three records that sit exactly on the published limits."""
    return [
        {ID_FIELD: "z" * MAX_ID, WORD_FIELD: "e" * WORDLEN, CODE_FIELD: CODES[0],
         N1: RANGES[N1][1], N2: RANGES[N2][1], N3: RANGES[N3][1]},
        {ID_FIELD: PREFIX + "e0000", WORD_FIELD: WORDS[0].upper(),
         CODE_FIELD: " " + CODES[0].upper() + " ",
         N1: RANGES[N1][0], N2: RANGES[N2][0], N3: RANGES[N3][0]},
        {ID_FIELD: PREFIX + "e0001", WORD_FIELD: WORDS[1], CODE_FIELD: CODES[1],
         N1: RANGES[N1][0] + 1, N2: RANGES[N2][0] + 1, N3: RANGES[N3][0] + 1},
    ]


def edge_bad():
    """Nine records that each break one published limit."""
    good = dict(edge_good()[0])
    return [
        dict(good, **{ID_FIELD: "z" * (MAX_ID + 1)}),
        dict(good, **{ID_FIELD: "z 1"}),
        dict(good, **{WORD_FIELD: "e" * (WORDLEN + 1)}),
        dict(good, **{WORD_FIELD: "bad word!"}),
        dict(good, **{CODE_FIELD: "notacode"}),
        dict(good, **{N1: RANGES[N1][1] + 1}),
        dict(good, **{N1: RANGES[N1][0] - 1}),
        dict(good, **{N1: str(RANGES[N1][0])}),
        {name: value for name, value in good.items() if name != CODE_FIELD},
    ]
