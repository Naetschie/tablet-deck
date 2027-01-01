# Tablet as home screen

Only for home screen mode (`tablet_mode` = `home`, default without `-Companion`). The tablet (Lenovo TB-X505F) gets
LineageOS as a GSI with Magisk; the firewall and battery modules (`install.ps1 -Modules`) need root.

## Preparing the tablet once

These steps erase the tablet and are not done automatically; the exact sequence is in
[Convert the Lenovo Tab M10 HD](../background/lenovo.md): unlock the bootloader, vbmeta, flash the GSI, Magisk boot image,
`fastboot oem off-mode-charge 0`. Then turn on USB debugging in the developer options and confirm the PC once on the
tablet.
