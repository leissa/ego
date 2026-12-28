# /// script
# requires-python = ">=3.10,<3.14"
# dependencies = ["piper-tts==1.9.2", "faster-whisper", "requests"]
# ///
"""Erzeugt die Aufnahmen für alle Sätze aus data.js (braucht node und ffmpeg).

    uv run tools/make_audio.py                    nur fehlende
    uv run tools/make_audio.py --force            alle neu
    uv run tools/make_audio.py 0/bist-du-satt …   nur diese neu

Je Satz entstehen mehrere Versuche. Eine Spracherkennung schreibt sie auf, und
der Versuch, dessen Lautfolge dem Satz am nächsten kommt, wird behalten.
Eigene Aufnahmen: einfach audio/<0=Mia|1=Ben>/<satz>.mp3 ersetzen.
"""
import difflib, io, json, subprocess, sys, unicodedata, wave
from pathlib import Path

import numpy as np
from faster_whisper import WhisperModel
from piper import PiperVoice, SynthesisConfig
from piper.download_voices import download_voice

ROOT = Path(__file__).resolve().parent.parent
MODELS = ROOT / ".voices"
VOICES = ["de_DE-eva_k-x_low", "de_DE-thorsten-high"]
# (Tempo, Klangvariation, Rhythmusvariation); größeres Tempo = langsamer
TAKES = [(1.15, .5, .5), (1.2, .35, .3), (1.05, .5, .5), (1.25, .6, .6), (1.1, .3, .2), (1.15, .667, .8), (1.0, .4, .4), (1.3, .4, .4)]
PAD = "adelay=200:all=1,apad=pad_dur=0.15,asetpts=N/SR/TB"

def ffmpeg(data, *args):
    return subprocess.run(["ffmpeg", "-loglevel", "error", "-i", "-", *args], input=data, capture_output=True, check=True).stdout

args = sys.argv[1:]
force, only = "--force" in args, {a for a in args if not a.startswith("--")}
js = "const d=require('./data.js');console.log(JSON.stringify(d.allLines().map(t=>[d.slug(t),t])))"
lines = dict(json.loads(subprocess.check_output(["node", "-e", js], cwd=ROOT)))
MODELS.mkdir(exist_ok=True)
asr = WhisperModel("small", device="cpu", compute_type="int8", cpu_threads=12)

for who, name in enumerate(VOICES):
    if not (MODELS / f"{name}.onnx").exists():
        download_voice(name, MODELS)
    voice = PiperVoice.load(MODELS / f"{name}.onnx")
    # Die Warnung "Missing phoneme" (Cedille) bei eva_k ist harmlos: Das Modell kennt den ich-Laut
    # als bloßes "c". Setzt man ihn zu "ç" zusammen, klingt "ich" wie "ihr".
    out = ROOT / "audio" / str(who)
    out.mkdir(parents=True, exist_ok=True)

    def sounds(text):
        return [p for s in voice.phonemize(text) for p in unicodedata.normalize("NFC", "".join(s)) if p.isalpha() or p == "ː"]

    for slug, text in lines.items():
        mp3 = out / f"{slug}.mp3"
        if only and f"{who}/{slug}" not in only or not only and mp3.exists() and not force:
            continue
        text = text.replace("·", "mal")
        target, best = sounds(text), None
        number = any(c.isdigit() for c in text)
        for tempo, noise, rhythm in TAKES:
            buf = io.BytesIO()
            with wave.open(buf, "wb") as w:
                voice.synthesize_wav(text, w, syn_config=SynthesisConfig(length_scale=tempo, noise_scale=noise, noise_w_scale=rhythm))
            pcm = np.frombuffer(ffmpeg(buf.getvalue(), "-af", PAD, "-ac", "1", "-ar", "16000", "-f", "f32le", "-"), np.float32)
            segs = list(asr.transcribe(pcm, language="de", beam_size=3)[0])
            heard = "".join(s.text for s in segs).strip()
            match = difflib.SequenceMatcher(None, target, sounds(heard) if heard else [], autojunk=False).ratio()
            sure = min((s.avg_logprob for s in segs), default=-9)
            if best is None or (round(match, 2), sure) > best[0]:
                best = ((round(match, 2), sure), buf.getvalue(), heard)
            if number and match >= .97:   # bei Zahlen reicht der erste gute Versuch
                break
        mp3.write_bytes(ffmpeg(best[1], "-af", f"aresample=44100,volume=-2dB,{PAD}", "-b:a", "80k", "-f", "mp3", "-"))
        print(f"{'ok  ' if best[0][0] >= .97 else 'PRÜF'} {best[0][0]:.2f} {who}/{slug} | {best[2]}", flush=True)
