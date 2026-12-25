"""Outil commun aux scripts de test : démarre ComfyUI, exécute un workflow, mesure le GPU, récupère les fichiers."""
import json, shutil, subprocess, sys, threading, time, urllib.error, urllib.request, uuid
from pathlib import Path

COMFY = Path(r"D:\AI\ComfyUI")
OUTDIR = Path(r"D:\AI\outputs")
BASE = "http://127.0.0.1:8188"


def http(method, path, data=None, timeout=30):
    req = urllib.request.Request(BASE + path, method=method, data=json.dumps(data).encode() if data is not None else None,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode() or "{}")


def ffprobe(p):
    return json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(p)],
                                     capture_output=True, text=True).stdout or "{}")


class Gpu(threading.Thread):
    def __init__(self):
        super().__init__(daemon=True); self.s = []; self.stop = False
        self.exe = shutil.which("nvidia-smi") or r"C:\Windows\System32\nvidia-smi.exe"

    def run(self):
        while not self.stop:
            try:
                o = subprocess.run([self.exe, "--query-gpu=memory.used,temperature.gpu,power.draw", "--format=csv,noheader,nounits"],
                                   capture_output=True, text=True, timeout=5).stdout.split(",")
                self.s.append([float(x) for x in o])
            except Exception:
                pass
            time.sleep(1)

    def summary(self):
        if not self.s: return {}
        return {k: {"max": max(r[i] for r in self.s), "avg": round(sum(r[i] for r in self.s) / len(self.s), 1)}
                for i, k in enumerate(("vram_mib", "temp_c", "power_w"))}


class Comfy:
    def __init__(self, log_path: Path):
        self.log_path, self.proc = log_path, None

    def __enter__(self):
        try:
            http("GET", "/system_stats", timeout=3)
            raise RuntimeError("Un ComfyUI tourne déjà : lancez scripts\\arreter_studio.ps1 puis relancez.")
        except (urllib.error.URLError, ConnectionError, OSError):
            pass
        self.log = open(self.log_path, "w", encoding="utf-8", errors="replace")
        self.proc = subprocess.Popen([sys.executable, "main.py", "--listen", "127.0.0.1", "--port", "8188",
                                      "--output-directory", str(OUTDIR), "--disable-auto-launch"],
                                     cwd=COMFY, stdout=self.log, stderr=subprocess.STDOUT)
        for _ in range(150):
            try:
                http("GET", "/system_stats", timeout=3); return self
            except Exception:
                if self.proc.poll() is not None: raise RuntimeError(f"ComfyUI s'est arrêté, voir {self.log_path}")
                time.sleep(2)
        raise TimeoutError("ComfyUI n'a pas démarré")

    def run(self, wf: dict, timeout=1800):
        """Exécute un workflow ; retourne (fichiers produits, secondes, résumé GPU)."""
        gpu = Gpu(); gpu.start(); t0 = time.time()
        try:
            try:
                pid = http("POST", "/prompt", {"prompt": wf, "client_id": uuid.uuid4().hex})["prompt_id"]
            except urllib.error.HTTPError as e:
                raise RuntimeError("Workflow refusé : " + e.read().decode(errors="replace")[:3000])
            last = 0
            while True:
                time.sleep(2)
                h = http("GET", f"/history/{pid}")
                if pid in h and h[pid].get("status", {}).get("status_str") in ("success", "error"):
                    break
                if self.proc.poll() is not None: raise RuntimeError("ComfyUI s'est arrêté pendant la génération")
                el = time.time() - t0
                if el > timeout: raise TimeoutError("Délai dépassé")
                if el - last >= 30:
                    last = el; print(f"   ... {int(el)} s, VRAM {gpu.s[-1][0] if gpu.s else '?'} Mio", flush=True)
        finally:
            gpu.stop = True
        st = h[pid]["status"]
        if st.get("status_str") != "success":
            raise RuntimeError("Erreur ComfyUI : " + json.dumps(st.get("messages"), ensure_ascii=False)[-3000:])
        files = [OUTDIR / f.get("subfolder", "") / f["filename"] for o in h[pid]["outputs"].values()
                 for k in ("audio", "videos", "images", "gifs") for f in o.get(k, [])]
        return files, round(time.time() - t0, 1), gpu.summary()

    def __exit__(self, *exc):
        if self.proc:
            self.proc.terminate()
            try: self.proc.wait(30)
            except Exception: self.proc.kill()
            self.log.close()
        return False
