# JioFi 3 (JMR541) – recovering a "dead" unit over EDL with open-source Python tools

A step-by-step record of how a JioFi 3 **JMR541** that stayed on a steady red LED (after trying an
unlock app) was brought back to life without any proprietary tool. It uses the chip's built-in
Qualcomm download mode (EDL, USB ID `05c6:9008`), a public programmer file, and two small Python
scripts that **read back everything they write**.

> **Tested on one unit only** (Foxconn `MIFI4 MAIN REV1-5-A` board, Windows 11, Python 3.14).
> Your board revision may differ. You do everything here at your own risk.
> This is a repair/learning guide, not an unlock or IMEI tool. **Never change or copy an IMEI.**

![EDL test pad](images/edl-pad-location.jpg)

---

## 1. The short version (TL;DR)

| Finding | Detail |
|---|---|
| The chip | Qualcomm MDM9x07 family, hardware ID `0x000480e1`, NAND `FMND2G08S3D` (256 MB, 2 KB pages) |
| How to get in | Short the **unlabelled round pad between `TPX308` and `TPX719`** to ground while plugging in USB (battery out). The PC then shows **Qualcomm HS-USB QDLoader 9008** |
| What works | Upload a firehose programmer (`…_fhprg_9x07.mbn`), then read, erase and program the NAND over the COM port |
| The trap | **Never program pages that are all `0xFF`.** If you do, Linux reports `ECC error` when it later reads them and the kernel panics while mounting the root file system. That looks exactly like a dead device |
| The fix | Erase the partition, write only pages that hold data, read everything back and compare |
| Result | Device boots, Wi-Fi and the SIM/network work again (on the v3.10 firmware set) |

---

## 2. What the LEDs and USB IDs mean here

| What you see | What it is |
|---|---|
| All three LEDs steady red, no USB device | Firmware does not reach a working state |
| `05c6:9008` "QDLoader 9008" | Chip's boot ROM download mode (EDL). You can read/write flash. Entered with the test pad |
| `05c6:900e` "Diagnostics 900E" **that appears by itself** | In our case this was a **crash dump**: the device booted, crashed, and waits for a PC to read RAM (Sahara memory-debug mode, HELLO `mode = 2`) |

Both modes speak Qualcomm's **Sahara** protocol. 9008 asks for a programmer file; 900E offers a RAM dump.
Each plug-in allows **one** session. If a tool says `device went quiet`, unplug, re-enter the mode and retry.

---

## 3. What you need

**Hardware**
- JMR541 (open the case with a plastic pry tool; the battery must be out)
- Fine tweezers or a thin wire for the pad, a micro-USB **data** cable, a PC USB 2.0 port (rear ports are best)

