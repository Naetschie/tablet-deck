# Tablet setup: Lenovo Tab M10 HD (TB-X505F) → LineageOS GSI

<img src="bilder/flaggen/gb.svg" alt="" width="20"> **English** · <img src="bilder/flaggen/de.svg" alt="" width="20"> [Deutsch](tablet-setup.md)

Log of all steps on the tablet so that they can be repeated.
Downloads are in `tools/firmware/` (not in Git).

## Initial state (2026-11-12)
| | |
|---|---|
| Model | TB-X505F (EEA), SoC msm8937/SDM429, 2 GB RAM, kernel 4.9.205 |
| Firmware | `TB-X505F_S001149_221115_ROW`, Android 10 (QKQ1.191224.003) |
| Partitions | A-only, system-as-root, Treble yes, VNDK 29. `system` ≈ 3.9 GiB, `vendor` ≈ 1.5 GiB |
| Bootloader | locked, OEM unlocking in developer options **on** (`sys.oem_unlock_allowed=1`) |
| Battery | about 75 % remaining capacity (estimated from the charge counter) |

## Chosen
- **System:** LineageOS 23.2 GSI (Android 16), MisterZtr, variant **VANILLA-EXT4** (without Google).
  EROFS does not work (needs kernel ≥ 5.4, VNDK 29 is removed there).
  Source: https://github.com/MisterZtr/LineageOS_gsi/releases
- **vbmeta:** self-made with `scripts/make_vbmeta_disabled.py` (empty, flags=3 = verification off).
- **No TWRP needed:** Flash with `fastboot` from the bootloader. Root later via LineageOS
  "Rooted debugging" → read out the boot partition → patch it with Magisk → flash it.
- **Wi-Fi does not matter:** The tablet runs over USB (`adb reverse`), so the "permissive boot" image
  from the XDA thread (Wi-Fi fix for the X505F) is not needed.
- **Way back:** Stock firmware via Lenovo Rescue and Smart Assistant (LMSA) or the QPST package
  `USR_S001149_2211151142_Q00015_ROW_QPST`. Fastboot always stays reachable after unlocking.

## Preliminary checks (done)
- ABI: `ro.product.cpu.abilist=arm64-v8a,armeabi-v7a,armeabi`, `app_process64` present → **arm64**
  (no 32-bit userspace, so the normal arm64 GSI). `ro.vndk.lite` empty → no vndklite variant.
- `first_api_level=28` (launched with Android 9) → legacy SAR, LK bootloader (aboot).
- VNDK 29: The EXT4 variant keeps VNDK 28/29 (only removed with EROFS, see the release notes). That LineageOS 23 runs
  on kernel 4.9 is shown by the XDA guide for the identical X505X.

## Way back (have it ready before flashing)
- Unpack the stock firmware package (QPST) and keep it at hand: `vbmeta.img`, `boot.img`,
  `recovery.img`, `system.img` (sparse parts if applicable), `vendor.img`, Firehose `prog_emmc_firehose_8937*.mbn`.
- Fastboot is always reachable after unlocking (Volume down + Power, even in a bootloop).
  Fallback: `fastboot flash vbmeta|boot|system …` from the package, then `fastboot -w`.
- Last resort: EDL (9008) with QFIL + Firehose (`adb reboot edl` / `fastboot oem edl`).
  LMSA sometimes refuses unlocked devices – do not rely on it alone.
- Keep a replacement GSI ready (an older LineageOS GSI, Android 14/15) in case 23.2 does not start.

## Procedure, phase 1 (erases the tablet)
```
adb reboot bootloader
fastboot oem unlock-go                     # alternatively: fastboot flashing unlock; confirm on the tablet with Volume up
# The tablet resets and restarts → back into the bootloader (Volume down + Power)
fastboot getvar unlocked                   # must be "yes"
fastboot getvar partition-size:system      # >= size of the GSI image
fastboot --disable-verity --disable-verification flash vbmeta <stock>/vbmeta.img
#   (stock vbmeta preferred, keeps the cmdline descriptors; fallback: tools/firmware/vbmeta_disabled.img)
fastboot flash system tools/firmware/gsi/<LineageOS…VANILLA-EXT4>.img
fastboot -w                                # format userdata + cache
fastboot reboot
```
**Never lock the bootloader again** afterwards (it would no longer start with a foreign system).
Bootloop → watch `adb logcat` (adb runs early in GSIs), otherwise the way back above.

