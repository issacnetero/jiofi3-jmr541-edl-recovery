#!/usr/bin/env python3
"""
fhflash.py - verify / restore JioFi JMR541 (MDM9x07, FMND2G08S3D NAND) over EDL 9008.

  python fhflash.py COM11 dump   OUT.bin
  python fhflash.py COM11 verify SRC [parts]
  python fhflash.py COM11 write  SRC parts [SRC2 parts2 ...] [--yes] [--reset]

dump   : read the whole 256 MB flash into OUT.bin (your backup - keep it PRIVATE, it holds your IMEI/MAC).
SRC   = a full 256 MB dump (e.g. nand_full.bin)  OR  a folder holding <name>.img files
parts = comma list (boot,system,...) or "all" (every partition that SRC has real data for)

verify : reads the partitions from the device and compares them with SRC. Writes nothing.
write  : erase + program each listed partition, then READS IT BACK and compares.
         Pages that are all 0xFF are NOT programmed (they stay erased). Programming blank
         pages makes Linux report "ECC error" when it reads them - that is what stopped the
         v3.10 kernel from mounting its root file system.
         You may give several "SRC parts" pairs, e.g. the repo folder for most partitions and
         nand_full.bin for efs2,foxcal.
"""
import glob, os, re, struct, sys, time

SECT = 2048
BLOCK = 131072
CHUNK = 256            # sectors per read/program command (512 KB)

# name, first block, number of blocks  (taken from this unit's MIBIB table)
PARTS = [
    ('sbl', 0, 10), ('mibib', 10, 10), ('efs2', 20, 90), ('foxnv', 110, 18),
    ('tz', 128, 8), ('rpm', 136, 4), ('aboot', 140, 6), ('aboot_bak', 146, 6),
    ('boot', 152, 57), ('scrub', 209, 33), ('modem', 242, 304), ('modem_bak', 546, 304),
    ('sec', 850, 4), ('misc', 854, 9), ('recovery', 863, 57), ('fota', 920, 3),
    ('fwinfo', 923, 5), ('recoveryfs', 928, 312), ('cache', 1240, 3), ('nvram', 1243, 9),
    ('foxusr', 1252, 81), ('foxcal', 1333, 71), ('foximg', 1404, 332), ('system', 1736, 312),
]
PART = {n: (s, l) for n, s, l in PARTS}
RISKY = {
    'sbl': 'first-stage bootloader', 'mibib': 'partition table', 'tz': 'TrustZone',
    'rpm': 'power manager firmware', 'aboot': 'bootloader', 'aboot_bak': 'bootloader backup',
    'efs2': 'IMEI / modem settings', 'foxcal': 'calibration', 'foxnv': 'NV settings',
    'nvram': 'NV settings',
}
LOADER_GLOB = os.environ.get(
    'FH_LOADER',
    os.path.expanduser('~/Desktop/edl/Loaders/qualcomm/factory/mdm9x07/*fhprg_9x07.mbn'))


# ----------------------------------------------------------------- source images
class Source:
    def __init__(self, path):
        self.path = path
        self.is_dir = os.path.isdir(path)
        if not self.is_dir and os.path.getsize(path) != 2048 * BLOCK:
            sys.exit('%s is not a 268435456-byte full dump and not a folder.' % path)

    def get(self, name):
        s, l = PART[name]
        size = l * BLOCK
        if self.is_dir:
            p = os.path.join(self.path, name + '.img')
            if not os.path.isfile(p) or os.path.getsize(p) == 0:
                return None
            data = open(p, 'rb').read()
            if len(data) > size:
                sys.exit('%s is larger (%d) than the partition (%d).' % (p, len(data), size))
            return data + b'\xff' * (size - len(data))
        with open(self.path, 'rb') as f:
            f.seek(s * BLOCK)
            return f.read(size)


# ---------------------------------------------------------------------- Sahara
def upload_loader(ser, fw):
    def rd(n):
        b = bytearray()
        while len(b) < n:
            c = ser.read(n - len(b))
            if not c:
                break
            b.extend(c)
        return bytes(b)

    ser.timeout = 3
    ser.read(48)   # a fresh chip may or may not send HELLO first; both are fine
    ser.write(struct.pack('<12I', 2, 0x30, 2, 1, 0, 0, 0, 0, 0, 0, 0, 0))
    while True:
        hdr = rd(8)
        if len(hdr) < 8:
            sys.exit('Sahara: device went quiet. Re-enter 9008 (unplug, short pad, plug) and retry.')
        cmd, ln = struct.unpack('<2I', hdr)
        body = rd(ln - 8)
        if cmd == 3:
            _, off, n = struct.unpack('<3I', body[:12]); ser.write(fw[off:off + n])
        elif cmd == 0x12:
            _, off, n = struct.unpack('<3Q', body[:24]); ser.write(fw[off:off + n])
        elif cmd == 4:
            _, st = struct.unpack('<2I', body[:8])
            if st:
                sys.exit('Sahara: loader rejected (status %d).' % st)
            ser.write(struct.pack('<2I', 5, 8))
        elif cmd == 6:
            return
        else:
            sys.exit('Sahara: unexpected packet %d' % cmd)


