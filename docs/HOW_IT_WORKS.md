# How the recovery works (and why the first attempts failed)

This page explains the ideas behind the commands in the README. Statements marked *(observed)* were seen
on the tested unit; statements marked *(inferred)* are our best explanation, not something we measured.

## 1. Boot chain
Chip boot ROM → `sbl` → `rpm` / `tz` → bootloader `aboot` → Linux kernel (`boot`) → root file system
(`system`, a UBIFS volume inside a UBI container on raw NAND). *(observed from the RAM dump: the kernel
started, attached the `system` UBI volume, then failed while mounting it)*

## 2. EDL (9008): the way in that never depends on flash
Shorting the test pad while USB is plugged in makes the **boot ROM** start Qualcomm's download mode
(`05c6:9008`). The boot ROM is part of the chip, so this works even if every flash partition is garbage.
That is why "no 9008 with the pad shorted" is a contact/cable/power problem, not a firmware problem.

## 3. Sahara and Firehose
1. **Sahara** is the first-stage protocol. The chip asks the PC for a *programmer* image; the PC sends it.
2. The programmer (`…_fhprg_9x07.mbn`) runs in RAM and speaks **Firehose**, a small XML protocol with
   `configure`, `read`, `erase`, `program` and `power` commands.
3. One Sahara session is allowed per plug-in. That is why the tools say "re-enter 9008" so often.
4. Programmer files are signed per chip family; the file name starts with the chip's hardware ID
   (here `000480e1…`), which `tools/chipid.py` prints.

## 4. NAND, UBI and the "blank page" trap
- The flash is raw NAND: 2048-byte pages, 64 pages per 128 KB block, 2048 blocks.
- Most partitions here are **UBI** images. A UBI block starts with data and usually ends with unused pages
  that are all `0xFF` (erased).
- *(observed)* `fhflash.py` verified every earlier write byte-for-byte, so the bytes were right.
- *(observed)* The kernel then failed with `ubi_io_read: error -74 (ECC error)` at exactly the first blank page
  of a block it was reading, and panicked.
- *(inferred)* Programming a page of all `0xFF` through the programmer stores ECC data for it, so the NAND
  controller no longer sees an erased page, and Linux's driver reports an ECC error when it reads it.
  Leaving those pages **erased** avoids it. The fix working on the tested unit is the evidence for this.

Rule: **erase, then program only pages that contain data, then read back and compare.**

## 5. The 900E crash-dump state
When the kernel panics the device reboots into Qualcomm "memory debug" mode: USB ID `05c6:900e`, and the
Sahara HELLO packet has `mode = 2`. A PC can then read RAM. `tools/ramdump.py` does that (read-only) and searches
the 128 MB DDR image for readable crash text. The kernel log buffer is in that RAM, which is how the
`ECC error` lines were found.

## 6. What this does not tell you
- What the unlock app originally changed on the newer firmware.
- Whether other board revisions use the same test pad or the same partition layout.
