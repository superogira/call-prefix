#!/usr/bin/env python3
"""Compare the original 01-callsign_locator.c table against allocations.tsv."""

import argparse
import csv
import hashlib
from itertools import groupby, product
from pathlib import Path
import re
import sys

DEFAULT_TSV = Path(__file__).resolve().parents[1] / 'data' / 'allocations.tsv'
HEADER = ['start', 'end', 'lcd_label', 'official_label']
BASE = '0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ'
LETTERS = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ'
KEYS = [''.join(chars) for chars in product(BASE, BASE, LETTERS)]
INDEX = {key: i for i, key in enumerate(KEYS)}
C_ROW = re.compile(r'^\s*\{"([A-Z0-9]{3})",\s*"([A-Z0-9]{3})",\s*"([^"\n]+)"\}\s*,?\s*(?://.*)?$')

# Facts that need interpretation beyond checking coverage and print labels.
# Keys pin all three fields so a changed legacy row cannot inherit stale notes.
NOTES = {
    ('BAA', 'BUZ', 'China'): ('Consolidated', 'Same administration; part of one ITU BAA–BZZ row.'),
    ('BVA', 'BVZ', 'Taiwan'): ('Correct assignee', 'Appendix 42 has no separate Taiwan allocation here; BAA–BZZ is China. Not a ham entity lookup.'),
    ('BWA', 'BZZ', 'China'): ('Consolidated', 'Same administration; part of one ITU BAA–BZZ row.'),
    ('EMA', 'EOZ', 'Iran'): ('Correct assignee', 'EMA–EOZ is Ukraine; the adjacent EPA–EQZ row remains Iran.'),
    ('JZZ', 'JZZ', 'Indonesia'): ('Range extended', 'JZA–JZY were not present in the three-character data; legacy JZ input did happen to match JZZ.'),
    ('PJA', 'PJZ', 'Netherlands Ant'): ('Updated label', 'Printed ITU row collectively names the Dutch Caribbean; GLAD lists the same interval three times without a territory-specific split.'),
    ('SSA', 'SSZ', 'Egypt'): ('Split and reassigned', 'SSA–SSM remains Egypt; SSN–SSZ belongs to Sudan.'),
    ('STA', 'STZ', 'Sudan'): ('Range extended', 'ITU Sudan range begins at SSN; the legacy ST range keeps its administration.'),
    ('TKA', 'TKZ', 'Corsica (Fr)'): ('Administration label', 'Appendix 42 assigns the series to France; no separate Corsica allocation.'),
    ('VSA', 'VSZ', 'India'): ('Correct assignee', 'VSA–VSZ is United Kingdom; adjacent VTA–VWZ remains India.'),
    ('YZA', 'YZZ', 'Serbia'): ('Remove', 'No Appendix 42 assignment; YTA–YUZ remains Serbia.'),
    ('1AA', '1ZZ', 'Sov. Mil. Order'): ('Remove', 'No Appendix 42 assignment; no non-ITU prefix added.'),
    ('3DA', '3DM', 'Eswatini'): ('Keep (overlap resolved)', 'Correct legacy row; its covered keys took priority over the next Fiji row.'),
    ('3DA', '3DZ', 'Fiji'): ('Split and fix start', 'Legacy first-match order already shadowed 3DA–3DM; ITU Fiji starts at 3DN. Legacy UI accepted only two symbols.'),
    ('4NA', '4OZ', 'Serbia'): ('Shrink and reassign', '4NA–4NZ is unassigned; only 4OA–4OZ is allocated, to Montenegro.'),
    ('4UA', '4UZ', 'UN (Geneva)'): ('Organization label', 'ITU assigns the series to the United Nations; the table does not specify Geneva.'),
    ('4XA', '4ZZ', 'Israel'): ('Split and reassign', '4XA–4XZ and 4ZA–4ZZ remain Israel; 4YA–4YZ is ICAO.'),
    ('9EA', '9EZ', 'Ethiopia'): ('Range extended', 'Ethiopia also has 9FA–9FZ, mislabeled Ghana by the legacy row below.'),
    ('9FA', '9GZ', 'Ghana'): ('Split and reassign', '9FA–9FZ is Ethiopia; 9GA–9GZ is Ghana.'),
}


def interval(start, end):
    a, b = INDEX[start], INDEX[end]
    if a > b:
        raise ValueError(f'reversed range: {start}–{end}')
    return range(a, b + 1)


def label_span(keys):
    a, b = KEYS[keys[0]], KEYS[keys[-1]]
    return a if a == b else f'{a}–{b}'


def read_original(path):
    data = path.read_bytes()
    text = data.decode('utf-8')
    rows = []
    active = False
    for ln, line in enumerate(text.splitlines(), 1):
        if not active:
            active = line.strip() == 'static const CallSignRange DATABASE[] = {'
            continue
        if line.strip() == '};':
            break
        if not line.strip() or line.strip().startswith('//'):
            continue
        match = C_ROW.fullmatch(line)
        if not match:
            raise ValueError(f'could not parse attachment line {ln}: {line!r}')
        rows.append((ln, *match.groups()))
    else:
        raise ValueError('original DATABASE initializer not found or incomplete')
    if not rows:
        raise ValueError('empty original database')
    return hashlib.sha256(data).hexdigest(), rows


def read_official(path):
    with path.open(encoding='utf-8', newline='') as fp:
        reader = csv.reader(fp, delimiter='\t', quoting=csv.QUOTE_NONE)
        if next(reader, None) != HEADER:
            raise ValueError('unexpected allocation TSV header')
        rows = [tuple(row) for row in reader]
    if not rows:
        raise ValueError('empty official database')
    return rows


