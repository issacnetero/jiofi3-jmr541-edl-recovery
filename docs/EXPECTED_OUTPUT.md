# What a good run looks like

Outputs from the tested unit (a different unit will have different page counts).

## `fhflash.py COMx verify nand_full.bin` on a healthy-but-modified unit
```
Firehose is running.
== sbl
   sbl -> OK (identical)
== mibib
   mibib -> OK (identical)
== efs2
   efs2 -> DIFFERENT: 505 of 5760 pages (first at page 0)
...
----- summary -----
sbl        OK (identical)
efs2       DIFFERENT: 505 of 5760 pages (first at page 0)
foxusr     DIFFERENT: 13 of 5184 pages (first at page 350)
```
`DIFFERENT` for `efs2`, `foxusr`, `foxcal`, `foximg` is normal: the running system writes to them.

## The recovery write (blank pages left erased)
```
Will ERASE and REWRITE: efs2, scrub, modem, modem_bak, sec, misc, fota, fwinfo, recoveryfs, cache, foxusr, foxcal, foximg, system
  !! efs2       holds IMEI / modem settings
  !! foxcal     holds calibration
Firehose is running.
== system
    system: wrote 11839 pages, left 8129 blank pages erased  (6s)
   system -> OK (identical)
...
----- summary -----
system     OK (identical)
device reset requested.
```
Every summary line must say `OK (identical)`. If one does not, do not boot-test; re-enter 9008 and write that partition again.

## The RAM dump tool (`ramdump.py`) in 900E mode
```
memory table at 0x…, 416 bytes (32-bit)

regions the device offers:
  OCIMEM.BIN  CODERAM.BIN  DATARAM.BIN  MSGRAM.BIN  PMIC_PON.BIN  RST_STAT.BIN  DDRCS0.BIN (131072 KB)  load.cmm
dumping DDRCS0.BIN ...
wrote dump1\interesting.txt
```
Do not publish `DDRCS0.BIN` or the whole dump folder.
