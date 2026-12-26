#!/usr/bin/env python3
"""
chipid.py - read the serial number and hardware ID of a Qualcomm chip in EDL (9008) mode.
Read-only. Use ONE time per plug-in (re-enter 9008 afterwards).

    python chipid.py COM12
"""
import struct, sys

try:
    import serial
except ImportError:
    sys.exit('pip install pyserial')

if len(sys.argv) < 2:
    sys.exit(__doc__)

s = serial.Serial(sys.argv[1], 115200, timeout=3)


def rd(n):
    b = b''
    while len(b) < n:
        c = s.read(n - len(b))
        if not c:
            break
        b += c
    return b


h = rd(48)   # a fresh chip may or may not send HELLO first - both are fine
print('hello:', h.hex() or '(none, continuing)')
# HELLO_RESP: version 2, min 1, status 0, mode 3 = command mode
s.write(struct.pack('<12I', 2, 0x30, 2, 1, 0, 3, 0, 0, 0, 0, 0, 0))
r = rd(16)
if len(r) < 8 or struct.unpack('<I', r[:4])[0] != 0xB:
    sys.exit('Chip did not enter command mode. Unplug, re-enter 9008 and run this once, '
             'without running anything else first.')

for cmd, name in ((1, 'serial'), (2, 'hwid')):
    s.write(struct.pack('<3I', 0xD, 0xC, cmd))             # EXECUTE
    r = rd(16)
    if len(r) < 16 or struct.unpack('<I', r[:4])[0] != 0xE:
        print(name, 'failed:', r.hex()); continue
    n = struct.unpack('<I', r[12:16])[0]
    s.write(struct.pack('<3I', 0xF, 0xC, cmd))             # EXECUTE_DATA
    data = rd(n)
    print(name, data.hex())
    if name == 'hwid' and len(data) >= 8:
        v = struct.unpack('<Q', data[:8])[0]
        print('  hardware id = 0x%016x  (loader files start with %08x)' % (v, v >> 32))
s.close()