# -------------------------------------------------------------------- Firehose
RESP = re.compile(rb'<response value="(ACK|NAK)"([^>]*?)/>\s*</data>')


class Firehose:
    def __init__(self, ser):
        self.s = ser
        self.buf = bytearray()
        ser.timeout = 0.5

    def _fill(self):
        c = self.s.read(max(1, self.s.in_waiting))
        if c:
            self.buf.extend(c)
        return bool(c)

    def wait_resp(self, timeout, what):
        end = time.time() + timeout
        while True:
            m = RESP.search(self.buf)
            if m:
                before = bytes(self.buf[:m.start()])
                del self.buf[:m.end()]
                if m.group(1) == b'NAK':
                    raise RuntimeError('NAK during %s:\n%s' % (what, before.decode(errors='replace')))
                return m.group(2).decode(errors='replace')
            if time.time() > end:
                raise TimeoutError('no reply during %s' % what)
            self._fill()

    def send(self, xml):
        self.s.write(xml.encode())

    def configure(self):
        self.send('<?xml version="1.0" ?><data><configure MemoryName="nand" Verbose="0" '
                  'AlwaysValidate="0" MaxPayloadSizeToTargetInBytes="16384" '
                  'ZlpAwareHost="1" SkipStorageInit="0" /></data>')
        self.wait_resp(15, 'configure')

    def erase(self, start, count):
        self.send('<?xml version="1.0" ?><data><erase SECTOR_SIZE_IN_BYTES="%d" PAGES_PER_BLOCK="64" '
                  'num_partition_sectors="%d" physical_partition_number="0" start_sector="%d" />'
                  '</data>' % (SECT, count, start))
        self.wait_resp(180, 'erase')

    def program(self, start, payload):
        n = len(payload) // SECT
        self.send('<?xml version="1.0" ?><data><program SECTOR_SIZE_IN_BYTES="%d" PAGES_PER_BLOCK="64" '
                  'num_partition_sectors="%d" physical_partition_number="0" start_sector="%d" />'
                  '</data>' % (SECT, n, start))
        self.wait_resp(20, 'program (start)')
        for i in range(0, len(payload), 16384):
            self.s.write(payload[i:i + 16384])
        self.wait_resp(60, 'program (data)')

    def read(self, start, n):
        self.send('<?xml version="1.0" ?><data><read SECTOR_SIZE_IN_BYTES="%d" '
                  'num_partition_sectors="%d" physical_partition_number="0" start_sector="%d" />'
                  '</data>' % (SECT, n, start))
        self.wait_resp(20, 'read (start)')
        need = n * SECT
        end = time.time() + 60
        while len(self.buf) < need:
            if time.time() > end:
                raise TimeoutError('no data during read')
            self._fill()
        data = bytes(self.buf[:need])
        del self.buf[:need]
        self.wait_resp(20, 'read (end)')
        return data

    def reset(self):
        self.send('<?xml version="1.0" ?><data><power value="reset" /></data>')
        try:
            self.wait_resp(10, 'reset')
        except Exception:
            pass


# ------------------------------------------------------------------- operations
def compare(dev, want):
    """returns number of differing 2 KB pages and the first differing page index"""
    bad, first = 0, None
    for i in range(0, len(want), SECT):
        if dev[i:i + SECT] != want[i:i + SECT]:
            bad += 1
            if first is None:
                first = i // SECT
    return bad, first


def read_part(fh, name):
    s, l = PART[name]
    start, total = s * BLOCK // SECT, l * BLOCK // SECT
    out = bytearray()
    done = 0
    while done < total:
        n = min(CHUNK, total - done)
        out.extend(fh.read(start + done, n))
        done += n
    return bytes(out)


def blank_page(data, i):
    return data[i * SECT:(i + 1) * SECT] == b'\xff' * SECT


