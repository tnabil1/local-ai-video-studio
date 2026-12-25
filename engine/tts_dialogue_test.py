"""
LOCAL AI VIDEO STUDIO - Phase 2E : génération d'un dialogue français avec Qwen3-TTS (VoiceDesign).

Chaque personnage reçoit une voix décrite en langage naturel. Les répliques sont assemblées
avec des pauses, puis enregistrées en WAV dans le dossier d'entrée de ComfyUI, avec un fichier
JSON de minutage (début et fin de chaque réplique) pour les futurs sous-titres.

Usage :
    D:\\AI\\tts\\.venv\\Scripts\\python.exe engine\\tts_dialogue_test.py
"""
import json, sys, time
from pathlib import Path

import numpy as np
import soundfile as sf
import torch
from qwen_tts import Qwen3TTSModel

MODEL_DIR = Path(r"D:\AI\models\qwen3-tts-1.7b-voicedesign")
OUT_WAV = Path(r"D:\AI\ComfyUI\input\dialogue_test.wav")
ROOT = Path(__file__).resolve().parent.parent

CHARACTERS = {
    "robot": "A small cartoon robot child, bright high-pitched voice, curious and enthusiastic, slightly metallic, fast lively pace.",
    "hibou": "A very old wise owl, deep warm and slow male voice, gentle and amused, calm grandfatherly tone.",
}
LINES = [
    ("robot", "Dis, monsieur Hibou, pourquoi les étoiles brillent la nuit ?"),
    ("hibou", "Parce qu'elles ont peur du noir, mon petit."),
]
LEAD, GAP, TAIL = 0.4, 0.5, 1.5   # secondes de silence : début, entre répliques, fin (marge)


def main():
    t0 = time.time()
    model = Qwen3TTSModel.from_pretrained(str(MODEL_DIR), device_map="cuda:0", dtype=torch.bfloat16,
                                          attn_implementation="sdpa")
    t_load = time.time() - t0
    wavs, sr = model.generate_voice_design(
        text=[t for _, t in LINES], language=["French"] * len(LINES),
        instruct=[CHARACTERS[c] for c, _ in LINES])
    t_gen = time.time() - t0 - t_load

    pieces, timing, cursor = [np.zeros(int(LEAD * sr), dtype=np.float32)], [], LEAD
    for (char, text), w in zip(LINES, wavs):
        w = np.asarray(w, dtype=np.float32).reshape(-1)
        peak = float(np.max(np.abs(w))) or 1.0
        w = w / peak * 0.89                      # normalisation à -1 dBFS
        timing.append({"personnage": char, "texte": text, "debut_s": round(cursor, 2),
                       "fin_s": round(cursor + len(w) / sr, 2)})
        pieces += [w, np.zeros(int(GAP * sr), dtype=np.float32)]
        cursor += len(w) / sr + GAP
    pieces.append(np.zeros(int(TAIL * sr), dtype=np.float32))
    audio = np.concatenate(pieces)
    OUT_WAV.parent.mkdir(parents=True, exist_ok=True)
    sf.write(OUT_WAV, audio, sr, subtype="PCM_16")

    speech_end = timing[-1]["fin_s"]
    info = {"wav": str(OUT_WAV), "sample_rate": sr, "duree_totale_s": round(len(audio) / sr, 2),
            "fin_parole_s": speech_end, "repliques": timing,
            "chargement_s": round(t_load, 1), "generation_s": round(t_gen, 1),
            "vram_max_gb": round(torch.cuda.max_memory_allocated() / 1024**3, 2)}
    (ROOT / "reports" / "phase2E_tts.json").write_text(json.dumps(info, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(info, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