Afterwards:
1. Skip the setup, turn on developer options, turn on USB debugging + **Rooted debugging**.
2. `adb root` → pull backups (`boot`, `recovery`, `persist`, `modemst1/2`, `fsg`).
3. Install the Magisk APK. **Check the ramdisk status in the app:** Legacy SAR often has no ramdisk
   in `boot` → then patch `recovery.img` ("Magisk in Recovery", started with the recovery keys);
   otherwise patch `boot.img` and run `fastboot flash boot magisk_patched.img`.
4. ACC (Magisk module): charge limit 45–55 %.
5. Test `fastboot oem off-mode-charge 0` (start when plugged in).

## Downloads (in `tools/firmware/`)
| File | SHA-256 | Check |
|---|---|---|
| `gsi/LineageOS-23.2-20260524-VANILLA-EXT4-GSI.7z` (→ `.img`, 2,733,260,800 B, ext4) | `4eba2022…c54c2da` | source GitHub/SourceForge, no signature |
| `stock/stock_S001149.zip` (unofficial: addrom.com → Google Drive, `TB-X505F_USR_S001149_2211151142_Q00015_ROW`) | `a87df901…8ac49023` | see below |

**Authenticity of the stock package** with `scripts/verify_stock.py`: `sha256(vbmeta.img)` ==
`ro.boot.vbmeta.digest` of the still locked tablet (`6f45e616…62b2ec07`), i.e. exactly the vbmeta
that the bootloader verified with Lenovo's key. Its descriptors confirm
`boot`, `dtbo`, `recovery` (SHA-256) as well as `system`, `vendor` (dm-verity hash tree, SHA-1) → **all OK**.
The QPST programs in the package were not run; only the `image/` folder is unpacked.

**Not covered** (not verified via vbmeta): sbl1, tz, rpm, emmc_appsboot, NON-HLOS, Firehose and others
(signed → checked in hardware by the Qualcomm secure boot chain) as well as the **device-specific**
partitions `persist`, `modemst1/2`, `fsg` (calibration, MACs). Before a full QFIL flash, check
`rawprogram*.xml` and exclude these, or restore the backups from the device.

## Result of phase 1 (2026-11-12)
- Unlocking: `fastboot oem unlock-go` → factory reset → the device starts into the setup (not into
  fastboot), then back to fastboot with Volume down + Power.
- **Windows driver:** In fastboot mode the tablet shows up as `USB\VID_18D1&PID_D00D`. The Google
  USB driver (r13) does not know this ID → in Device Manager, use "Have Disk…" to select `android_winusb.inf`
  and force **"Android Bootloader Interface"**.
- **fastboot 37.0.1 crashes** with `std::bad_alloc` on the system image (also with `-S`). **fastboot
  r33.0.3** (`tools/pt33/`) works and splits the image into 6 sparse parts itself.
- vbmeta: stock `vbmeta.img` with `--disable-verity --disable-verification`.
- **First start: bootloop at the Lenovo logo.** The cause was SELinux enforcing. Fixed with
  `scripts/patch_boot_cmdline.py`: stock `boot.img` (header v1, no ramdisk, legacy SAR with
  `skip_initramfs`) plus `androidboot.selinux=permissive` → `tools/firmware/custom/boot_permissive.img`.
  First tested with `fastboot boot`, then flashed permanently with `fastboot flash boot`.
- Running: LineageOS 23.2 (Android 16, userdebug), SELinux permissive, start takes about 60 s,
  about 760 MB RAM free.

