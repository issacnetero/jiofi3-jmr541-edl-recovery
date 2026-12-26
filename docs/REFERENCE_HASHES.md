# Reference MD5 hashes

Use these to check that the partition images you downloaded are the ones this guide was tested with.
Hashes cover the full partition size (including the blank tail). Device-specific partitions (`efs2`, `foxnv`, `nvram`, `foxusr`, `foxcal`, `sec`, `misc`) are deliberately left out.

* **v3.10** = files from the community repo https://github.com/sheikhshahnawaz41299/JIOFI-3-JMR541-Firmware (2017 kernel build).
* **newer build** = what was on the tested unit before recovery (kernel built 22 Sep 2021; owner reported "3.16").

| Partition | v3.10 (repo file) | newer build (device dump) |
|---|---|---|
| `sbl` | `a5751a729903df375cb597d11a9e1fac` | `d5be184013f8c4b37ccb83c59eb86aab` |
| `tz` | `82516d5d977ac0b3cd26bdb09cb11d88` | `261aeaf6dd1ac9562b27b15e99d599c4` |
| `rpm` | `756c82f164bcb9b7ba2c02a9a964f448` | `8fa02a2c88739298a567a0c693128197` |
| `aboot` | `a1be1ee42007e0dce3b7797c103cec83` | `f63349976581d8305f12c699b3221ff1` |
| `aboot_bak` | `a1be1ee42007e0dce3b7797c103cec83` | `f63349976581d8305f12c699b3221ff1` |
| `boot` | `e294b203bcc444b525b34e547e4a7877` | `d604e55faa83b696bab629b87f3131dd` |
| `modem` | `a7a46cd620d7ed9219dc4391516ae465` | `e8c3de81093a2aa7142db899fabc62f5` |
| `modem_bak` | `a041ac89b11fe1e752290c13aabaf86a` | `6050d1e51db85bdd21e02267ede1cc4d` |
| `recovery` | `e294b203bcc444b525b34e547e4a7877` | `d604e55faa83b696bab629b87f3131dd` |
| `recoveryfs` | `6bf535320ef0c74d20a6a8083ddcf273` | `470faad075d4a667a31302f28cb161b1` |
| `foximg` | `1689b093acb5b80e0ce99dae6c66b6e8` | `01a4ca52df61fc5c8c4c64e8b3f18b07` |
| `system` | `f29a98dec9ede0085efdf462310d3110` | `1dd4f1034eb1eff64f601d2b765379d7` |
