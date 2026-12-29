# /// script
# requires-python = ">=3.10,<3.13"
# dependencies = ["qwen-tts==0.1.1", "torch", "torchaudio", "faster-whisper", "requests", "num2words", "librosa", "soundfile"]
# [[tool.uv.index]]
# name = "pytorch-cpu"
# url = "https://download.pytorch.org/whl/cpu"
# explicit = true
# [tool.uv.sources]
# torch = { index = "pytorch-cpu" }
# torchaudio = { index = "pytorch-cpu" }
# ///
"""Erzeugt die Aufnahmen für alle Sätze aus data.js (braucht node, ffmpeg und espeak-ng).

    uv run --python 3.12 tools/make_audio.py                    nur fehlende
    uv run --python 3.12 tools/make_audio.py --force            alle neu
    uv run --python 3.12 tools/make_audio.py 0/bist-du-satt …   nur diese neu

Die Stimmen (künstlich entworfen, keine echten Personen) stehen in tools/stimmen/.
Jede Aufnahme wird geprüft: richtig verstanden? Frage am Ende gehoben? Tonlage passend?
Was durchfällt, wird neu versucht; der beste Versuch bleibt.
Neues landet erst in audio.neu/ und ersetzt audio/ am Schluss. Nach einem Abbruch
mit denselben Argumenten starten, dann geht es dort weiter.
Eigene Aufnahmen: einfach audio/<0=Mia|1=Ben>/<satz>.mp3 ersetzen.
"""
import difflib, json, re, shutil, subprocess, sys, time
from pathlib import Path

import librosa, numpy as np, soundfile as sf, torch
from faster_whisper import WhisperModel
from num2words import num2words
from qwen_tts import Qwen3TTSModel

ROOT = Path(__file__).resolve().parent.parent
OUT, NEW = ROOT / "audio", ROOT / "audio.neu"
REF_TEXT = ("Hallo! Schön, dass du da bist. Hast du gut geschlafen? Möchtest du heute mit mir spielen? "
            "Ja, ich freue mich schon darauf. Wer fängt an?")
VOICES = [("0-mia.wav", 200, 330), ("1-ben.wav", 95, 200)]   # Datei, erlaubte mittlere Tonhöhe in Hz
ROUNDS, ROUNDS_NUMBERS, BATCH, GOOD = 6, 3, 10, .97