## Phase 1b: root and battery (plan, carried out; result below. SELinux stayed permissive)
1. Turn on Rooted debugging → `adb root` → backups of `persist`, `modemst1/2`, `fsg`, `boot`,
   `recovery`, `vbmeta` to `tools/firmware/backup/`.
2. Magisk: patch **`boot_permissive.img`** (magiskboot keeps the cmdline and, with legacy SAR, replaces
   `skip_initramfs` → `want_initramfs`). **Test `fastboot boot magisk_patched.img` first**, then flash.
   Way back: `fastboot flash boot tools/firmware/custom/boot_permissive.img`.
   If that does not work, Magisk in recovery would be possible. For a panel that starts unattended, however, that is
   no good (root only when started via the recovery keys). The charge limit would then need
   another way (init script).
3. ACC: charge limit 45–55 %, then check on the device.
4. Set SELinux back to **enforcing**. The bootloop came from enforcing as a whole, not just from Wi-Fi.
   So:
   1. In permissive operation, collect **all** denials (`dmesg | grep avc`,
      `logcat -b all | grep avc:`), after a complete start and after using Wi-Fi.
   2. Build a Magisk `sepolicy.rule` from them.
   3. Set the cmdline to `androidboot.selinux=enforcing` with the script and patch the
      Magisk version again from that.
   4. **Test with `fastboot boot` first.** The way back is the permissive Magisk image.
   Until then, only load your own pages on the tablet, do not browse freely (permissive defeats the sandbox
   of the WebView).

Note on the Magisk app: Without a ramdisk in boot, the app offers the option "Recovery Mode". For
patching boot it has to be **off**.

## Result of phase 1b (2026-11-12)
- **Backups** (root ADB, `adb exec-out cat /dev/block/bootdevice/by-name/<p>`) in
  `tools/firmware/backup/` with `SHA256SUMS`: persist, modemst1/2, fsg, fsc, boot, recovery, vbmeta,
  dtbo, devinfo, misc. Plausible: boot == boot_permissive, recovery == stock.
- **Magisk 31.1** (APK SHA-256 = GitHub release digest `89cefac0…`). Patched on the device with Magisk's
  own `boot_patch.sh` and `LEGACYSAR=true` (ramdisk added, `skip_initramfs` → `want_initramfs`,
  cmdline stays) → `tools/firmware/custom/boot_permissive_magisk.img`. First tested with `fastboot boot`,
  then flashed.
  - Stumbling block: Without setting up the app, `/data/adb/magisk` is missing ("Magisk environment incomplete",
    modules do not run). Solution: copy the binaries and `util_functions.sh` from the APK there.
  - `su` from the ADB shell is denied (uid 2000). Use `adb root` (Rooted debugging) instead.
  - Git Bash converts `/data/...` paths to Windows paths, so do the adb push through PowerShell.
- **Battery:** `battery_charging_enabled=0` → "Not charging", current 0, the tablet runs on USB power
  (the battery is neither charged nor discharged). Own Magisk module `tablet/chargectl/` (instead of ACC):
  hysteresis 45–55 %, never charge above 45 °C, configuration `/data/adb/chargectl.conf` (only MIN/MAX/TEMP_MAX/INTERVAL, checked), wakelock while charging, leave the LineageOS charging control off, log
  `/data/adb/chargectl.log`. Installation: `tablet/install-module.ps1 tablet/chargectl/module -Reboot`.
  Battery state: `charge_full` 4982 mAh, 10 cycles (the earlier estimate of about 75 % was wrong).
- Screen/device stays awake on every power source (`svc power stayon true` = `stay_on_while_plugged_in 15`, AC+USB+wireless+dock, the bridge sets it too) - prevents charging above MAX during suspend.
- **Clock:** On connect and then hourly, the bridge sets time and time zone
  (`cmd alarm set-time/set-timezone`, works without root, `tablet_timezone` in config.json).
  Time jumps make the ADB authorization "expire" → `settings put global adb_allowed_connection_time 0`.
