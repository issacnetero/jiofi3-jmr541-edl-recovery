#!/usr/bin/env python3
"""
ramdump.py - read the crash dump of a JioFi stuck in Qualcomm "900E" memory-debug mode.

  python ramdump.py COM9 dump1            (COM9 = the "Diagnostics 900E" port in Device Manager)
  options: --chunk=4096   bytes per read request
           --max-mb=300   skip any region bigger than this
           --no-scan      do not search the dump for text

It only READS from the device. It saves each memory region to a file in the folder you name,
then writes  interesting.txt  with the lines that explain why the device crashed.
"""
import os, re, struct, sys, time

CMD_HELLO, CMD_HELLO_RESP, CMD_END, CMD_RESET, CMD_RESET_RESP = 1, 2, 4, 7, 8
CMD_MEM_DEBUG, CMD_MEM_READ, CMD_MEM_DEBUG64, CMD_MEM_READ64 = 9, 0xA, 0x10, 0x11

KEYWORDS = re.compile(
    rb'(panic|Oops|BUG:|Unable to handle|Kernel panic|not syncing|watchdog|Watchdog|WATCHDOG|'
    rb'ERR_FATAL|err_fatal|Err fatal|ERROR|Error|error|fail|Fail|FAIL|cannot|Cannot|'
    rb'UBI|ubi[0-9]|UBIFS|mtd|MTD|VFS|mount|Mount|init:|/sbin/init|Linux version|'
    rb'Rebooting|reboot|Reboot|smem|SMEM|Modem|modem|PMIC|pmic|battery|Battery|SBL|aboot|Starting kernel|'
    rb'command line|Kernel command line|ramdump|Ramdump|dload|download mode|assert|ASSERT|abort|Abort)')
PRINTABLE = re.compile(rb'[\x20-\x7e]{12,200}')


def die(msg):
    print('\nERROR:', msg)
    sys.exit(1)


class Port:
    def __init__(self, ser):
        self.s = ser

    def read(self, n, timeout=8):
        end = time.time() + timeout
        out = bytearray()
        while len(out) < n:
            c = self.s.read(min(n - len(out), 65536))
            if c:
                out.extend(c)
                end = time.time() + timeout
            elif time.time() > end:
                break
        return bytes(out)


def parse_table(raw, bits64):
    fmt = '<QQQ20s20s' if bits64 else '<III20s20s'
    size = struct.calcsize(fmt)
    rows = []
    for i in range(0, len(raw) - size + 1, size):
        pref, base, length, desc, name = struct.unpack(fmt, raw[i:i + size])
        desc = desc.split(b'\0')[0].decode('ascii', 'replace')
        name = name.split(b'\0')[0].decode('ascii', 'replace')
        rows.append((pref, base, length, desc, name))
    return rows