def ffmpeg(wav, sr, dest):
    # Stille abschneiden, gleiche Lautheit, kurze Pause davor und danach
    wav = librosa.effects.trim(wav, top_db=40)[0]
    wav = wav * min(.09 / max(np.sqrt(np.mean(wav**2)), 1e-5), .85 / max(np.abs(wav).max(), 1e-5))
    wav = np.concatenate([np.zeros(sr // 5), wav, np.zeros(sr // 5)]).astype(np.float32)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "f32le", "-ar", str(sr), "-ac", "1", "-i", "-",
                    "-ar", "44100", "-b:a", "80k", str(dest)], input=wav.tobytes(), check=True)

def sounds(text):
    ipa = subprocess.run(["espeak-ng", "-v", "de", "-q", "--ipa", "--", text], capture_output=True, text=True, check=True).stdout
    return [c for c in ipa if c.isalpha() or c == "ː"]

def judge(text, wav, sr, lo, hi):
    """Punkte 0..1 und Befund."""
    heard = "".join(s.text for s in asr.transcribe(librosa.resample(wav, orig_sr=sr, target_sr=16000), language="de", beam_size=3)[0]).strip()
    score = difflib.SequenceMatcher(None, sounds(text.replace("·", "mal")), sounds(heard) if heard else [], autojunk=False).ratio()
    notes = [] if score >= GOOD else [f"verstanden: {heard}"]
    trimmed = librosa.effects.trim(wav, top_db=40)[0]
    f0, voiced, _ = librosa.pyin(trimmed, fmin=60, fmax=450, sr=sr)
    f = f0[~np.isnan(f0)]
    if len(f) < 12 or len(f) < .25 * len(f0):
        return score - .3, notes + ["kaum Stimme (gehaucht?)"]
    mid = float(np.median(f)); rise = float(12 * np.log2(np.median(f[-6:]) / mid))
    if not lo <= mid <= hi:
        score -= .15; notes.append(f"Tonlage {mid:.0f} Hz")
    if text.endswith("?") and not text.startswith("Wer") and rise < 1:
        score -= .15; notes.append(f"Frage steigt nicht ({rise:+.1f})")
    if text.endswith(".") and rise > 2.5:
        score -= .15; notes.append(f"Aussage klingt wie Frage ({rise:+.1f})")
    return score, notes

args = sys.argv[1:]
force, only = "--force" in args, {a for a in args if not a.startswith("--")}
js = "const d=require('./data.js');console.log(JSON.stringify(d.allLines().map(t=>[d.slug(t),t])))"
lines = dict(json.loads(subprocess.check_output(["node", "-e", js], cwd=ROOT)))
wanted = {f"{w}/{s}": t for w in range(len(VOICES)) for s, t in lines.items()
          if (f"{w}/{s}" in only if only else force or not (OUT / str(w) / f"{s}.mp3").exists())}
if unknown := only - set(wanted):
    sys.exit(f"Unbekannt: {unknown}")
STATE = NEW / "stand.json"
state = json.loads(STATE.read_text()) if STATE.exists() else {}   # id -> {score, notes, tries}
print(len(wanted), "Aufnahmen,", sum(k in state for k in wanted), "davon schon versucht", flush=True)

def open_ids(w):
    # kurze Sätze zuerst, sie sind am wichtigsten
    ids = [k for k in wanted if k[0] == str(w)
           and state.get(k, {}).get("score", -1) < GOOD
           and state.get(k, {}).get("tries", 0) < (ROUNDS_NUMBERS if re.search(r"\d", wanted[k]) else ROUNDS)]
    return sorted(ids, key=lambda k: (state.get(k, {}).get("tries", 0), bool(re.search(r"\d", wanted[k])), len(wanted[k])))

if any(open_ids(w) for w in range(len(VOICES))):
    torch.set_num_threads(12)
    asr = WhisperModel("small", device="cpu", compute_type="int8", cpu_threads=12)
    tts = Qwen3TTSModel.from_pretrained("Qwen/Qwen3-TTS-12Hz-1.7B-Base", device_map="cpu", dtype=torch.bfloat16)  # halber Speicher, gleiche Qualität
    t0 = time.time()
    for w, (ref, lo, hi) in enumerate(VOICES):
        (NEW / str(w)).mkdir(parents=True, exist_ok=True)
        prompt = tts.create_voice_clone_prompt(ref_audio=str(ROOT / "tools/stimmen" / ref), ref_text=REF_TEXT)
        while ids := open_ids(w)[:BATCH]:
            say = [re.sub(r"\d+", lambda m: num2words(int(m[0]), lang="de"), wanted[k].replace("·", "mal")) for k in ids]
            wavs, sr = tts.generate_voice_clone(text=say, language=["German"] * len(ids), voice_clone_prompt=prompt * len(ids), max_new_tokens=120)
            for k, wav in zip(ids, wavs):
                score, notes = judge(wanted[k], wav, sr, lo, hi)
                old = state.get(k, {"score": -1, "notes": [], "tries": 0})
                if score > old["score"]:
                    ffmpeg(wav, sr, NEW / f"{k}.mp3")
                    old = {**old, "score": round(float(score), 3), "notes": notes}
                state[k] = {**old, "tries": old["tries"] + 1}
            STATE.write_text(json.dumps(state, ensure_ascii=False, indent=0))
            print(f"[{(time.time()-t0)/60:.0f} min] Stimme {w}: gut {sum(state.get(k,{}).get('score',-1)>=GOOD for k in wanted if k[0]==str(w))}, noch offen {len(open_ids(w))}", flush=True)

missing = [k for k in wanted if not (NEW / f"{k}.mp3").exists()]
if missing:
    sys.exit(f"Fehlen noch: {missing}")
for k in wanted:
    (OUT / k).parent.mkdir(parents=True, exist_ok=True)
    shutil.move(NEW / f"{k}.mp3", OUT / f"{k}.mp3")
for k, v in sorted(state.items(), key=lambda x: x[1]["score"]):
    if v["score"] < GOOD:
        print(f"PRÜF {v['score']:.2f} {k} | {'; '.join(v['notes'])}")
shutil.rmtree(NEW)
print("fertig,", len(wanted), "ersetzt")
