# Tablet als Startbildschirm

Nur für den Startbildschirm-Modus (`tablet_mode` = `home`, Standard ohne `-Companion`). Das Tablet (Lenovo
TB-X505F) bekommt LineageOS als GSI mit Magisk; die Firewall- und Akku-Module (`install.ps1 -Modules`) gibt es
nur mit Root. Die genaue Abfolge steht in [Lenovo Tab M10 HD umrüsten](../background/lenovo.md).

## Tablet einmalig vorbereiten

Das Tablet (Lenovo TB-X505F) bekommt LineageOS als GSI mit Magisk. Diese Schritte löschen das Tablet und
werden nicht automatisch gemacht, die genaue Abfolge steht in [Lenovo Tab M10 HD umrüsten](../background/lenovo.md):
Bootloader entsperren, vbmeta, GSI flashen, Magisk-Boot-Image, `fastboot oem off-mode-charge 0`.
Danach in den Entwickleroptionen USB-Debugging einschalten und den PC einmal am Tablet bestätigen.
