"""Record a voiceover phrase by phrase and time every word.

  vs voice PROJECT [--engine kokoro|chatterbox] [--voice af_heart] [--whisper base]
             [--exaggeration 0.5] [--cfg 0.5] [--ref my_voice.wav]

Engines:
  kokoro      fast (seconds), light, clear; 50+ built-in voices (--voice). Default when --voice-pro is not installed.
  chatterbox  Resemble AI Chatterbox (MIT): far more natural and expressive narration, ~7x slower than real time on
              a CPU (a 40 s voiceover takes ~5-7 min). Needs `vs setup --voice-pro`. --exaggeration 0.3 calm,
              0.5 natural, 0.7+ dramatic; --cfg 0.3-0.5 (lower = slower, more deliberate delivery). --ref clones the
              voice in a 10-20 s clean WAV the speaker has consented to (e.g. the user's own recording).
              Output carries Resemble's inaudible PerTh watermark.

Reads PROJECT/script.txt, one phrase per line:   scene|speed|pause_after|text
  scene        id of the scene the phrase belongs to (lowercase word, e.g. hook, problem, cta)
  speed        1.0 = normal; 0.9 slows a punchline, 1.1 speeds a list
  pause_after  seconds of silence after the phrase (0.15 between list items, 0.5-0.8 before a reveal)
Lines starting with # are ignored.

Writes PROJECT/assets/vo/voice.wav, PROJECT/assets/vo/ph/NN.wav and PROJECT/timing.json:
  {"total": s, "scenes": [{id, vo_start, start, end, dur}], "phrases": [{n, scene, text, start, end, words: [{text, start, end}]}]}
Each scene starts where the previous one ends and ends 0.1 s before the next scene's first word.
Voices: af_heart (warm female, default), am_michael, am_adam, bf_emma, bm_george and the rest of Kokoro v1.0.
"""

import argparse
import json
import os
from pathlib import Path

import numpy as np
import soundfile as sf

SR = 24000
LEAD = 0.15
VS_HOME = Path(os.environ.get("VS_HOME", Path.home() / ".video-studio"))


def read_script(path: Path) -> list[tuple[str, float, float, str]]:
    rows = []
    for line in path.read_text().splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        scene, speed, pause, text = line.split("|", 3)
        rows.append((scene.strip(), float(speed), float(pause), text.strip()))
    return rows


def synth_kokoro(rows: list, voice: str) -> list:
    from kokoro_onnx import Kokoro
    kdir = VS_HOME / "models" / "kokoro"
    kokoro = Kokoro(str(kdir / "kokoro-v1.0.onnx"), str(kdir / "voices-v1.0.bin"))
    out = []
    for _, speed, _, text in rows:
        samples, sr = kokoro.create(text, voice=voice, speed=speed, lang="en-us")
        out.append(resample(samples.astype(np.float32), sr))
    return out


def resample(x: np.ndarray, sr: int) -> np.ndarray:
    if sr == SR:
        return x
    n = int(round(len(x) * SR / sr))
    return np.interp(np.linspace(0, len(x) - 1, n), np.arange(len(x)), x).astype(np.float32)


