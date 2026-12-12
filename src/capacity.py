"""One local preflight. Unknown measurements must never mean idle."""

import json
import math
import os
import platform
import re
import shutil
import subprocess as sp
from pathlib import Path


def settings(root):
    path = root / "betrieb.json"
    if path.is_symlink() or not path.is_file():
        raise ValueError("betrieb.json fehlt oder ist verlinkt.")
    from skill_library import unique

    data = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique)
    keys = {
        "max_last_pro_cpu",
        "min_ram_mib",
        "min_frei_mib",
        "mac_max_mbps",
        "mac_max_tps",
        "linux_max_io_psi",
        "handoff_nach_minuten",
        "handoff_ab_verbrauch_prozent",
        "takt_sekunden",
        "issue_sekunden",
    }
    if (
        not isinstance(data, dict)
        or set(data) != keys
        or not all(type(v) in (float, int) and 0 < v <= 1e9 for v in data.values())
        or data["linux_max_io_psi"] > 100
        or data["handoff_ab_verbrauch_prozent"] > 100
        or data["takt_sekunden"] < 5
        or data["issue_sekunden"] < 15
        or data["handoff_nach_minuten"] < 1
    ):
        raise ValueError("Ungültige Grenzwerte in betrieb.json.")
    return data


def io_mac(output):
    rows = [s.split() for s in output.splitlines() if s.strip()]
    if (
        len(rows) < 4
        or len(rows[-1]) % 3
        or len(rows[-1]) != len(rows[-2])
        or rows[-3] != ["KB/t", "tps", "MB/s"] * (len(rows[-1]) // 3)
    ):
        raise ValueError("I/O-Intervall von iostat unvollständig.")
    row = list(map(float, rows[-1]))
    if not all(math.isfinite(x) and x >= 0 for x in row):
        raise ValueError("I/O-Werte unplausibel.")
    return sum(row[2::3]), sum(row[1::3])


def io_linux(output):
    found = re.search(r"^some\s+avg10=(\d+(?:\.\d+)?)\s", output + " ", re.M)
    if not found or float(found[1]) > 100:
        raise ValueError("I/O-Staudruck nicht lesbar.")
    return float(found[1])


def memory_mac(output):
    size = re.search(r"page size of (\d+) bytes", output)
    pages = [re.search("^Pages " + label + r":\s*(\d+)\.", output, re.M) for label in ("free", "inactive")]
    if not size or not all(pages):
        raise ValueError("vm_stat unvollständig.")
    return sum(int(p[1]) for p in pages) * int(size[1]) // (1024**2)


def measure(root):
    def read(*args):
        return sp.check_output(
            args,
            stdin=sp.DEVNULL,
            stderr=sp.DEVNULL,
            text=True,
            timeout=6,
            env={"LC_ALL": "C", "PATH": "/usr/bin:/usr/sbin:/bin:/sbin"},
        )

    try:
        system = platform.system()
        if system == "Darwin":
            mbps, tps = io_mac(read("/usr/sbin/iostat", "-d", "-n", "99", "-w", "1", "-c", "2"))
            memory = memory_mac(read("/usr/bin/vm_stat"))
            io = dict(io_mbps=mbps, io_tps=tps)
        elif system == "Linux":
            io = dict(io_psi=io_linux(Path("/proc/pressure/io").read_text()))
            available = re.search(r"^MemAvailable:\s*(\d+) kB", Path("/proc/meminfo").read_text(), re.M)
            if not available:
                raise ValueError("MemAvailable fehlt.")
            memory = int(available[1]) // 1024
        else:
            raise ValueError("Plattform unbekannt.")
        cpu = len(os.sched_getaffinity(0)) if hasattr(os, "sched_getaffinity") else os.cpu_count()
        if not cpu:
            raise ValueError("CPU-Anzahl unbekannt.")
        return dict(
            memory_mib=memory,
            free_mib=shutil.disk_usage(root).free // (1024**2),
            load=round(os.getloadavg()[0] / cpu, 4),
            **io,
        )
    except (ValueError, OSError, sp.SubprocessError) as err:
        raise ValueError("Rechnerlast oder I/O unbekannt. iostat und vm_stat bzw. /proc/pressure/io prüfen.") from err


def check(root):
    cfg = settings(root)
    m = measure(root)
    rules = [
        ("memory_mib", "min_ram_mib", "RAM"),
        ("free_mib", "min_frei_mib", "Freier Speicher"),
        ("load", "max_last_pro_cpu", "Last je CPU"),
    ]
    if "io_psi" in m:
        rules.append(("io_psi", "linux_max_io_psi", "I/O PSI"))
    else:
        rules += [("io_mbps", "mac_max_mbps", "I/O MB/s"), ("io_tps", "mac_max_tps", "I/O tps")]
    for key, limit, label in rules:
        val = m.get(key)
        if type(val) not in (int, float) or not math.isfinite(val) or val < 0:
            raise ValueError(f"{label} unbekannt. Auftrag bleibt stehen.")
        if val < cfg[limit] if limit.startswith("min") else val >= cfg[limit]:
            raise ValueError(f"{label} · Messwert {val:g}, Grenze {cfg[limit]:g}. Auftrag bleibt stehen.")
    return m
