"""Lecture de l'état du GPU NVIDIA (NVML), avec repli propre si indisponible."""
from __future__ import annotations

import logging
import time

log = logging.getLogger(__name__)
_nvml = None


def _init():
    global _nvml
    if _nvml is not None:
        return _nvml
    try:
        import pynvml
        pynvml.nvmlInit()
        _nvml = pynvml
    except Exception as e:  # pas de GPU NVIDIA ou pilote absent
        log.info("NVML indisponible : %s", e)
        _nvml = False
    return _nvml


def snapshot() -> dict:
    nv = _init()
    if not nv:
        return {"available": False}
    try:
        h = nv.nvmlDeviceGetHandleByIndex(0)
        mem = nv.nvmlDeviceGetMemoryInfo(h)
        name = nv.nvmlDeviceGetName(h)
        util = nv.nvmlDeviceGetUtilizationRates(h)
        try:
            power = nv.nvmlDeviceGetPowerUsage(h) / 1000.0
        except Exception:
            power = None
        return {
            "available": True, "name": name.decode() if isinstance(name, bytes) else name,
            "vram_total_mib": round(mem.total / 2**20), "vram_used_mib": round(mem.used / 2**20),
            "temperature_c": nv.nvmlDeviceGetTemperature(h, nv.NVML_TEMPERATURE_GPU),
            "utilization_pct": util.gpu, "power_w": round(power, 1) if power else None, "t": time.time(),
        }
    except Exception as e:
        log.warning("Lecture NVML impossible : %s", e)
        return {"available": False, "error": str(e)}


class Sampler:
    """Accumule des mesures pendant une tâche pour en tirer max et moyenne."""
    def __init__(self) -> None:
        self.samples: list[dict] = []

    def add(self, snap: dict) -> None:
        if snap.get("available"):
            self.samples.append(snap)

    def summary(self) -> dict:
        def stat(key):
            v = [s[key] for s in self.samples if s.get(key) is not None]
            return {"max": max(v), "avg": round(sum(v) / len(v), 1)} if v else None
        return {"n": len(self.samples), "vram_used_mib": stat("vram_used_mib"), "temperature_c": stat("temperature_c"),
                "power_w": stat("power_w"), "utilization_pct": stat("utilization_pct")}
