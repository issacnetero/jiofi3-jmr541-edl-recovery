# Troubleshooting

All entries below happened during the recovery of the tested unit unless marked otherwise.

| Message / symptom | What it means | What to do |
|---|---|---|
| `could not open port 'COM9': FileNotFoundError` | That COM port does not exist in the current USB mode | Re-read the port number in Device Manager. 9008 and 900E are different ports |
| `device refused (END_IMAGE_TRANSFER): 0d0000001b000000` (ramdump.py) | You ran the RAM-dump tool while the device was in **9008** | Unplug, remove the pad short, plug in again, wait for the 900E port |
| `No fresh HELLO` / `Sahara: device went quiet` | The chip's single Sahara session was already used | Unplug, short the pad, plug in, run once |
| `Sahara: loader rejected (status …)` | Programmer does not match the chip | Run `chipid.py`, pick the loader whose name starts with the printed ID |
| `NAK during erase/program` | Wrong offsets, wrong programmer, or a stale session | Re-enter 9008 and retry; check the partition name |
| No `QDLoader 9008` after shorting the pad | Contact, cable, port or power problem | Re-seat the short on the pad, other ground point, other cable/port/PC; the pad does not depend on flash |
| `Unknown USB Device (Port Reset Failed)` | USB attach failed (seen after many repeated sessions) | Unplug, remove battery 30 s, other port/cable, uninstall the failed device in Device Manager |
| Two entries, 9008 and 900E, status *Unknown* | Stale device entries | Device Manager → View → Show hidden devices → uninstall them, replug |
| Charging LED works but the device never starts | Not a charging fault. In our case the kernel panicked at boot | Run `ramdump.py` and read `interesting.txt` |
| `edl.py --serial …` hangs after `Mode detected: sahara` | Happened here; the tool never sent the programmer | Use the scripts in `tools/`, which talk to the COM port directly |
| Zadig/libusb route does nothing | Also happened here | Reinstall the Qualcomm 9008 driver so the COM port returns |
| `SyntaxError` on line 1 of a `.py` file (`cd C:\…`) | A shell command was pasted into the script | Download the script from the repo instead of re-typing it |
| `Set-Location : A positional parameter cannot be found` | `cd /d` is cmd syntax, not PowerShell | Use `cd C:\path` in PowerShell, `cd /d C:\path` in cmd |
| `python -c "…"` multi-line blocks fail in cmd | cmd does not accept line breaks inside quotes | Put the code in a `.py` file |
| Wi-Fi LED never lights after a restore | Boot still failing | Re-enter 900E and dump RAM (README Step 4) |
