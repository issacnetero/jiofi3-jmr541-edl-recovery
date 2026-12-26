# JMR541 NAND partition table

NAND: FMND2G08S3D, 256 MB, 2048-byte pages, 64 pages per block (128 KB), 2048 blocks, 0 bad blocks on the tested unit.
The table was read from the MIBIB partition. Offsets are byte offsets into the raw flash (what `fhflash.py dump` produces).

| # | Name | Start block | Blocks | Byte offset | Size | Role |
|---|---|---|---|---|---|---|
| 0 | `sbl` | 0 | 10 | `0x00000000` | 1280 KB | first-stage bootloader |
| 1 | `mibib` | 10 | 10 | `0x00140000` | 1280 KB | NAND partition table |
| 2 | `efs2` | 20 | 90 | `0x00280000` | 11520 KB | modem EFS (IMEI, radio settings) - DEVICE-SPECIFIC |
| 3 | `foxnv` | 110 | 18 | `0x00dc0000` | 2304 KB | Foxconn NV data - device-specific |
| 4 | `tz` | 128 | 8 | `0x01000000` | 1024 KB | TrustZone |
| 5 | `rpm` | 136 | 4 | `0x01100000` | 512 KB | power-manager firmware |
| 6 | `aboot` | 140 | 6 | `0x01180000` | 768 KB | bootloader (fastboot/LK) |
| 7 | `aboot_bak` | 146 | 6 | `0x01240000` | 768 KB | bootloader backup |
| 8 | `boot` | 152 | 57 | `0x01300000` | 7296 KB | Linux kernel + initramfs (Android boot image) |
| 9 | `scrub` | 209 | 33 | `0x01a20000` | 4224 KB | NAND scrub area |
| 10 | `modem` | 242 | 304 | `0x01e40000` | 38912 KB | modem firmware (UBI) |
| 11 | `modem_bak` | 546 | 304 | `0x04440000` | 38912 KB | modem firmware backup (UBI) |
| 12 | `sec` | 850 | 4 | `0x06a40000` | 512 KB | secure-boot data |
| 13 | `misc` | 854 | 9 | `0x06ac0000` | 1152 KB | boot-mode flags (blank on this unit) |
| 14 | `recovery` | 863 | 57 | `0x06be0000` | 7296 KB | recovery kernel (same image as boot on this unit) |
| 15 | `fota` | 920 | 3 | `0x07300000` | 384 KB | FOTA update area |
| 16 | `fwinfo` | 923 | 5 | `0x07360000` | 640 KB | firmware info |
| 17 | `recoveryfs` | 928 | 312 | `0x07400000` | 39936 KB | recovery root file system (UBI) |
| 18 | `cache` | 1240 | 3 | `0x09b00000` | 384 KB | cache |
| 19 | `nvram` | 1243 | 9 | `0x09b60000` | 1152 KB | NV RAM data - device-specific |
| 20 | `foxusr` | 1252 | 81 | `0x09c80000` | 10368 KB | Foxconn user settings (UBI) - DEVICE-SPECIFIC |
| 21 | `foxcal` | 1333 | 71 | `0x0a6a0000` | 9088 KB | Foxconn calibration (UBI) - DEVICE-SPECIFIC |
| 22 | `foximg` | 1404 | 332 | `0x0af80000` | 42496 KB | Foxconn images / web UI (UBI) |
| 23 | `system` | 1736 | 312 | `0x0d900000` | 39936 KB | root file system (UBIFS inside UBI) |

Total: 2048 blocks (the table covers the whole chip).
