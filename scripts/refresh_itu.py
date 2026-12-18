#!/usr/bin/env python3
"""Normalize the English ITU Radio Regulations Appendix 42 (Python 3, Poppler).

Work from a locally obtained official Volume 2 PDF, or its pdftotext -layout
output. The script does not fetch automatically or modify the source file.
Run with python3 -I; see data/SOURCES.txt for retrieval and review instructions.
"""

import argparse
import re
import subprocess
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = ROOT / 'data' / 'allocations.tsv'
HEADER = 'start\tend\tlcd_label\tofficial_label'
EDITION_HEADING = 'APPENDIX 42 (REV.WRC-19)'
TABLE_HEADING = 'Table of allocation of international call sign series'
EXPECTED_ROWS = 308
ROW = re.compile(r'^\s*(\*)?([A-Z2-9]{2}[A-Z])-([A-Z2-9]{2}[A-Z])\s{2,}(\S.*)$')
TAG = re.compile(r'\s{2,}\(WRC-\d+\)$')

# Editorial labels only; this does not change any allocation or official name.
LCD_NAMES = {
    'Argentine Republic': 'Argentina',
    'Bosnia and Herzegovina': 'Bosnia and|Herzegovina',
    'Central African Republic': 'Central African|Republic',
    'China (People’s Republic of) – Hong Kong': 'Hong Kong (China)',
    'China (People’s Republic of) – Macao': 'Macao (China)',
    'Congo (Republic of the)': 'Republic of Congo',
    'Democratic People’s Republic of Korea': 'North Korea',
    'Democratic Republic of the Congo': 'DR Congo',
    'Gabonese Republic': 'Gabon',
    'International Civil Aviation Organization': 'ICAO',
    'Korea (Republic of)': 'South Korea',
    'Lao People’s Democratic Republic': 'Laos',
    'Netherlands (Kingdom of the) – Aruba': 'Aruba',
    'Netherlands (Kingdom of the) – Curaçao, Sint Maarten (Dutch part), and the Netherlands Caribbean': 'Dutch Caribbean',
    'New Zealand – Cook Islands': 'Cook Islands',
    'New Zealand – Niue': 'Niue',
    'Palestinian Authority': 'Palestine',
    'Republic of Türkiye': 'Turkiye',
    'Saint Kitts and Nevis (Federation of)': 'St Kitts and Nevis',
    'Saint Vincent and the Grenadines': 'St Vincent and the|Grenadines',
    'Sao Tome and Principe (Democratic Republic of)': 'Sao Tome and|Principe',
    'Syrian Arab Republic': 'Syria',
    'Togolese Republic': 'Togo',
    'United Kingdom of Great Britain and Northern Ireland': 'United Kingdom',
    'United States of America': 'USA',
    'World Meteorological Organization': 'WMO',
}


def lcd_label(official):
    if official in LCD_NAMES:
        lcd = LCD_NAMES[official]
    else:
        # Other parentheses in this edition are formal country styles only.
        lcd = re.sub(r' \([^()]+\)$', '', official).replace('’', "'")
        lcd = (unicodedata.normalize('NFKD', lcd).encode('ascii', 'ignore').decode('ascii'))
    if not re.fullmatch(r'[ -~]{1,20}(?:\|[ -~]{1,20})?', lcd):
        raise ValueError(f'LCD label needs editing: {official!r} -> {lcd!r}')
    lines = lcd.split('|')
    if len(lines) > 2 or any(not x or x != x.strip() or len(x) > 20 for x in lines):
        raise ValueError(f'invalid LCD line: {lcd!r}')
    return lcd


