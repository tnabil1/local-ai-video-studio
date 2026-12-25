# Local AI Video Studio

A web app that turns a text prompt into a video with French dialogue, music and sound effects, running entirely on one consumer GPU. No cloud API, no per-video credits.

![Generated clip: a cat chef and a mouse talking in a kitchen](docs/images/demo.gif)

*Generated locally from one prompt and two lines of dialogue (the GIF is silent and downscaled).*

![Chat-style interface](docs/images/interface_clair.png)

## What it does

- **Two video models to choose from:** LTX-2.5 (fast, native audio) and Wan 2.2 14B (more detail, slower, silent).
- **Exact dialogue:** Qwen3-TTS speaks the script first, then LTX-2.5 animates the scene from that audio. This avoids the invented speech that native audio produced at the end of a clip.
- **Layered sound:** music (ACE-Step 1.5), ambience (Stable Audio 3 Small SFX), automatic ducking under voices, loudness normalisation, and remixing without regenerating the video.
- **GPU job queue:** one job at a time, live progress over WebSocket, cancel, retry, and recovery of jobs interrupted by a crash.
- **Checks:** every MP4 is validated with ffprobe, and options are disabled when their model files are missing or incomplete.

## Architecture

```
React + TypeScript + Tailwind
        | REST + WebSocket
FastAPI ---- SQLite (jobs)
        |
Single-GPU worker
   |-- ComfyUI (separate process): video, music, ambience
   |-- Qwen3-TTS (separate process): voices
   '-- FFmpeg: mixing, validation, subtitles
```

Inference runs outside the API process, so a CUDA crash or an out-of-memory error does not take the app down.

## Measured performance

RTX 5090 Laptop (24 GB VRAM), 64 GB RAM, Windows 11. One run each, model loading included.

| Generation | Time | Peak VRAM |
|---|---|---|
| LTX-2.5, one pass, 960x544, 5 s | 90 s | 23.6 GB |
| LTX-2.5, two passes, 1280x704, 5 s | 102 s | 23.8 GB |
| LTX-2.5 with two-voice dialogue, 1280x704, 9 s, through the API | 196 s | 24.0 GB |
| Wan 2.2 14B, 1280x720, 5 s | 447 s | 20.8 GB |

VRAM figures come from `nvidia-smi` or NVML, in thousands of MiB. Notes and failed experiments are in [`reports/`](reports) (French).

## Status

| Part | State |
|---|---|
| Video generation, dialogue, API, job queue | Working, tested on the machine above |
| Music, ambience, mixing, Wan 2.2 | Models tested individually; integrated in the app and covered by simulated-engine tests |
| Persistent characters, series, video editor | Planned |

## Install

Requires Windows, an NVIDIA GPU (developed on 24 GB), Git, FFmpeg, [uv](https://docs.astral.sh/uv/), Node.js 22 or later, and about 90 GB free on `D:`. Models are stored in `D:\AI`. LTX-2.5 needs a Hugging Face account that has accepted its licence.

Run from the project folder, in this order:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\phase1_etape3.ps1            # Python 3.12 and PyTorch
powershell -ExecutionPolicy Bypass -File .\scripts\phase2_etapeA_comfyui.ps1    # ComfyUI
powershell -ExecutionPolicy Bypass -File .\scripts\phase2_etapeB_modeles.ps1    # LTX-2.5 (36 GB)
uv pip install --python .venv\Scripts\python.exe -r backend\requirements.txt
cd frontend; npm install; npm run build; cd ..
powershell -ExecutionPolicy Bypass -File .\scripts\lancer_studio.ps1            # http://127.0.0.1:8000
```

The app's "Modèles installés" page names the script that installs each optional model.

## Tests

```powershell
cd backend; ..\.venv\Scripts\python.exe -m pytest -q
```

37 tests cover validation, workflow graphs, the queue, cancellation, crash recovery, mixing and WebSocket events. They use a simulated engine built on FFmpeg, so no GPU is needed.

## Model licences

No model weights are included. Each model keeps its own licence:

| Model | Licence |
|---|---|
| LTX-2.5 | LTX-2.x Community License: free commercial use under $10M annual revenue |
| Wan 2.2, Qwen3-TTS | Apache 2.0 |
| ACE-Step 1.5 | MIT |
| Stable Audio 3 Small SFX | Stability AI Community License: free under $1M annual revenue |

More documentation, in French: [`docs/`](docs), [`DEVELOPPEMENT.md`](DEVELOPPEMENT.md).
