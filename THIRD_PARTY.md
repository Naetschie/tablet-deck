# Fremde Bestandteile

Tablet Deck selbst steht unter der GNU General Public License v3.0 (`LICENSE`).

## Im Repo enthalten
| Bestandteil | Ort | Lizenz | Lizenztext |
|---|---|---|---|
| Icon-Formen nach [Lucide](https://lucide.dev) (teils aus Feather) | `web/lib/icons.svg` | ISC bzw. MIT (Feather) | `web/lib/LICENSE-lucide.txt` |
| Schrift [Inter](https://github.com/rsms/inter) | `web/lib/fonts/inter-latin-var.woff2` | SIL Open Font License 1.1 | `web/lib/fonts/OFL-Inter.txt` |
| Schrift [Space Grotesk](https://github.com/floriankarsten/space-grotesk) | `web/lib/fonts/space-grotesk-latin-var.woff2` | SIL Open Font License 1.1 | `web/lib/fonts/OFL-SpaceGrotesk.txt` |
| Star-Citizen-Telemetrie-Protos aus dem [Star Citizen SDK](https://github.com/cig-oss/starcitizen-sdk) (unverändert) und daraus erzeugter Code (`api_pb2.py`, `types_pb2.py`; geändert: Kopfzeilen und relativer Import von `types_pb2`, siehe `scripts/gen_sc_proto.py`) | `bridge/sctelemetry/` | Star Citizen Developer Terms and Licence (nur kostenlos, nicht kommerziell, nur für Star Citizen); Verhältnis zur GPL: `LICENSE-EXCEPTION.md` | `bridge/sctelemetry/proto/LICENSE` |
| Ansagen `*.wav`, erzeugt mit [Piper](https://github.com/OHF-Voice/piper1-gpl), Stimme [northern_english_male](https://huggingface.co/rhasspy/piper-voices) aus dem Datensatz [OpenSLR 83](http://www.openslr.org/83/) (Google); Klang bearbeitet (`scripts/make_callouts.py`) | `web/sc/voice/` | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) (gilt nur für diese Tondateien) | `web/sc/voice/LICENSE.txt` |

## Bei der Installation geladen (nicht im Repo)
| Bestandteil | Woher | Lizenz |
|---|---|---|
| websockets, psutil, pycparser | pip | BSD-3-Clause |
| pyserial, nvidia-ml-py | pip | BSD |
| pycaw, pythonnet | pip | MIT |
| cffi | pip | MIT-0 |
| clr_loader | pip | MIT |
| pillow | pip | MIT-CMU |
| pystray | pip | LGPL-3.0 |
| cryptography | pip | Apache-2.0 oder BSD-3-Clause |
| anthropic | pip | Apache-2.0 |
| grpcio | pip | Apache-2.0 |
| protobuf | pip | BSD-3-Clause |
| numpy (nur Hologramme) | pip | BSD-3-Clause |
| fast-simplification (nur Hologramme) | pip | MIT |
| StarBreaker (nur mit `-StarCitizen`) | GitHub-Release von diogotr7 (`bridge/starcitizen.py`) | MIT |
| MediaPipe (nur mit `-HeadTracking`) | pip | Apache-2.0 |
| opencv-contrib-python (nur mit `-HeadTracking`) | pip | Apache-2.0 (enthält FFmpeg: LGPL-2.1) |
| Gesichtsmodell `face_landmarker.task` (nur mit `-HeadTracking`) | Google (`bridge/headtrack/setup.py`, SHA-256 geprüft) | Apache-2.0 |
| opentrack (nur mit `-HeadTracking`) | winget (`opentrack.opentrack`) | ISC |
| HardwareMonitor (bringt LibreHardwareMonitorLib mit) | pip | BSD-3-Clause; LibreHardwareMonitor: MPL-2.0 |
| PresentMon | GitHub-Release von Intel (`scripts/install-sensors.ps1`) | MIT |
| OpenCV | PyPI, `opencv-python-headless` (`install.ps1 -MapFollow` und `-Reader`) | Apache-2.0 |
| RapidOCR mit Modellen von PaddleOCR (nur mit `-Reader`) | pip (`install.ps1 -Reader`) | Apache-2.0 |
| onnxruntime (nur mit `-Reader`) | pip | MIT |
| Android platform-tools (adb) | Google (`install.ps1`) | Android SDK-Lizenz |
| PawnIO-Treiber | winget (`namazso.PawnIO`) | eigene Lizenz des Projekts |

## Im Betrieb geladen (nur wenn eingeschaltet)

Orte und Entfernungen der Systemkarte von [UEX](https://uexcorp.space) (`bridge/sctelemetry/starmap.py`). Sie liegen nicht im
Repo und werden nicht weitergegeben; es gelten die [Bedingungen von UEX](https://uexcorp.space/about/terms).

## Nicht enthalten
- **Spieldateien:** Das Star-Citizen-Standardprofil (`tools/sc/…`) wird aus der eigenen Installation erzeugt
  (`docs/star-citizen.md`) und nicht weitergegeben.
- **Karten:** Die Karten-Kachel verlinkt auf Map Genie und andere Seiten; deren Inhalte werden nicht kopiert.
  „Tablet springt mit“ speichert am eigenen PC nur Bildmerkmale einer Karte (`mapfollow/`), keine Bilder und keine Markierungen.