def synth_chatterbox(rows: list, ph_dir: Path, tts_py: Path, a) -> list:
    """Run the Chatterbox worker in its own env, then apply each line's speed with ffmpeg atempo (pitch kept)."""
    import subprocess
    import tempfile
    if not tts_py.exists():
        raise SystemExit("Chatterbox is not installed: run `vs setup --voice-pro` (or use --engine kokoro)")
    items = [{"text": text, "out": str(ph_dir / f"raw{n:02d}.wav")} for n, (_, _, _, text) in enumerate(rows, 1)]
    jobs = {"ref": str(a.ref) if a.ref else None, "exaggeration": a.exaggeration, "cfg": a.cfg, "items": items}
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
        json.dump(jobs, f)
    env = dict(os.environ, HF_HOME=os.environ.get("HF_HOME", str(VS_HOME / "models" / "hf")))
    subprocess.run([str(tts_py), str(Path(__file__).with_name("tts_chatterbox.py")), f.name], check=True, env=env)
    out = []
    for (_, speed, _, _), item in zip(rows, items):
        src = item["out"]
        if abs(speed - 1.0) > 0.01:
            tmp = src.replace(".wav", "_t.wav")
            subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", src, "-filter:a", f"atempo={speed}", tmp], check=True)
            src = tmp
        x, sr = sf.read(src, dtype="float32")
        out.append(resample(x if x.ndim == 1 else x.mean(1), sr))
    return out


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("project", type=Path)
    p.add_argument("--engine", choices=["kokoro", "chatterbox"], default=None,
                   help="default: chatterbox when installed (vs setup --voice-pro), else kokoro")
    p.add_argument("--voice", default="af_heart", help="Kokoro voice")
    p.add_argument("--exaggeration", type=float, default=0.5, help="Chatterbox emotion intensity")
    p.add_argument("--cfg", type=float, default=0.5, help="Chatterbox pacing/guidance")
    p.add_argument("--ref", type=Path, default=None, help="Chatterbox: reference voice WAV (with the speaker's consent)")
    p.add_argument("--whisper", default="base", help="tiny, base, small (bigger = better word timing, slower)")
    a = p.parse_args()

    from faster_whisper import WhisperModel

    root = a.project
    rows = read_script(root / "script.txt")
    tts_py = VS_HOME / "tts-venv" / "bin" / "python"
    engine = a.engine or ("chatterbox" if tts_py.exists() else "kokoro")
    ph_dir = root / "assets" / "vo" / "ph"
    ph_dir.mkdir(parents=True, exist_ok=True)
    raw = synth_chatterbox(rows, ph_dir, tts_py, a) if engine == "chatterbox" else synth_kokoro(rows, a.voice)
    print(f"engine: {engine}", flush=True)
    whisper = WhisperModel(a.whisper, device="cpu", compute_type="int8", download_root=str(VS_HOME / "models" / "whisper"))
    audio, t, phrases = [np.zeros(int(LEAD * SR), np.float32)], LEAD, []
    for n, (scene, speed, pause, text) in enumerate(rows, 1):
        samples = raw[n - 1]
        nz = np.nonzero(np.abs(samples) > 0.01)[0]  # trim leading/trailing silence
        samples = samples[max(0, nz[0] - 600): nz[-1] + 1200].astype(np.float32)
        sf.write(ph_dir / f"{n:02d}.wav", samples, SR)
        segs, _ = whisper.transcribe(str(ph_dir / f"{n:02d}.wav"), word_timestamps=True, language="en")
        words = [{"text": w.word.strip(), "start": round(t + w.start, 3), "end": round(t + w.end, 3)} for s in segs for w in s.words]
        if not words:  # whisper heard nothing: spread the script words evenly so timing still works
            ws = text.split()
            words = [{"text": w, "start": round(t + i * len(samples) / SR / len(ws), 3),
                      "end": round(t + (i + 1) * len(samples) / SR / len(ws), 3)} for i, w in enumerate(ws)]
        dur = len(samples) / SR
        phrases.append({"n": n, "scene": scene, "text": text, "start": round(t, 3), "end": round(t + dur, 3), "words": words})
        audio += [samples, np.zeros(int(pause * SR), np.float32)]
        t += dur + pause
        print(f"{n:2d} {scene:10s} {dur:5.2f}s  {' '.join(w['text'] for w in words)}", flush=True)
    total = round(t, 2)
    sf.write(root / "assets" / "vo" / "voice.wav", np.concatenate(audio), SR)
    order = list(dict.fromkeys(ph["scene"] for ph in phrases))
    firsts = {s: next(ph["start"] for ph in phrases if ph["scene"] == s) for s in order}
    scenes, start = [], 0.0
    for i, s in enumerate(order):
        end = round(firsts[order[i + 1]] - 0.1, 3) if i + 1 < len(order) else total
        scenes.append({"id": s, "vo_start": firsts[s], "start": start, "end": end, "dur": round(end - start, 3)})
        start = end
    (root / "timing.json").write_text(json.dumps({"total": total, "scenes": scenes, "phrases": phrases}, indent=1))
    print(f"total {total}s, {len(scenes)} scenes -> {root / 'timing.json'}")


if __name__ == "__main__":
    main()