def parse_table(text):
    # The same appendix heading also appears in the contents. Match the body
    # by anchoring it to a standalone line immediately before its table title.
    section = re.search(r'(?m)^\s*' + re.escape(EDITION_HEADING) + r'\s*\n\s*'
                        + re.escape(TABLE_HEADING) + r'\s*$', text)
    if not section:
        raise ValueError('standalone Appendix 42 heading not found (use pdftotext -layout)')
    body, marker, _ = text[section.end():].partition('Series allocated to an international organization.')
    if not marker:
        raise ValueError('Appendix 42 international organization footnote not found')

    parsed = []
    organizations = set()
    continuation_required = False
    palestine_note = False
    for line in body.splitlines():
        line = line.strip()
        if continuation_required:
            if line != '(Dutch part), and the Netherlands Caribbean':
                raise ValueError(f'expected PJ allocation continuation, found {line!r}')
            start, end, name = parsed[-1]
            parsed[-1] = start, end, f'{name} {line}'
            continuation_required = False
            continue
        match = ROW.fullmatch(line)
        if match is not None:
            org, start, end, name = match.groups()
            name = ' '.join(TAG.sub('', name).split())
            if start == 'E4A' and name == 'Palestinian Authority1':
                name = 'Palestinian Authority'
                palestine_note = True
            if start == 'PJA' and name.endswith('Sint Maarten'):
                continuation_required = True
            parsed.append((start, end, name))
            if org:
                organizations.add(start)
            continue
        if not line or re.fullmatch(r'(?:AP42-\d|–\s*79[1-7]\s*–|\(See Article 19\)|\*)', line):
            continue
        if re.fullmatch(r'Call sign series\s+Allocated to', line):
            continue
        if line in {'1 In response to Resolution 99 (Rev. Dubai, 2018) of the Plenipotentiary',
                    'Conference. (WRC-23)'}:
            continue
        raise ValueError(f'unrecognized Appendix 42 line: {line!r}')

    if continuation_required or len(parsed) != EXPECTED_ROWS:
        raise ValueError(f'expected {EXPECTED_ROWS} full allocation rows, parsed {len(parsed)}')
    if organizations != {'4UA', '4YA', 'C7A'} or not palestine_note:
        raise ValueError('international organization/Palestinian Authority source notes changed')
    parsed.sort()
    previous_end = ''
    for start, end, name in parsed:
        if start[0] != end[0] or start[1].isdigit() != end[1].isdigit() or start > end:
            raise ValueError(f'invalid allocation interval: {start}–{end}')
        if any(s[:2].isdigit() for s in (start, end)):
            raise ValueError(f'two leading digits in allocation interval: {start}–{end}')
        if start <= previous_end:
            raise ValueError(f'overlapping allocation at {start}–{end}')
        if any(not c.isprintable() for c in name):
            raise ValueError(f'invalid official name: {name!r}')
        previous_end = end
    return parsed


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('source', type=Path, help='English Volume 2 PDF, or UTF-8 pdftotext -layout .txt')
    target = ap.add_mutually_exclusive_group(required=True)
    target.add_argument('--output', metavar='TSV', type=Path, help='explicit output path')
    target.add_argument('--check', action='store_true', help=f'compare to {DEFAULT_OUTPUT}')
    args = ap.parse_args()
    try:
        if args.source.suffix.lower() == '.pdf':
            result = subprocess.run(['pdftotext', '-enc', 'UTF-8', '-layout', str(args.source.resolve()), '-'],
                                    check=True, capture_output=True)
            text = result.stdout.decode('utf-8')
        else:
            text = args.source.read_text(encoding='utf-8')
        rows = parse_table(text)
        data = ('\n'.join([HEADER, *(f'{a}\t{b}\t{lcd_label(n)}\t{n}' for a, b, n in rows)]) + '\n').encode('utf-8')
        if args.check:
            if DEFAULT_OUTPUT.read_bytes() != data:
                raise ValueError(f'{DEFAULT_OUTPUT} differs from the rebuilt TSV')
        elif args.output.resolve() == args.source.resolve():
            raise ValueError('output must not overwrite the source')
        else:
            args.output.write_bytes(data)
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        print(f'refresh_itu: {exc}', file=sys.stderr)
        return 1
    state = 'Verified' if args.check else 'Wrote'
    print(f'{state} {len(rows)} ITU allocation rows')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
