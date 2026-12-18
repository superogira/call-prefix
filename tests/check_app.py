#!/usr/bin/env python3
"""Independently verify a v7.0.0 FAP1 package against the built payloads."""
import struct
import sys
import zlib
from pathlib import Path

app, code, labels = (Path(p).read_bytes() for p in sys.argv[1:])
assert len(app) >= 64
(magic, hdr, abi, api, code_size, code_crc, entry, flags, name, version,
 vma, caps, label_size, label_crc) = struct.unpack('<4sHBBIIHH16s16sIIHH', app[:64])
assert (magic, hdr, abi, api, entry, flags, vma, caps) == (b'FAP1', 1, 1, 2, 0, 1, 0x20000280, 0)
assert name.rstrip(b'\0') == b'Call.Prefix' and version.rstrip(b'\0') == b'1.1.4'
assert 2 <= code_size == len(code) <= 4096
assert 0 < label_size == len(labels) <= 3840
assert app[64:] == code + labels
assert zlib.crc32(code) == code_crc and zlib.crc32(labels) & 0xffff == label_crc
print(f'Package: FAP1 / ABI {abi} / API >= {api}, both CRCs verified, {code_size} code and {label_size} asset bytes')