**Software (Windows)**
- Python 3 and `pip install pyserial`
- Qualcomm **QDLoader 9008** USB driver (Windows listed ours as "Lenovo Connect QDLoader 9008", which is the Qualcomm driver)
- The firehose programmer: clone https://github.com/bkerler/edl and run `git submodule update --init --recursive`
  (this pulls https://github.com/bkerler/Loaders). We used
  `Loaders/qualcomm/factory/mdm9x07/000480e100000000_cc3153a80293939b_fhprg_9x07.mbn`
- Firmware images for your model: see https://github.com/sheikhshahnawaz41299/JIOFI-3-JMR541-Firmware
  (v3.10). Check them against [`docs/REFERENCE_HASHES.md`](docs/REFERENCE_HASHES.md)

This repository contains **no firmware and no programmer files**: they belong to their authors.

**Folder layout used below** (Desktop; copy the three scripts from this repo's `tools/` folder into `Desktop/jio`):
```
Desktop/jio/                 <- you work here; fhflash.py, ramdump.py, chipid.py go here
Desktop/jio/JIOFI-3-JMR541-Firmware-main/   <- firmware images (*.img)
Desktop/edl/Loaders/...      <- bkerler/edl (only the Loaders folder is used)
```
`fhflash.py` finds the programmer at `~/Desktop/edl/Loaders/qualcomm/factory/mdm9x07/*fhprg_9x07.mbn`.
Use another place with `set FH_LOADER=C:\path\to\file.mbn` (cmd) or `$env:FH_LOADER="C:\path\file.mbn"` (PowerShell).

> **cmd or PowerShell?** All commands below work in both. Do **not** paste PowerShell here-strings or
> `cd` lines into a `.py` file; save the scripts from this repo instead.

---

## 4. Step by step

### Step 1 – Enter EDL (9008)
1. Unplug USB, remove the battery (and SIM/microSD).
2. Hold the unlabelled round pad between `TPX308` and `TPX719` against ground (USB connector shell or battery negative contact; a thin soldered wire is the most reliable).
3. While holding, plug in USB. Hold about 3–5 seconds, then release.
4. Device Manager → Ports must show **QDLoader 9008 (COMx)**. Note `COMx`. The red LEDs go off.

No port? Try another cable and port, check the pad contact, and in Device Manager use *View → Show hidden devices* and uninstall stale 9008/900E entries.
The pad forces the chip's boot ROM into EDL **regardless of what is in flash**, so no 9008 means a contact, cable, USB or power problem, not a firmware problem.

### Step 2 – Identify the chip (read-only)
```
python chipid.py COMx
```
It prints the chip `serial` (do not publish it) and `hwid` lines. For the tested unit the hardware ID is `0x000480e1` and a loader named `000480e1…` exists in `Loaders/qualcomm/factory/mdm9x07/`. Re-enter 9008 afterwards (one session per plug-in).

### Step 3 – Back up the whole flash first
```
python fhflash.py COMx dump nand_full.bin
```
Takes about a minute and saves 268,435,456 bytes. **Keep this file private**: it contains your IMEI, MAC address and calibration. It is also what lets you undo everything.

### Step 4 – (Optional) find out why it crashes
Unplug, **remove the pad short**, plug USB in without it. If a `Diagnostics 900E` port appears by itself:
```
python ramdump.py COM9 dump1
```
It reads RAM (about 130 MB, read-only) and writes `dump1\interesting.txt` with the crash-related text. On the tested unit it contained:
```
ubi0: attached mtd23 (name "system", size 39 MiB)
ubi0: good PEBs: 312, bad PEBs: 0, corrupted PEBs: 0
ubi0 error: ubi_io_read: error -74 (ECC error) while reading 126976 bytes from PEB 276:4096, read 67584 bytes
```
followed by a kernel panic and a reboot back into the 900E crash-dump state.
Block 276's first **blank** page was exactly where the read failed.

### Step 5 – Compare what is on the chip with a reference
Re-enter 9008, then:
```
python fhflash.py COMx verify nand_full.bin
python fhflash.py COMx verify JIOFI-3-JMR541-Firmware-main
```
Each partition prints `OK (identical)` or `DIFFERENT: n of m pages`. Differences in `efs2`, `foxusr`, `foxcal`, `foximg` are normal after the device has run (they are written at run time).

### Step 6 – Restore
Rules that mattered:
1. **Do not touch the boot chain** (`sbl`, `tz`, `rpm`, `aboot`, `aboot_bak`, `boot`, `recovery`) unless you have proof it is broken. On our unit it was fine: the kernel started.
2. **Keep your own** `mibib`, `efs2`, `foxnv`, `foxcal`, `nvram` (device identity and calibration). Take them from *your* backup, never from someone else's.
3. **Use one consistent firmware set** for everything else (do not mix versions).
4. `fhflash.py` erases a partition and programs **only non-blank pages**, then reads back and compares.

The command that recovered the unit (re-enter 9008 first):
```
python fhflash.py COMx write JIOFI-3-JMR541-Firmware-main modem,modem_bak,system,recoveryfs,foximg,foxusr,cache,fwinfo,scrub,sec,fota,misc nand_full.bin efs2,foxcal --yes --reset
```
Every line of the summary must read `OK (identical)`. It prints e.g. `system: wrote 11839 pages, left 8129 blank pages erased`.

### Step 7 – First boot
Unplug USB, **remove the pad short**, insert the battery and charge it for a few minutes (flat cells look like dead units). Press and hold Power for 3–5 seconds. The Wi-Fi LED comes on and the hotspot appears.

---

## 5. Troubleshooting

| Symptom | Meaning / action |
|---|---|
| `No fresh HELLO` / `Sahara: device went quiet` | The chip allows one session per plug-in. Unplug, re-enter 9008, run once |
| No `QDLoader 9008` after the short | Contact problem. Different ground point, hold longer, other cable/port, other PC |
| COM number changed | Normal after every re-plug. Read it from Device Manager each time |
| `python: can't open file 'fhflash.py'` | You are in the wrong folder. `cd` into the folder that contains it |
| `edl.py --serial` hangs at `Mode detected: sahara` | Happened here: it never uploaded the loader. The scripts in `tools/` talk to the COM port directly and worked |
| Zadig/libusb route did nothing | Also true here (Windows 11). Reinstall the Qualcomm driver if you switched |
| Kernel panic, `ECC error` in the dump | Blank pages were programmed. Re-write with the current `fhflash.py` |
| All LEDs red again | Re-run Step 4; the dump names the failing step |

---

## 6. What we do **not** know

- What the unlock app changed on the original (newer) firmware. We backed it up, but the **recovered unit runs the v3.10 firmware set**, not the original.
- Whether other board revisions use the same pad.
- `mibib.img` and `efs2.img` in the community repo are 0 bytes, so those two cannot be restored from it. Use your own backup.

---

## 7. Privacy and legal

- Never publish `nand_full.bin`, `efs2`, `foxnv`, `nvram`, `foxcal`, `foxusr`, `sec`, a RAM dump, or photos/logs showing IMEI, MAC, serial or Wi-Fi passwords.
- The firmware and programmer files are other people's work. Link to them; do not re-upload.
- Changing an IMEI is illegal in many countries. Nothing here touches it.
- This guide comes with **no warranty**. I am not a lawyer.

## 8. Credits
- **bkerler** – `edl` and `Loaders` (https://github.com/bkerler/edl, https://github.com/bkerler/Loaders)
- **sheikhshahnawaz41299** – v3.10 firmware set
- The XDA thread author of the unlock app that started this

## More documentation
- [How it works](docs/HOW_IT_WORKS.md) · [Troubleshooting](docs/TROUBLESHOOTING.md) · [Expected output](docs/EXPECTED_OUTPUT.md)
- [Partition table](docs/PARTITION_TABLE.md) · [Reference hashes](docs/REFERENCE_HASHES.md)

## Tested units
| Board marking | Result | Reported by |
|---|---|---|
| FOXCONN MIFI4 MAIN REV1-5-A | Recovered (v3.10 firmware set) | @issacnetero |

Tried it? Please open a **Unit report** issue.