def table_ok(rows):
    if not rows:
        return False
    good = 0
    for pref, base, length, desc, name in rows:
        if name and all(32 <= ord(c) < 127 for c in name) and length < (1 << 36):
            good += 1
    return good >= max(1, len(rows) // 2)


def scan_dump(path, out_lines, seen):
    """collect readable lines that mention crash-related words"""
    with open(path, 'rb') as f:
        tail = b''
        while True:
            blk = f.read(8 * 1024 * 1024)
            if not blk:
                break
            data = tail + blk
            tail = data[-300:]
            for m in PRINTABLE.finditer(data):
                s = m.group(0)
                if KEYWORDS.search(s):
                    t = s.decode('ascii', 'replace').strip()
                    if t not in seen:
                        seen.add(t)
                        out_lines.append(t)


def main(argv):
    args = [a for a in argv if not a.startswith('--')]
    opts = dict(a[2:].split('=', 1) if '=' in a else (a[2:], '1') for a in argv if a.startswith('--'))
    if len(args) < 2:
        print(__doc__); return 1
    portname, outdir = args[0], args[1]
    chunk = int(opts.get('chunk', 4096))
    maxbytes = int(opts.get('max-mb', 300)) * 1024 * 1024
    os.makedirs(outdir, exist_ok=True)

    import serial
    ser = serial.Serial(portname, 115200, timeout=2)
    p = Port(ser)

    hello = p.read(48, timeout=5)
    mode = 2
    if len(hello) == 48 and struct.unpack('<I', hello[:4])[0] == CMD_HELLO:
        mode = struct.unpack('<I', hello[20:24])[0]
        print('device HELLO received, mode =', mode, '(2 = memory-debug / crash dump)')
    else:
        print('no HELLO seen, continuing in memory-debug mode anyway')
    ser.write(struct.pack('<12I', CMD_HELLO_RESP, 0x30, 2, 1, 0, mode, 0, 0, 0, 0, 0, 0))

    hdr = p.read(8, timeout=10)
    if len(hdr) < 8:
        die('device did not answer. Unplug, plug in again and retry (only one session per plug-in).')
    cmd, ln = struct.unpack('<2I', hdr)
    body = p.read(ln - 8)
    if cmd == CMD_END:
        die('device refused (END_IMAGE_TRANSFER): %s' % body.hex())
    if cmd not in (CMD_MEM_DEBUG, CMD_MEM_DEBUG64):
        die('unexpected packet 0x%x: %s' % (cmd, body.hex()))
    is64 = cmd == CMD_MEM_DEBUG64
    taddr, tlen = struct.unpack('<2Q' if is64 else '<2I', body[:16 if is64 else 8])
    print('memory table at 0x%x, %d bytes (%s)' % (taddr, tlen, '64-bit' if is64 else '32-bit'))

    def mem_read(addr, length):
        if is64:
            ser.write(struct.pack('<2I2Q', CMD_MEM_READ64, 24, addr, length))
        else:
            ser.write(struct.pack('<4I', CMD_MEM_READ, 16, addr, length))
        d = p.read(length, timeout=15)
        if len(d) != length:
            raise IOError('short read at 0x%x (%d of %d bytes)' % (addr, len(d), length))
        return d

    raw = mem_read(taddr, tlen)
    rows = parse_table(raw, is64)
    if not table_ok(rows):
        rows = parse_table(raw, not is64)
    if not table_ok(rows):
        open(os.path.join(outdir, 'memory_table.bin'), 'wb').write(raw)
        die('could not understand the memory table (saved memory_table.bin - send it to me).')

    print('\nregions the device offers:')
    for pref, base, length, desc, name in rows:
        print('  %-20s %-20s base=0x%x  size=%d KB  save_pref=%d' % (name, desc, base, length // 1024, pref))

    saved = []
    for pref, base, length, desc, name in rows:
        if length == 0:
            continue
        if length > maxbytes:
            print('skip %s (%d MB > --max-mb)' % (name, length // (1024 * 1024)))
            continue
        path = os.path.join(outdir, name or ('region_%x.bin' % base))
        print('dumping %s ...' % name)
        done, t0 = 0, time.time()
        try:
            with open(path, 'wb') as f:
                while done < length:
                    n = min(chunk, length - done)
                    f.write(mem_read(base + done, n))
                    done += n
                    if (done // chunk) % 4096 == 0:
                        print('   %s: %d%%  (%ds)' % (name, done * 100 // length, time.time() - t0))
        except Exception as e:
            print('   stopped: %s (kept %d bytes)' % (e, done))
        else:
            print('   %s done, %d bytes' % (name, done))
        saved.append(path)

    try:
        ser.write(struct.pack('<2I', CMD_RESET, 8))
    except Exception:
        pass

    if '--no-scan' not in argv and 'no-scan' not in opts:
        print('\nsearching the dump for crash messages ...')
        lines, seen = [], set()
        for path in saved:
            scan_dump(path, lines, seen)
            if len(lines) > 20000:
                break
        outp = os.path.join(outdir, 'interesting.txt')
        with open(outp, 'w', encoding='utf-8') as f:
            f.write('\n'.join(lines[:20000]))
        print('wrote %s (%d lines). Send me this file.' % (outp, len(lines)))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
