"""Reproducible, disposable Git-only timing. No provider, GitHub or Herdr operation."""

import contextlib
import io
import statistics
import subprocess as sp
import sys
import tempfile
import time
from pathlib import Path

src = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(src))
from unittest.mock import patch

import capacity
import factory as f
import setup_factory
import skill_library
import watch

metrics = dict(load=0.1, memory_mib=8192, free_mib=50000, io_mbps=1, io_tps=5)


def sample(fn):
    calls = []
    orig = sp.run

    def run(cmd, *a, **kw):
        if cmd[0] == "git":
            calls.append(cmd)
        return orig(cmd, *a, **kw)

    with patch("subprocess.run", side_effect=run):
        t = time.perf_counter()
        x = fn()
        return x, dict(ms=round(1000 * (time.perf_counter() - t), 1), git=len(calls))


def timing(label, times, fn):
    readings = [sample(fn)[1] for n in range(times)]
    print(
        label,
        statistics.median(r["ms"] for r in readings),
        statistics.median(r["git"] for r in readings),
        times,
        flush=True,
    )


with tempfile.TemporaryDirectory() as folder, patch("capacity.measure", return_value=metrics):
    root = Path(folder).resolve() / "Werk"
    with contextlib.redirect_stdout(io.StringIO()):
        setup_factory.install(root)
    b = f.Board(root / ".herdr-factory/zustand", root)

    def hf(*args):
        return f.run(f.parser().parse_args(["--hauptordner", str(root), *args]))

    for pr in ["A", "B"]:
        hf("projekt", pr, "--neu", "--lokal", "--autor", pr, "--email", "a@example.invalid")
    ids = []
    for n in range(8):
        name = "A" if n % 2 == 0 else "B"
        v, m = sample(lambda: hf("neu", name, "T", "--ziel", "z", "--datei", str(n) + ".py"))
        ids.append(v["id"])
    print("neu_8", m, flush=True)
    timing("alle", 9, lambda: b.all())
    timing("check", 3, lambda: b.admit(b.get(ids[0])))
    timing("tick", 9, lambda: watch.tick(b, {}, capacity.settings(root), issues=False))
    timing("journal", 3, lambda: hf("journal", "A"))
    it = iter(ids[:3])

    def begin():
        key = next(it)
        hf("start", key)
        if key != ids[2]:
            hf("pause", key)

    for n in range(3):
        print("start", n, sample(begin)[1], flush=True)
    t = b.get(ids[2])
    timing("schreiben", 4, lambda: b.save(t, "Messung"))
    plan = skill_library.select(["abc.py"], "AKTIV")
    print(
        "skills_bytes",
        sum(len(c) for t in plan["snapshot"].values() for c in t.values()),
        "all",
        sum(x.stat().st_size for x in (root / "00-Skills").rglob("SKILL.md")),
        "brief",
        len(f.brief(t)["prompt"].encode()),
        flush=True,
    )
