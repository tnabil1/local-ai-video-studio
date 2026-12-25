"""Vérification des fichiers produits (ffprobe) et sous-titres SRT."""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path


class MediaError(RuntimeError):
    pass


def probe(path: Path) -> dict:
    exe = shutil.which("ffprobe")
    if not exe:
        raise MediaError("ffprobe introuvable : installez FFmpeg (scripts\\phase1_etape2.ps1).")
    r = subprocess.run([exe, "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)],
                       capture_output=True, text=True, timeout=60)
    if r.returncode != 0:
        raise MediaError(f"Fichier illisible : {r.stderr.strip()[:500]}")
    return json.loads(r.stdout or "{}")


def validate_video(path: Path, expect_audio: bool = True, expected_duration: float | None = None) -> dict:
    if not path.is_file() or path.stat().st_size == 0:
        raise MediaError(f"Fichier absent ou vide : {path}")
    info = probe(path)
    streams = info.get("streams", [])
    v = [s for s in streams if s.get("codec_type") == "video"]
    a = [s for s in streams if s.get("codec_type") == "audio"]
    if not v:
        raise MediaError("Aucune piste vidéo dans le fichier produit.")
    if expect_audio and not a:
        raise MediaError("Aucune piste audio dans le fichier produit.")
    dur = float(info.get("format", {}).get("duration", 0) or 0)
    if dur <= 0:
        raise MediaError("Durée nulle.")
    if expected_duration and abs(dur - expected_duration) > max(0.5, 0.1 * expected_duration):
        raise MediaError(f"Durée inattendue : {dur:.2f} s au lieu de {expected_duration:.2f} s.")
    return {
        "size_mb": round(path.stat().st_size / 1e6, 2), "duration_s": round(dur, 3),
        "width": v[0].get("width"), "height": v[0].get("height"), "fps": v[0].get("r_frame_rate"),
        "video_codec": v[0].get("codec_name"),
        "audio": [{"codec": s.get("codec_name"), "sample_rate": s.get("sample_rate"), "channels": s.get("channels")} for s in a],
    }


def _ts(t: float) -> str:
    ms = int(round(t * 1000))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02}:{m:02}:{s:02},{ms:03}"


def write_srt(lines: list[dict], path: Path) -> Path:
    blocks = [f"{i}\n{_ts(l['debut_s'])} --> {_ts(l['fin_s'])}\n{l['texte']}\n" for i, l in enumerate(lines, 1)]
    path.write_text("\n".join(blocks), encoding="utf-8")
    return path


def mix(video: Path, tracks: list[dict], out: Path, duration: float) -> dict:
    """Mixe les pistes audio sur la vidéo (copie du flux vidéo, sans réencodage).

    tracks : [{"id", "label", "volume", "path" ou "source": "video", "duck": bool (atténue la musique), "fade_out": bool}]
    La musique est atténuée automatiquement sous la piste marquée duck=True. Sortie AAC 48 kHz stéréo, -16 LUFS.
    """
    exe = shutil.which("ffmpeg")
    if not exe:
        raise MediaError("ffmpeg introuvable : installez FFmpeg (scripts\\phase1_etape2.ps1).")
    tmp = out.with_suffix(".tmp.mp4")
    active = [t for t in tracks if t.get("volume", 0) > 0]
    if not active:
        cmd = [exe, "-y", "-loglevel", "error", "-i", str(video), "-map", "0:v", "-c:v", "copy", "-an", "-t", f"{duration:.3f}", str(tmp)]
    else:
        inputs, parts, labels, idx = ["-i", str(video)], [], [], 1
        duck_src = None
        for i, t in enumerate(active):
            if t.get("source") == "video":
                src = "0:a"
            else:
                inputs += ["-i", str(t["path"])]
                src = f"{idx}:a"
                idx += 1
            chain = (f"[{src}]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,"
                     f"volume={t['volume']:.3f},apad,atrim=0:{duration:.3f}")
            if t.get("fade_out") and duration > 2:
                chain += f",afade=t=out:st={duration - 1.5:.3f}:d=1.5"
            if t.get("duck") and duck_src is None:
                parts.append(chain + f",asplit=2[t{i}][sc]")
                duck_src = "sc"
            else:
                parts.append(chain + f"[t{i}]")
            labels.append(f"t{i}")
        if duck_src:
            for i, t in enumerate(active):
                if t["id"] == "musique":
                    parts.append(f"[t{i}][sc]sidechaincompress=threshold=0.02:ratio=6:attack=20:release=250[d{i}]")
                    labels[i] = f"d{i}"
                    break
            else:
                parts.append("[sc]anullsink")
        parts.append("".join(f"[{l}]" for l in labels) +
                     f"amix=inputs={len(labels)}:normalize=0:duration=longest,atrim=0:{duration:.3f},"
                     "loudnorm=I=-16:TP=-1.5:LRA=11,aresample=48000[mix]")
        cmd = [exe, "-y", "-loglevel", "error", *inputs, "-filter_complex", ";".join(parts), "-map", "0:v", "-map", "[mix]",
               "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2", "-t", f"{duration:.3f}", str(tmp)]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
    if r.returncode != 0:
        tmp.unlink(missing_ok=True)
        raise MediaError("Mixage impossible : " + r.stderr.strip()[-1500:])
    tmp.replace(out)
    return validate_video(out, expect_audio=bool(active), expected_duration=duration)
