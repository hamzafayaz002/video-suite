"""Chatterbox worker: synthesise a list of phrases with Resemble AI's Chatterbox (MIT). Runs inside
$VS_HOME/tts-venv (installed by `vs setup --voice-pro`), not the main studio env, because it pins its own torch.
Called by vedit.voice; not meant to be run by hand.

  tts-venv/bin/python tts_chatterbox.py JOBS.json
JOBS.json: {"ref": "voice.wav" | null, "exaggeration": 0.5, "cfg": 0.5, "items": [{"text": "...", "out": "01.wav"}]}
"""

import json
import sys
import time

import torch
import torchaudio as ta
from chatterbox.tts import ChatterboxTTS


def main() -> None:
    jobs = json.loads(open(sys.argv[1]).read())
    torch.set_num_threads(max(1, torch.get_num_threads()))
    device = "cuda" if torch.cuda.is_available() else ("mps" if torch.backends.mps.is_available() else "cpu")
    model = ChatterboxTTS.from_pretrained(device=device)
    for k, item in enumerate(jobs["items"]):
        t = time.time()
        torch.manual_seed(jobs.get("seed", 7) + k)  # same script, same performance
        wav = model.generate(item["text"], audio_prompt_path=jobs.get("ref"),
                             exaggeration=item.get("exaggeration", jobs.get("exaggeration", 0.5)),
                             cfg_weight=item.get("cfg", jobs.get("cfg", 0.5)))
        ta.save(item["out"], wav, model.sr)
        print(f"chatterbox {k + 1}/{len(jobs['items'])} {time.time() - t:.0f}s", file=sys.stderr, flush=True)


if __name__ == "__main__":
    main()
