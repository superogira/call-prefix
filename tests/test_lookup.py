#!/usr/bin/env python3
"""Check the C search against a dense expansion of every documented interval."""
import csv
import ctypes
import itertools
import sys
from collections import defaultdict
from pathlib import Path

ALNUM = '0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ'
LETTERS = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ'


def main(tsv, lib, asset_path):
    with Path(tsv).open(encoding='utf-8', newline='') as stream:
        rows = list(csv.DictReader(stream, delimiter='\t'))
    labels = Path(asset_path).read_bytes()
    lookup = ctypes.CDLL(str(Path(lib).resolve())).callsign_lookup
    lookup.argtypes = [ctypes.c_char_p]
    lookup.restype = ctypes.c_int

    all_series = [''.join(p) for p in itertools.product(ALNUM, ALNUM, LETTERS)]
    assigned = {}
    matches = defaultdict(set)
    for row in rows:
        start, end = row['start'], row['end']
        label = row['lcd_label']
        for series in all_series[all_series.index(start):all_series.index(end) + 1]:
            assert series not in assigned, f'duplicate reference series: {series}'
            assigned[series] = label
            for size in (1, 2, 3):
                matches[series[:size]].add(label)

    def resolve(query):
        value = lookup(None if query is None else query.encode('ascii'))
        if value < 0:
            return value
        assert not value or labels[value - 1] == 0, (query, value)
        return labels[value:labels.index(b'\0', value)].decode('ascii')

    prefixes = list(ALNUM) + [''.join(p) for p in itertools.product(ALNUM, repeat=2)] + all_series
    for query in prefixes:
        found = matches[query]
        want = next(iter(found)) if len(found) == 1 else -2 if found else -1
        got = resolve(query)
        assert got == want, (query, got, want)

    for query, want in {
        '': -3, None: -4, '3D': -2, '3da': 'Eswatini', '3DM': 'Eswatini',
        '3dn': 'Fiji', '3DZ': 'Fiji', '3D2': -4, 'Hs': 'Thailand', 'E2': 'Thailand',
        'HS1ABC': -4, '1A': -1, 'H S': -4, '/P': -4, '!': -4,
    }.items():
        assert resolve(query) == want, (query, resolve(query), want)
    print(f'Lookup: {len(prefixes):,} prefix queries passed ({len(assigned):,} assigned full series), plus edge cases')


if __name__ == '__main__':
    main(*sys.argv[1:])
