#!/usr/bin/env python3
"""Change only the arm64 iOS SDK field from 7.0 to 9.3 in Mach-O.

Supports thin arm64 and universal (fat) Mach-O containing an arm64 slice,
while leaving other architectures, the deployment target, and all other
load commands unchanged. Run before codesigning or re-sign immediately after.
"""
from pathlib import Path
import struct
import sys

CPU_TYPE_ARM64 = 0x0100000C
LC_VERSION_MIN_IPHONEOS = 0x25
OLD_SDK = 7 << 16
NEW_SDK = (9 << 16) | (3 << 8)
FAT_MAGICS = {
    b'\xca\xfe\xba\xbe': ('>', False),
    b'\xbe\xba\xfe\xca': ('<', False),
    b'\xca\xfe\xba\xbf': ('>', True),
    b'\xbf\xba\xfe\xca': ('<', True),
}


def version(value):
    return f'{value >> 16}.{(value >> 8) & 255}.{value & 255}'


def arm64_slices(data):
    """Yield (offset, size) for exactly one arm64 Mach-O slice."""
    if len(data) < 32:
        raise ValueError('file too small')
    if data[:4] == b'\xcf\xfa\xed\xfe':
        if struct.unpack_from('<I', data, 4)[0] != CPU_TYPE_ARM64:
            raise ValueError('thin Mach-O is not arm64')
        return [(0, len(data))]

    magic = FAT_MAGICS.get(bytes(data[:4]))
    if magic is None:
        raise ValueError('not a supported thin/fat Mach-O')
    endian, fat64 = magic
    count = struct.unpack_from(endian + 'I', data, 4)[0]
    if count < 1 or count > 64:
        raise ValueError('invalid fat architecture count')
    entry_size = 32 if fat64 else 20
    if 8 + count * entry_size > len(data):
        raise ValueError('truncated fat architecture table')
    selected = []
    for i in range(count):
        pos = 8 + i * entry_size
        if fat64:
            cputype, _, offset, size, _, _ = struct.unpack_from(endian + 'IIQQII', data, pos)
        else:
            cputype, _, offset, size, _ = struct.unpack_from(endian + 'IIIII', data, pos)
        if size == 0 or offset < 8 + count * entry_size or offset + size > len(data):
            raise ValueError('invalid fat slice bounds')
        if cputype == CPU_TYPE_ARM64:
            selected.append((offset, size))
    if len(selected) != 1:
        raise ValueError('expected exactly one arm64 slice')
    return selected


def find_sdk_field(data, start, size):
    if size < 32 or data[start:start+4] != b'\xcf\xfa\xed\xfe':
        raise ValueError('arm64 slice does not contain a valid 64-bit Mach-O')
    if struct.unpack_from('<I', data, start + 4)[0] != CPU_TYPE_ARM64:
        raise ValueError('arm64 slice CPU type mismatch')
    ncmds, command_bytes = struct.unpack_from('<II', data, start + 16)
    if not (1 <= ncmds <= 4096) or command_bytes > size - 32:
        raise ValueError('invalid Mach-O load command table')
    pos = start + 32
    limit = pos + command_bytes
    matches = []
    for _ in range(ncmds):
        if pos + 8 > limit:
            raise ValueError('truncated load command')
        command, length = struct.unpack_from('<II', data, pos)
        if length < 8 or pos + length > limit:
            raise ValueError('invalid load command length')
        if command == LC_VERSION_MIN_IPHONEOS:
            if length != 16:
                raise ValueError('unexpected version load command length')
            minimum, sdk = struct.unpack_from('<II', data, pos + 8)
            matches.append((pos + 12, minimum, sdk))
        pos += length
    if len(matches) != 1:
        raise ValueError('expected exactly one LC_VERSION_MIN_IPHONEOS in arm64')
    return matches[0]


def main():
    if len(sys.argv) not in (2, 3) or (len(sys.argv) == 3 and sys.argv[2] != '--check'):
        raise SystemExit('usage: patch_macho_sdk.py executable [--check]')
    path = Path(sys.argv[1])
    check = len(sys.argv) == 3
    data = bytearray(path.read_bytes())
    try:
        slices = arm64_slices(data)
        field, minimum, sdk = find_sdk_field(data, *slices[0])
    except (ValueError, struct.error) as error:
        raise SystemExit(f'ERROR: {error}') from error
    print(f'Mach-O arm64: minimum iOS {version(minimum)}, SDK {version(sdk)}')
    if minimum != OLD_SDK:
        # v4 was tested with an arm64 deployment target of 7.0. Reject
        # unexpected minima so a different build cannot be silently changed.
        raise SystemExit('ERROR: expected minimum iOS 7.0 for arm64; refusing patch')
    if check:
        if sdk != NEW_SDK:
            raise SystemExit('ERROR: Mach-O SDK is not 9.3 after signing')
        print('OK: arm64 SDK is 9.3; minimum iOS remains 7.0')
        return
    if sdk not in (OLD_SDK, NEW_SDK):
        raise SystemExit('ERROR: unexpected SDK version; expected 7.0 or 9.3')
    if sdk == OLD_SDK:
        struct.pack_into('<I', data, field, NEW_SDK)
        path.write_bytes(data)
        print('PATCHED: arm64 SDK 7.0 -> 9.3; deployment target unchanged')
    else:
        print('No patch needed (arm64 SDK already 9.3)')


if __name__ == '__main__':
    main()
