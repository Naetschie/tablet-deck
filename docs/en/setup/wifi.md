# Wi-Fi instead of cable

Touchpad, sound, panel, PC stats and the web tile also work via Wi-Fi. spacedesk has its own Wi-Fi mode in its app.

## Set up

1. Connect the tablet to Wi-Fi once: tile "Android" → Network & internet → Wi-Fi. You enter the password on the tablet
   yourself.
2. Connect the tablet via USB once: the bridge tells the launcher the PC's Wi-Fi address.
3. Unplug the cable: after about 9 s the launcher switches to Wi-Fi, the status dot turns **blue** (green = USB, red =
   disconnected). Cable back in: back to USB.
4. Recommended: give the PC a fixed IP in the router (DHCP reservation). The launcher only learns the address via USB.
   If it changes, it will not find the PC until the next USB connection.

## Security

- Encrypted with TLS. For this the bridge creates its own CA in `tls/` once (not in Git). The APK does not contain it
  (one APK for all PCs): every time the tablet is connected via USB, the hub sends the public certificates (root and
  intermediate CA, never a key) to the launcher via ADB. Only the ADB shell may call this receiver. If `tls/` is
  deleted, a new CA is created; the tablet receives it the next time it is connected.
- Any PC for which you allow USB debugging on the tablet can set its own CA (it controls the tablet via ADB anyway). So
  only confirm USB debugging for your own PC.
- The launcher only checks the chain for the hub's Wi-Fi address (root, intermediate CA, IP address in the
  certificate). The web tile and all other connections only trust the system CAs.
- The intermediate CA may only certify private IP addresses (checked on the tablet). Even with its key, no other web
  pages can be forged.
- Without the pairing secret the bridge does not accept a control connection via Wi-Fi. Editor and sending are only
  reachable on the PC itself.
- Over Wi-Fi, pictures and texts the hub reads from the screen only go to paired devices, encrypted. Turn it off at the PC:
  tray icon → "Game view over Wi-Fi too"; they are then only available over USB.
- Via Wi-Fi the web tile goes directly to the internet. Devices in the home network (router, NAS, the PC) are blocked
  for the launcher, except for the hub port 8767 (module `hardening`).

## Windows Firewall

The Wi-Fi access listens on TCP 8767. It only needs to be reachable in the **private** network. A suitable rule
(PowerShell as administrator):

```powershell
New-NetFirewallRule -DisplayName "Tablet Deck (WLAN)" -Direction Inbound -Action Allow -Protocol TCP `
  -LocalPort 8767 -Profile Private -RemoteAddress LocalSubnet -Program "C:\Python313\pythonw.exe"
```

`-Program` has to be the pythonw that runs the bridge (see the scheduled task "Tablet Deck Bridge"). Alternatively leave
out `-Program`; port, `Private` and `LocalSubnet` already narrow it down.

If you once confirmed the Windows dialog "allow python.exe", there are already rules named "Python". They allow **any**
port, even in public networks. Check them and restrict them to "Private" (or delete them and use the rule above). As
long as they apply, the restricted rule above has no effect:

```powershell
Get-NetFirewallRule -DisplayName Python | Format-Table DisplayName, Profile, Action
Get-NetFirewallRule -DisplayName Python | Set-NetFirewallRule -Profile Private
```
