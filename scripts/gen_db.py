#!/usr/bin/env python3
"""Compile Appendix 42 ranges into C intervals and a NUL-separated label asset."""
import csv
import re
import sys
from pathlib import Path

ALPHABET = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789'
COLUMNS = ['start', 'end', 'lcd_label', 'official_label']


def encode(value):
    if not re.fullmatch('[A-Z0-9]{2}[A-Z]', value):
        raise ValueError(f'invalid ITU endpoint: {value!r}')
    a, b, c = map(ALPHABET.index, value)
    return (a * 36 + b) * 26 + c


def main(source, output):
    with Path(source).open(encoding='utf-8', newline='') as stream:
        reader = csv.DictReader(stream, delimiter='\t')
        if reader.fieldnames != COLUMNS:
            raise ValueError('unexpected allocation table columns')
        rows = list(reader)
    if not rows:
        raise ValueError('empty allocation table')

    # Official recipients, not LCD spellings, define whether a prefix is ambiguous.
    by_recipient = {}
    by_label = {}
    intervals = []
    for row in rows:
        official, label = row['official_label'], row['lcd_label']
        lines = label.split('|')
        if not official or not 1 <= len(lines) <= 2 or not all(
            1 <= len(line) <= 20 and line == line.strip() and
            all(' ' <= ch <= '~' for ch in line) for line in lines
        ):
            raise ValueError(f'invalid display label: {row!r}')
        if by_recipient.setdefault(official, label) != label:
            raise ValueError(f'inconsistent display label for {official}')
        if by_label.setdefault(label, official) != official:
            raise ValueError(f'LCD label shared by distinct recipients: {label}')
        start, end = encode(row['start']), encode(row['end'])
        intervals.append((start, end, label))

    assets = bytearray()
    offsets = {}
    for label in sorted(by_label):
        offsets[label] = len(assets)
        assets.extend(label.encode('ascii') + b'\0')
    if len(assets) > 3840:
        raise ValueError(f'label asset exceeds the ABI limit: {len(assets)} > 3840')

    last = -1
    content = ['/* Generated from allocations.tsv by scripts/gen_db.py. */',
               'static const struct callsign_range ranges[] = {']
    for start, end, label in sorted(intervals):
        if not last < start <= end:
            raise ValueError(f'overlapping or reversed allocation: {(start, end, label)}')
        last = end
        content.append(f'    {{{start}u, {end}u, {offsets[label]}u}},')
    content.append('};\n')
    out = Path(output)
    out.mkdir(parents=True, exist_ok=True)
    (out / 'ranges.inc').write_text('\n'.join(content), encoding='ascii')
    (out / 'labels.bin').write_bytes(assets)
    print(f'{len(intervals)} ranges, {len(offsets)} recipients, {len(assets)} asset bytes')


if __name__ == '__main__':
    main(*sys.argv[1:])