def write_part(fh, name, data):
    """Erase the partition, then program only the pages that hold data."""
    s, l = PART[name]
    start, total = s * BLOCK // SECT, l * BLOCK // SECT
    fh.erase(start, total)
    t0 = last = time.time()
    written = skipped = 0
    i = 0
    while i < total:
        if blank_page(data, i):
            skipped += 1
            i += 1
            continue
        j = i
        while j < total and j - i < CHUNK and not blank_page(data, j):
            j += 1
        fh.program(start + i, data[i * SECT:j * SECT])
        written += j - i
        i = j
        if time.time() - last > 2:
            last = time.time()
            print('    %s: %d%%  (%ds)' % (name, i * 100 // total, last - t0))
    print('    %s: wrote %d pages, left %d blank pages erased  (%ds)' % (
        name, written, skipped, time.time() - t0))


def verify_part(fh, name, want):
    dev = read_part(fh, name)
    bad, first = compare(dev, want)
    pages = len(want) // SECT
    if bad == 0:
        return True, 'OK (identical)'
    blank = dev.count(b'\xff') == len(dev)
    return False, 'DIFFERENT: %d of %d pages%s (first at page %d)' % (
        bad, pages, ', device area is ERASED/blank' if blank else '', first)


def dump_all(fh, outpath):
    total = 2048 * BLOCK // SECT
    done, t0 = 0, time.time()
    with open(outpath, 'wb') as f:
        while done < total:
            n = min(CHUNK, total - done)
            f.write(fh.read(done, n))
            done += n
            if done % (CHUNK * 64) == 0 or done == total:
                print('  dump: %d%%  (%ds)' % (done * 100 // total, time.time() - t0))
    print('saved %s (%d bytes)' % (outpath, os.path.getsize(outpath)))


def connect(port):
    import serial
    loaders = glob.glob(LOADER_GLOB)
    if not loaders:
        sys.exit('Loader not found: ' + LOADER_GLOB)
    fw = open(loaders[0], 'rb').read()
    ser = serial.Serial(port, 115200, timeout=3)
    upload_loader(ser, fw)
    time.sleep(1.5)
    ser.timeout = 1
    ser.read(4096)
    fh = Firehose(ser)
    fh.configure()
    print('Firehose is running.')
    return fh


def main(argv):
    args = [a for a in argv if not a.startswith('--')]
    flags = {a for a in argv if a.startswith('--')}
    if len(args) >= 3 and args[1] == 'dump':
        if os.path.exists(args[2]):
            sys.exit('%s already exists - choose another name so a backup is never overwritten.' % args[2])
        dump_all(connect(args[0]), args[2])
        return 0
    if len(args) < 3 or args[1] not in ('verify', 'write'):
        print(__doc__); return 1
    port, mode = args[0], args[1]
    rest = args[2:]
    pairs = []
    k = 0
    while k < len(rest):
        if k + 1 < len(rest):
            pairs.append((rest[k], rest[k + 1])); k += 2
        elif mode == 'verify':
            pairs.append((rest[k], 'all')); k += 1
        else:
            sys.exit('write needs an explicit partition list (or "all") after each source.')

    data = {}
    for srcpath, sel in pairs:
        src = Source(srcpath)
        names = [n for n, _, _ in PARTS] if sel == 'all' else sel.split(',')
        for n in names:
            if n not in PART:
                sys.exit('unknown partition "%s"' % n)
            if n in data:
                sys.exit('partition "%s" is listed twice' % n)
            d = src.get(n)
            if d is None:
                print('skip %-10s (no data in %s)' % (n, srcpath))
            else:
                data[n] = d
    names = [n for n, _, _ in PARTS if n in data]
    if not names:
        sys.exit('nothing to do.')

    if mode == 'write':
        print('\nWill ERASE and REWRITE:', ', '.join(names))
        for n in names:
            if n in RISKY:
                print('  !! %-10s holds %s' % (n, RISKY[n]))
        if '--yes' not in flags:
            if input('\nType YES to continue: ').strip() != 'YES':
                sys.exit('cancelled.')

    fh = connect(port)
    results = {}
    for n in names:
        print('== %s' % n)
        if mode == 'write':
            write_part(fh, n, data[n])
        ok, msg = verify_part(fh, n, data[n])
        results[n] = (ok, msg)
        print('   %s -> %s' % (n, msg))

    print('\n----- summary -----')
    for n in names:
        print('%-10s %s' % (n, results[n][1]))
    if mode == 'write' and '--reset' in flags:
        fh.reset()
        print('device reset requested.')
    return 0 if all(v[0] for v in results.values()) else 2


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
