"""Ansagen von Cockpit Live erzeugen (web/sc/voice/*.wav). Nur nötig, wenn sich ein Text oder der Klang ändert.

    <venv>/python scripts/make_callouts.py <Ordner mit en_GB-northern_english_male-medium.onnx>

Braucht piper-tts (eigenes venv) und ffmpeg. Stimme und Lizenz: THIRD_PARTY.md.
"""
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

VOICE = "en_GB-northern_english_male-medium.onnx"
OUT = Path(__file__).resolve().parent.parent / "web/sc/voice"
TEXTS = {"height.500": "Five hundred.", "height.200": "Two hundred.", "height.100": "One hundred.", "height.50": "Fifty.",
         "height.30": "Thirty.", "height.20": "Twenty.", "height.10": "Ten.", "sink": "Sink rate!", "gear": "Landing gear.",
         "missile": "Missile!", "shield": "Shields below thirty percent.", "decoy": "Decoys depleted.",
         "eta.30": "Arrival in thirty seconds.", "eta.10": "Arrival in ten seconds.", "fuel": "Hydrogen fuel low.",
         "qfuel": "Quantum fuel low.", "test": "Voice output ready."}
# Klang „ruhige KI“: leichte Verdopplung und ein kurzer Raum; am Ende gleiche Lautheit und Stille weg
SOUND = ("silenceremove=start_periods=1:start_threshold=-45dB,highpass=f=130,equalizer=f=2800:t=q:w=1:g=4,"
         "chorus=0.7:0.8:18|26:0.3|0.25:0.3|0.4:1.2|1.6,aecho=0.85:0.5:14|31|52:0.28|0.18|0.1,"
         "loudnorm=I=-16:TP=-1.5,aresample=22050")


def main():
    from piper import PiperVoice
    from piper.config import SynthesisConfig
    voice = PiperVoice.load(str(Path(sys.argv[1]) / VOICE))
    OUT.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        jobs = []
        for key, text in TEXTS.items():
            raw = Path(tmp) / f"{key}.wav"
            with wave.open(str(raw), "wb") as w:
                w.setnchannels(1)
                w.setsampwidth(2)
                w.setframerate(voice.config.sample_rate)
                for c in voice.synthesize(text, SynthesisConfig(noise_scale=.35, noise_w_scale=.4)):
                    w.writeframes(c.audio_int16_bytes)
                w.writeframes(b"\0\0" * (voice.config.sample_rate // 5))
            jobs.append(subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-i", str(raw), "-af", SOUND, "-ac", "1",
                                          "-map_metadata", "-1", "-fflags", "+bitexact", "-flags:a", "+bitexact",
                                          "-c:a", "pcm_s16le", str(OUT / f"{key}.wav")]))
        if any(j.wait() for j in jobs):
            sys.exit("ffmpeg fehlgeschlagen")


if __name__ == "__main__":
    main()
