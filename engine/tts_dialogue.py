"""
LOCAL AI VIDEO STUDIO : génération d'un dialogue avec Qwen3-TTS VoiceDesign (appelé par le backend).

Entrée (--input, JSON UTF-8) :
  {"language": "French",
   "voices": {"robot": "description de la voix", ...},
   "lines":  [{"character": "robot", "text": "..."}, ...]}
Sorties : --output (WAV PCM 16 bits) et --timing (JSON : début et fin de chaque réplique).
"""
import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np
import soundfile as sf
import torch
from qwen_tts import Qwen3TTSModel

MODEL_DIR = Path(r"D:\AI\models\qwen3-tts-1.7b-voicedesign")
LEAD, GAP, TAIL = 0.4, 0.5, 1.5


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--output", required=True)
    ap.add_argument("--timing", required=True)
    a = ap.parse_args()
    req = json.loads(Path(a.input).read_text(encoding="utf-8"))
    lines, voices, lang = req["lines"], req["voices"], req.get("language", "French")

    t0 = time.time()
    model = Qwen3TTSModel.from_pretrained(str(MODEL_DIR), device_map="cuda:0", dtype=torch.bfloat16,
                                          attn_implementation="sdpa")
    t_load = time.time() - t0
    wavs, sr = model.generate_voice_design(text=[l["text"] for l in lines], language=[lang] * len(lines),
                                           instruct=[voices[l["character"]] for l in lines])
    t_gen = time.time() - t0 - t_load

    pieces, timing, cursor = [np.zeros(int(LEAD * sr), dtype=np.float32)], [], LEAD
    for l, w in zip(lines, wavs):
        w = np.asarray(w, dtype=np.float32).reshape(-1)
        if w.size == 0:
            print(f"ERREUR : réplique vide pour {l['character']}", file=sys.stderr)
            return 2
        w = w / (float(np.max(np.abs(w))) or 1.0) * 0.89
        timing.append({"personnage": l["character"], "texte": l["text"], "debut_s": round(cursor, 2),
                       "fin_s": round(cursor + len(w) / sr, 2)})
        pieces += [w, np.zeros(int(GAP * sr), dtype=np.float32)]
        cursor += len(w) / sr + GAP
    pieces.append(np.zeros(int(TAIL * sr), dtype=np.float32))
    audio = np.concatenate(pieces)
    out = Path(a.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    sf.write(out, audio, sr, subtype="PCM_16")
    info = {"wav": str(out), "sample_rate": sr, "duree_totale_s": round(len(audio) / sr, 2),
            "fin_parole_s": timing[-1]["fin_s"], "repliques": timing, "chargement_s": round(t_load, 1),
            "generation_s": round(t_gen, 1), "vram_max_gb": round(torch.cuda.max_memory_allocated() / 1024**3, 2)}
    Path(a.timing).write_text(json.dumps(info, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(info, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
