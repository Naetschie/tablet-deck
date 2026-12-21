# Head tracking with the tablet camera (Star Citizen)

<img src="bilder/flaggen/gb.svg" alt="" width="20"> **English** · <img src="bilder/flaggen/de.svg" alt="" width="20"> [Deutsch](headtracking.md)

The tablet's front camera follows your head, the PC turns that into your view and passes it to Star Citizen as TrackIR via
[opentrack](https://github.com/opentrack/opentrack). Optional, not installed by default.
New in 5.6 and not tested much yet; feedback is welcome as a [GitHub issue](https://github.com/Naetschie/tablet-deck/issues).

## Setup
```powershell
.\install.ps1 -HeadTracking
```
Or answer the question "Set up head tracking?" in `einrichten.bat` with Yes. This installs

- opentrack via winget (Windows asks for administrator rights),
- its own Python environment with MediaPipe and the face model in `tools\headtrack` (400 MB),
- the profile `tablet-deck.ini` and an entry for `StarCitizen.exe` in opentrack. Other profiles and games stay.
  If Star Citizen already has a profile of its own there, it stays and is used; in it, choose the input "UDP over network"
  (port 4242) and the output "freetrack 2.0 Enhanced".

In the game, under Options → Comms, FOIP, VR & Head Tracking, choose **TrackIR** as the source.

To remove it (turn the camera off first): `.\install.ps1 -HeadTracking:$false`. This deletes `tools\headtrack`, the profile
`tablet-deck.ini` (including your own changes) and the game entry, and takes the camera permission away from the app; the
app closes briefly when that happens, in companion mode open it again. opentrack itself stays
(`winget uninstall opentrack.opentrack`).

## Usage
1. Start Star Citizen. The hub starts opentrack along with it; it begins by itself as soon as the game is running.
2. Tap the **camera button** in the bar on the tablet. The first time, Android asks for the permission.
3. Look straight ahead calmly for about a second: that becomes the center.

The panel stays visible. Color of the button: gray = off, accent color = starting, green = face detected, red = no face.
Tap again to turn it off.

Head tracking only works while seated: on foot and in space (EVA) the view goes to the center, and when you sit down it
continues by itself. The camera stays on meanwhile. This needs the game's telemetry
([live state](star-citizen.en.md#live-game-state-telemetry-from-sc-50)); without it, head tracking always works.

In the **Cockpit Live** panel (Combat, "Mode & aiming"):

- **Center view** sets the center again. If the tablet camera is not running, the button centers in the game (TrackIR, Tobii).
- **Gimbal target** switches unlocked weapons between view and pointer. The game does not report which one is active.
  By default no key is bound to it; `install.ps1 -StarCitizen -BindKeys` binds one
  ([key bindings](star-citizen.en.md#key-bindings-automatically-up-to-date)).

## Privacy
- It can only be turned on with a tap on the tablet. The hub can only turn the camera off.
- It turns off when the game ends, another app comes to the front, the screen turns off or the connection drops.
- Images only go to your own PC via USB, never over Wi-Fi. They stay in memory and are not stored.
- Only the main device (Editor → Settings → Devices) gets the button.

## Fine-tuning
The area around the center works 1:1 (for aiming), further out it is amplified. The center slowly follows if you change
how you sit. Values in `config.json`; they apply the next time the camera is turned on after a restart of the hub:

```json
"headtracking": { "yaw": 4.2, "pitch": 3.5, "down": 6.0, "raw": 5.0, "raw_down": 3.0, "tau": 6.0 }
```

| Value | Meaning |
|---|---|
| `yaw`, `pitch`, `down` | amplification far out: sideways, up, down |
| `raw`, `raw_down` | range in degrees around the center without amplification (`raw_down` downwards) |
| `soft` | width of the transition in between (5) |
| `cut`, `beta` | smoothing at rest (smaller = calmer) and how much it eases off during fast turns (1.2, 0.06) |
| `tau` | seconds in which the center follows; `0` = not at all |
| `still`, `near`, `near_down` | the center only follows below this speed (degrees/s) and within this distance from the center (degrees) |
| `on_foot` | `true` = also on foot and in space (default `false`) |
| `port` | TCP port of the camera (8769) |
| `opentrack` | path to `opentrack.exe` if it is not under "Program Files" |

## Troubleshooting
| Sign | Cause |
|---|---|
| no camera button | not set up, not the main device or only connected via Wi-Fi |
| button red | face not in the picture or too dark |
| button green, view does not move | opentrack shows no running tracking (profile see above) or TrackIR is not selected in the game |
| view is off-center | look straight ahead and tap "Center view" |

Messages are in `bridge.log` (in German, search for "Headtracking" or "Kamera"), those of the libraries in `tools\headtrack\worker.log`.

## How it works
Launcher `HeadCam.java` (640x480, 30 frames/s, fixed exposure 20 ms) → TCP 8769 via adb reverse, with a one-time token →
its own process `bridge/headtrack/worker.py` (MediaPipe) → `pose.py` (center, smoothing, response curve) → UDP 127.0.0.1:4242 →
opentrack → TrackIR interface. Measured from the picture on the tablet to the result and back: 23–26 ms.
