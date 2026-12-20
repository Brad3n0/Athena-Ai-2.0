"""Explicit, short resource measurement. No model calls, writes or background sampler."""
from __future__ import annotations

import time
import psutil


def _processes(root):
    try:
        candidates = [root, *root.children(recursive=True)]
    except psutil.Error:
        candidates = [root]
    result = {}
    for proc in candidates:
        try:
            with proc.oneshot():
                t = proc.cpu_times()
                result[(proc.pid, proc.create_time())] = (t.user + t.system, proc.memory_info().rss)
        except (psutil.Error, OSError):
            pass
    return result


def measure(interval=.65, *, include_gpu=False):
    """Process tree and system load are different measurements.

    The current Athena server and its descendants only; an external Ollama
    daemon, other detached processes and the desktop browser may not be included.
    The summed RSS can count shared pages more than once.
    """
    interval = max(.25, min(2., float(interval)))
    root = psutil.Process()
    before = _processes(root)
    started = time.monotonic()
    system_cpu = psutil.cpu_percent(interval=interval)
    elapsed = max(.001, time.monotonic() - started)
    after = _processes(root)
    common = before.keys() & after.keys()
    cpu_seconds = sum(max(0., after[k][0] - before[k][0]) for k in common)
    cores = psutil.cpu_count() or 1
    memory = psutil.virtual_memory()
    gpu = None
    if include_gpu:
        try:
            from . import pcstatus
            gpu = pcstatus.gpu_live()
        except (OSError, ValueError, RuntimeError):
            pass
    return {
        "sample_seconds": round(elapsed, 2),
        "system_cpu_percent": round(system_cpu, 1),
        "system_ram_percent": memory.percent,
        "system_ram_available_gib": round(memory.available / 1024**3, 2),
        "athena_cpu_percent": round(min(100., 100*cpu_seconds/elapsed/cores), 2) if common else None,
        "athena_rss_mib": round(sum(item[1] for item in after.values()) / 1024**2, 1) if after else None,
        "process_count": len(after),
        "gpu": gpu,
        "gpu_sample_requested": include_gpu,
        "scope": "Athena server and visible descendants only. External model services, detached processes and browser UI may be excluded; summed RSS can include shared memory. GPU metrics describe the whole adapter, not Athena alone.",
    }