- **Start when plugged in:** `fastboot oem off-mode-charge 0`. Tested: power off on USB
  (`reboot -p`) → after about 45 s the tablet starts again by itself.
- **SELinux enforcing (postponed):** 241 rules from the denials in permissive operation
  (`scripts/avc2rule.py` → Magisk module `tablet/selinux-fix`, installation through
  `tablet/install-module.ps1`, which also writes the preinit file `sepolicy.rule`). The
  enforcing image `boot_enforcing_magisk.img` starts (only `fastboot boot`), but `adb root` then makes the USB
  connection disappear. Denials of adbd and su are still missing. For now the tablet stays **permissive**; as a
  compensation, the launcher's WebView only loads localhost or the paired hub, other pages only in an isolated view
  without a JS interface.


## Hardening (2026-11-12)
Listening sockets after boot (`netstat -ltnup`):
- `127.0.0.1:1528/tcp` → `ptt_socket_app` (service `ptt_wlan`, root, **u:r:init**), a Qualcomm Wi-Fi test
  from Lenovo's factory test. `init.qcom.rc` starts it `on property:sys.boot_completed=1`.
- `0.0.0.0:8080/udp` → `cnss-daemon` (wcnss_service), needed for Wi-Fi.

Magisk module `tablet/hardening`: after `boot_completed`, it stops the services `ptt_wlan` and `ftmd_bt`
(both oneshot, stay off), chain `deck_in`: on `wlan+` only ESTABLISHED/RELATED, everything new is
DROP (iptables + ip6tables). Afterwards only `cnss-daemon` listens, shielded by the firewall.

**Removed** from the SELinux rules (`tablet/selinux-fix/exclude.txt`): init → vendor_file
execute / tcp_socket / port / node (network service without a domain transition) and all accesses to
`diag_device` (Qualcomm diagnostics, modem/NV). 227 rules remain, none of them for app domains.
Note: Only `install-module.ps1` rebuilds the preinit file `sepolicy.rule`. If a module is removed through
the Magisk app, run the script again.

## spacedesk (second screen over USB, 2026-11-12)
- PC: `winget install Datronicsoft.SpacedeskDriver.Server` (2.2.35, UAC). In the "spacedesk DRIVER
  Console", turn on **"USB Cable Android"** under Communication Interfaces (afterwards the registry has
  `HKLM\SOFTWARE\datronicsoft\spacedesk\Service\AndroidUsbControlEnabled = 1`). UI automation alone is not enough,
  the console only reacts to a real click.
- Tablet: `ph.spacedesk.beta` 2.1.40 as XAPK (base + 3 splits, APKPure), every part checked with `apksigner`:
  certificate `CN=Mark Neil Templonuevo, OU=datronicsoft Inc`, SHA-256 `69572e37…aa8c48`
  = fingerprint on APKMirror. Installation with `adb install-multiple`.
- Procedure: If the tablet is on MTP+ADB, the spacedesk driver switches it to USB accessory mode
  (`accessory,adb`, ADB stays usable). Android asks once for the USB permission. After that, the launcher tile
  "Screen" opens the Windows desktop without any further prompt.
- In pure ADB mode (after a tablet restart) the driver does nothing. So on connect the bridge
  sets `svc usb setFunctions mtp` (config `spacedesk_usb`, on with `install.ps1 -Spacedesk`).
  Side effect: The tablet shows up in Windows Explorer as an MTP device ("Lenovo TB-X505F"). That is
  intended; if you no longer use spacedesk, turn it off with `install.ps1 -Spacedesk:$false`.
- When switching MTP → accessory, the tablet briefly re-registers on USB. The bridge only sets up a tablet
  completely again after more than 15 s of absence, otherwise the HOME start would push spacedesk out.

## Log
- 2026-11-12: Initial state recorded, OEM unlocking turned on, GSI downloaded, vbmeta created.
- 2026-11-12: Stock package S001149 downloaded and verified against the device (all images OK).
