"""Ansagen von Cockpit Live ausgeben: Aus, PC (Windows-Standardgerät) oder Tablet (nur das Hauptgerät) - immer nur ein Ort.

Was wann gesagt wird, entscheidet sctelemetry/callouts.py; die Tondateien liegen in web/sc/voice (scripts/make_callouts.py).
Einstellung in config.json: "callouts": {"output": "off|pc|tablet", "volume": 0-100, "groups": [...]}.
"""
import array
import asyncio
import logging
import os
import wave
from pathlib import Path

from .sctelemetry.callouts import GROUPS, Callouts

log = logging.getLogger("voice")
OUTPUTS = ("off", "pc", "tablet")
ALL_GROUPS = tuple(dict.fromkeys(GROUPS.values()))
VOLUME = 70


def settings(cfg):
    """Gültige Einstellungen aus config.json; Unbrauchbares fällt auf die Vorgabe zurück (Aus)."""
    c = cfg.get("callouts")
    c = c if isinstance(c, dict) else {}
    vol, groups = c.get("volume"), c.get("groups")
    return {"output": c.get("output") if c.get("output") in OUTPUTS else "off",
            "volume": vol if type(vol) is int and 0 <= vol <= 100 else VOLUME,
            "groups": [g for g in ALL_GROUPS if g in groups] if isinstance(groups, list) else list(ALL_GROUPS)}


def gain(volume):
    """Prozent -> Faktor; quadratisch, weil das Ohr so eher gleiche Schritte hört."""
    return round((volume / 100) ** 2, 4)


def scaled(src, dst, factor):
    """Leisere Kopie einer WAV-Datei (16 Bit); winsound kennt keine Lautstärke."""
    with wave.open(str(src), "rb") as r:
        params, data = r.getparams(), array.array("h", r.readframes(r.getnframes()))
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.with_suffix(".tmp")
    with wave.open(str(tmp), "wb") as w:
        w.setparams(params)
        w.writeframes(array.array("h", (int(x * factor) for x in data)).tobytes())
    os.replace(tmp, dst)


def play(path):
    """Am Standardgerät abspielen, ohne zu warten; eine laufende Ansage bricht dabei ab."""
    import winsound
    winsound.PlaySound(str(path), winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)


class Voice:
    def __init__(self, root, cfg, save, tablet, player=play):
        self.files, self.cache = Path(root) / "web/sc/voice", Path(root) / "voice_cache"
        self.cfg, self.save, self.player = cfg, save, player    # save(Schlüssel, Wert) schreibt config.json
        self.tablet = tablet            # async (Nachricht) -> Zahl der erreichten Tablets
        self.callouts = Callouts()
        self.apply()

    def apply(self):
        self.set = settings(self.cfg)
        self.callouts.groups = set(self.set["groups"])

    def frame(self, state):
        """Je Telemetrie-Frame; None = keine Daten."""
        if state is None or self.set["output"] == "off":
            self.callouts.gap()
            return
        key = self.callouts.update(state)
        if key:
            asyncio.ensure_future(self.say(key))

    async def say(self, key):
        """True, wenn die Ansage ausgegeben wurde."""
        out = self.set["output"]
        try:
            if out == "pc":
                await asyncio.get_running_loop().run_in_executor(None, self._pc, key, self.set["volume"])
                return True
            if out == "tablet":
                return bool(await self.tablet({"t": "say", "id": key, "gain": gain(self.set["volume"])}))
        except Exception as e:  # noqa: BLE001 - kein Tongerät, Datei fehlt: ohne Ansage weiter
            log.warning("Ansage: %s", e.__class__.__name__)
        return False

    def _pc(self, key, volume):
        src = self.files / f"{key}.wav"
        dst = self.cache / str(volume) / src.name
        if not dst.is_file() or dst.stat().st_mtime < src.stat().st_mtime:
            scaled(src, dst, gain(volume))
        self.player(dst)

    # ---- Einstellungen (Editor) ----
    def info(self, tablet):
        return {"t": "callouts", **self.set, "all_groups": list(ALL_GROUPS), "tablet": tablet}

    def change(self, msg):
        new = dict(self.set)
        if "output" in msg:
            if msg["output"] not in OUTPUTS:
                raise ValueError("unbekannte Ausgabe")
            new["output"] = msg["output"]
        if "volume" in msg:
            if type(msg["volume"]) is not int or not 0 <= msg["volume"] <= 100:
                raise ValueError("Lautstärke ungültig")
            new["volume"] = msg["volume"]
        if "groups" in msg:
            if not isinstance(msg["groups"], list) or any(g not in ALL_GROUPS for g in msg["groups"]):
                raise ValueError("unbekannte Gruppe")
            new["groups"] = [g for g in ALL_GROUPS if g in msg["groups"]]
        self.save("callouts", new)
        self.apply()
