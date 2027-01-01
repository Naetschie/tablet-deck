# Hologram, callouts and VoIP

Three extras for [Cockpit Live](cockpit-live.md).

## Hologram

In the ship column, your own ship is shown instead of the silhouette, fixed and steeply from
above (the game does not report the attitude in space). A hit on the hull flashes red. Below 50 % hull it turns orange
and flickers now and then, below 25 % red and more often. Where the damage is, the game does not report.

The hub creates the model itself: when you sit in a new ship, [StarBreaker](https://github.com/diogotr7/StarBreaker)
(MIT) reads it from your own game installation and `bridge/holo/convert.py` shrinks it to about 700 KB. This runs once
per ship in the background at low priority, measured at 40 to 90 seconds with the game running, and briefly needs a good
1 GB of RAM and 100 MB of disk space. After a game update a model is regenerated as soon as you sit in that ship again;
if that fails, the old one stays (reason in `bridge.log`, next attempt only after a hub restart).

It is set up with `install.ps1 -StarCitizen` ([Set up Star Citizen](setup.md)). In `config.json` you can
also use `"holo": {"cache": "D:\\holo", "enabled": false}`. The models belong to the game's publisher: for your own
use only, do not pass them on.

## Callouts

Spoken notes, off by default: height, sink rate and landing gear when landing, arrival during a quantum
jump, missile, shields, decoys and fuel. Set them up in the editor under **⚙ Settings → Star Citizen: callouts**: output
on the PC (Windows default device) or on the tablet (main device only), volume and groups; while Star Citizen is running, you can also
switch the place in the sound panel on the tablet. Only one place speaks at a time; if the tablet is not connected, it stays silent. Works without an open panel, too.

## VoIP

The VoIP button on foot latches: one tap holds `foip_pushtotalk_proximity` pressed, the next releases it. While it is open,
"VoIP open" appears in red in the warning bar of every page (tap to turn off). The hub releases it by itself when the
page or the tablet goes away, the view on the tablet changes, the game ends or the hub stops. In the game the action
needs a single key set to "Hold": the default binding `LALT+Num+` does not work, because a permanently pressed Alt
changes all other keys (`N` landing gear would become `LALT+N` landing request). Emotes are on the phone when on foot.
