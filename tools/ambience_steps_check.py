"""(1.79.4, from DEV 1.85.5 and 1.86.5) While the Ambiente changes the bar says the step it is at, not only «Updating the
environment… 82 s» (Luca, official 1.79.3: «voglio sapere perché e cosa sta facendo»).
- STEPS: a change of the Ambiente says its steps in order - Settings, Rain and snow, Lamps at dusk, Sky, Sun and moon,
  Ground, Fog, Clouds, Finishing - with a bar that only goes forward; nothing left after it;
- RENDER: a change of the Ambiente during a final render does not write over the progress of the render;
- AUTO: a command with no progress of its own still says what the engine is doing (progress.auto_snapshot: the part of
  Simpler running, and «3 di 24» from progress.count);
- APP and VIEW: MainWindow.Working.cs asks GET progress while it waits and sends the step and the fraction to the pill;
  viewer.js uses the fraction of «working».
Prints AMBSTEPS_OK or AMBSTEPS_FAIL <why>."""
import os
import sys
import threading
import time

import bpy

here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.environ.get("SIMPLER_ENGINE") or os.path.join(here, "..", "engine"))
app = os.environ.get("APP") or os.path.join(here, "..", "app", "Simpler")
from simpler import server, ambience, progress, history  # noqa: E402

bad = []


def call(key, **data):
    job = server._Job(key, data)
    server._run_job(job)
    if job.error:
        raise RuntimeError(f"{key}: {job.error}")
    return job.result


try:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    history.reset()
    if not hasattr(progress, "step") or not hasattr(progress, "auto_snapshot"):
        bad.append("the progress has no steps (progress.step / auto_snapshot)")
    else:
        call("POST /api/ambience", ground={"type": "prato"})
        seen = []
        real_step = progress.step

        def rec_step(tasks, phase, fraction=None, detail=""):
            real_step(tasks, phase, fraction, detail)
            snap = progress.snapshot()
            if snap["active"]:
                seen.append((snap["task"], snap["phase"], snap["fraction"]))
        progress.step = rec_step
        try:
            call("POST /api/ambience", sun={"hour": 7.0})
        finally:
            progress.step = real_step
        names = []
        for _t, ph, _f in seen:
            if not names or names[-1] != ph:
                names.append(ph)
        print("steps:", " → ".join(names))
        want = ["Impostazioni", "Pioggia e neve", "Lampioni al tramonto", "Cielo", "Sole e luna", "Suolo", "Nebbia", "Nuvole", "Ultimi ritocchi"]
        if names != want:
            bad.append(f"steps {names}, wanted {want}")
        fr = [f for _t, _p, f in seen]
        if not seen or any(b < a for a, b in zip(fr, fr[1:])) or any(t != "ambience" for t, *_ in seen):
            bad.append(f"the bar does not go forward ({fr})")
        if progress.snapshot()["active"]:
            bad.append("after the change the progress stays on")
        progress.begin("render", "Caustiche del vetro")
        try:
            call("POST /api/ambience", sun={"hour": 9.0})
            snap = progress.snapshot()
            if snap["task"] != "render" or snap["phase"] != "Caustiche del vetro" or not snap["active"]:
                bad.append(f"a change of the Ambiente overwrote the progress of a final render ({snap['task']}, {snap['phase']})")
        finally:
            progress.end()
        # AUTO: what the main thread is doing, seen from another thread (as GET progress does while a command runs)
        from simpler import ambience as amb_mod
        got = {}
        started = time.time()

        def ask():
            time.sleep(0.3)
            got["snap"] = progress.auto_snapshot(started)
        th = threading.Thread(target=ask)
        th.start()
        # a loop of the Ambiente module counting its things, on the main thread
        g = {"__name__": "simpler.ambience"}
        exec("from simpler import progress\nimport time\nfor i in range(1, 25):\n    progress.count(i, 24)\n    time.sleep(0.03)", g)
        th.join()
        s = got.get("snap")
        if not s or "Ambiente" not in s.get("phase", "") or " di 24" not in s.get("detail", ""):
            bad.append(f"a command with no progress of its own says nothing: {s}")
    wk = open(os.path.join(app, "MainWindow.Working.cs"), encoding="utf-8-sig").read()
    vj = open(os.path.join(app, "web", "viewer.js"), encoding="utf-8").read()
    if 'api.Get("progress")' not in wk or 'SendToWeb(new { type = "working", on = true, text = label + "…", detail, fraction });' not in wk:
        bad.append("the app does not send the step of the engine to the pill")
    if "setBusy(msg.text, (typeof msg.fraction === 'number') ? msg.fraction : null, msg.detail || '')" not in vj:
        bad.append("the view does not show the fraction of «working»")
except Exception as e:
    import traceback
    traceback.print_exc()
    bad.append(f"{type(e).__name__}: {e}")
print("AMBSTEPS_FAIL " + "; ".join(bad) if bad else "AMBSTEPS_OK the change of the Ambiente says its steps in the bar, also what the engine is doing")
sys.exit(1 if bad else 0)