def report(original_path, official_path):
    original_sha256, original = read_original(original_path)
    official = read_official(official_path)
    first_legacy = [None] * len(KEYS)
    itu_owner = [None] * len(KEYS)
    overlap_count = 0
    for row in original:
        for key in interval(*row[1:3]):
            if first_legacy[key] is not None:
                overlap_count += 1
            else:
                first_legacy[key] = row
    for row in official:
        for key in interval(*row[:2]):
            if itu_owner[key] is not None:
                raise ValueError(f'official intervals overlap at {KEYS[key]}')
            itu_owner[key] = row

    missing = [(i, a) for i, a in enumerate(itu_owner) if a is not None and first_legacy[i] is None]
    removed = [i for i, a in enumerate(itu_owner) if a is None and first_legacy[i] is not None]
    additions = []
    for row, rows in groupby(missing, key=lambda pair: pair[1]):
        for _, group in groupby(enumerate(idx for idx, _ in rows), key=lambda pair: pair[1] - pair[0]):
            run = [i for _, i in group]
            additions.append((row, run))

    yield 'Original Quansheng call-sign database audit vs ITU Appendix 42'
    yield '==============================================================='
    yield f'Original: {original_path.name}; SHA-256 {original_sha256}'
    yield 'Reference: Radio Regulations, 2024 edition, Vol. 2, Appendix 42; see SOURCES.txt.'
    yield f'Original: {len(original)} rows; reference: {len(official)} rows and {sum(a is not None for a in itu_owner):,} assigned three-character keys.'
    yield f'Missing in original: {len(missing):,} keys across {len({row for row, _ in additions})} official intervals (section 2).'
    yield f'Original keys with no ITU assignment: {len(removed):,} (section 3).'
    yield f'Original overlapping keys: {overlap_count:,} (3DA–3DM; first match was Eswatini).'
    yield ''
    yield 'Method: Compare each inclusive interval over 0–9/A–Z in the first two positions'
    yield 'and A–Z in the third (all official endpoints end in a letter). Changes to'
    yield 'ownership are separate from display labels. Legacy character-picker inputs'
    yield 'were limited to two characters, and original lookup returned its first match;'
    yield 'this explains cases where underlying three-character data gaps (e.g. JZA–JZY)'
    yield 'could be masked, and where the UI could not distinguish shared two-symbol'
    yield 'allocations (3D and SS). The reference is not a DXCC/entity or QTH directory.'
    yield ''
    yield '1. Every original row, in original order (tab-separated)'
    yield 'The ITU column shows each matched full official interval followed by the'
    yield 'intersection details if different; a missing intersection is unassigned.'
    yield ''
    yield 'C line\tOriginal interval\tOriginal label\tFinding\tITU full interval and official label\tNote'
    used_notes = set()
    for ln, a, b, old in original:
        expected = []
        owner_rows = []
        for owner, group in groupby(interval(a, b), key=itu_owner.__getitem__):
            span = label_span(list(group))
            if owner is None:
                expected.append(f'{span} unassigned')
            else:
                h, k, _, name = owner
                series = h if h == k else f'{h}–{k}'
                expected.append(f'{series} {name}' + (f' [here: {span}]' if series != span else ''))
                owner_rows.append(owner)
        if (a, b, old) in NOTES:
            used_notes.add((a, b, old))
            finding, note = NOTES[(a, b, old)]
        elif len(owner_rows) == 1 and owner_rows[0][:2] == (a, b):
            new_lcd = owner_rows[0][2]
            finding = 'Keep' if old == new_lcd else 'Display label'
            note = '' if old == new_lcd else f'LCD: {new_lcd.replace("|", " / ")}'
        else:
            raise ValueError(f'legacy line {ln} requires reviewing interval {a}–{b}')
        yield f'{ln}\t{a}–{b}\t{old}\t{finding}\t{"; ".join(expected)}\t{note}'.rstrip('\t')
    if used_notes != NOTES.keys():
        raise ValueError('legacy attachment changed: at least one reviewed row is missing')

    yield ''
    yield '2. ITU allocations not covered by any original row (tab-separated)'
    yield 'All newly covered three-character keys, including partial missing intervals.'
    yield 'These do not include corrections to keys already present with wrong owners.'
    yield ''
    yield 'Uncovered interval\tKey count\tITU full interval\tOfficial label'
    for (a, b, _, name), run in additions:
        yield f'{label_span(run)}\t{len(run)}\t{a}–{b}\t{name}'

    yield ''
    yield '3. Original keys with no ITU assignment (tab-separated)'
    yield ''
    yield 'Unassigned interval\tKey count\tOriginal C line\tOriginal label'
    for (_, (ln, _, _, name)), group in groupby(enumerate(removed), key=lambda pair: (
            pair[1] - pair[0], first_legacy[pair[1]])):
        run = [i for _, i in group]
        yield f'{label_span(run)}\t{len(run)}\t{ln}\t{name}'


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('original_c', type=Path)
    ap.add_argument('--allocations', type=Path, default=DEFAULT_TSV)
    ap.add_argument('--output', type=Path, help='write report to this path (default: stdout)')
    args = ap.parse_args()
    try:
        result = '\n'.join(report(args.original_c, args.allocations)) + '\n'
        if args.output is None:
            sys.stdout.write(result)
        elif args.output.resolve() in {args.original_c.resolve(), args.allocations.resolve()}:
            raise ValueError('output must not overwrite either input')
        else:
            args.output.write_bytes(result.encode('utf-8'))
    except (OSError, KeyError, ValueError) as exc:
        print(f'audit_itu: {exc}', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
