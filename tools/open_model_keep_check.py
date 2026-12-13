"""(1.79.4) A library model opened for its parts stays open. Each click elsewhere closed it - a new prototype, 34 s for a model of 37 M triangles once changed -
and the next click on one of its parts opened it again - its 94 parts exported again, 35 s. Checks:
- ENGINE: POST model/open with others "keep" opens a second model and leaves the first one open; without it the
  first is closed (the old way, for the other callers);
- APP: MainWindow.OpenModel.cs never asks model/close, and opens with others = "keep".
Prints OPENKEEP_OK or OPENKEEP_FAIL <why>."""
import os
import sys

import bpy

here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.environ.get("SIMPLER_ENGINE") or os.path.join(here, "..", "engine"))
from simpler import core, history, scene_ops  # noqa: E402

bad = []
try:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    history.reset()
    roots, parts = [], []
    for k in range(2):
        r = bpy.data.objects.new(f"Model {k}", None); bpy.context.scene.collection.objects.link(r)
        bpy.ops.mesh.primitive_cube_add(size=0.5, location=(3 * k, 0, 0)); p = bpy.context.object; p.parent = r
        for o in (r, p):
            core.ensure_id(o); o[scene_ops.MODEL_KEY] = f"m_test{k}"
        roots.append(r); parts.append(p)
    core.refresh()
    scene_ops.open_model({"id": parts[0]["simpler_id"], "others": "keep"})
    scene_ops.open_model({"id": parts[1]["simpler_id"], "others": "keep"})
    both = [bool(r.get(scene_ops.OPEN_KEY)) for r in roots]
    print(f"OPENKEEP open with «keep»: {both}")
    if both != [True, True]:
        bad.append(f"ENGINE: with others «keep» the models open are {both} (both expected)")
    scene_ops.open_model({"id": parts[0]["simpler_id"]})
    old = [bool(r.get(scene_ops.OPEN_KEY)) for r in roots]
    print(f"OPENKEEP open without it: {old}")
    if old != [True, False]:
        bad.append(f"ENGINE: without «keep» the models open are {old} (only the one opened expected)")
except Exception as exc:  # noqa: BLE001
    import traceback
    traceback.print_exc()
    bad.append(f"error {exc!r}")
app = os.environ.get("APP") or os.path.join(here, "..", "app", "Simpler")
src = open(os.path.join(app, "MainWindow.OpenModel.cs"), encoding="utf-8").read()
if "model/close" in src:
    bad.append("APP: the model is still closed when the selection leaves it")
if src.count('others = "keep"') < 2:
    bad.append("APP: a model opened closes the other ones")
print("OPENKEEP_FAIL " + "; ".join(bad) if bad else "OPENKEEP_OK a model opened stays open, the others too")
