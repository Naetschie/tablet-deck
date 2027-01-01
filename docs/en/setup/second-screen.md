# Tablet as second screen

With [spacedesk](https://www.spacedesk.net) the tablet becomes an additional Windows monitor over the cable. This sets up the driver on the PC and
the **Screen** tile:

```powershell
.\install.ps1 -Spacedesk
```

Windows asks for administrator rights. The spacedesk app permanently uses about 250 MB of memory on the tablet. To turn it off again:
`.\install.ps1 -RemoveSpacedesk`. If the screen stays black, see [Troubleshooting](troubleshooting.md).

## spacedesk app on the tablet

Without the Play Store the Android app `ph.spacedesk.beta` is only available as an XAPK (e.g. APKPure). Unpack it and
install the parts together:

```powershell
tools\platform-tools\adb.exe install-multiple base.apk split_*.apk
```

Check the signature of every part first (`apksigner verify --print-certs`); expected is the certificate with SHA-256
`69572e37…aa8c48`. On the first connection Android asks once for the USB permission; choose "Always".
