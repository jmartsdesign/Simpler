"""(1.79.4) A texture is not centred by itself on UVs laid out for one picture. A model of Quixel Megascans
(Worn Metal Workbench): its parts in UV from 0.003 to 0.988 in height, the picture put on its material was centred by
itself on their middle (0.495) - moved by 0.0046 in Y, the handle of a drawer and its paint off each other. Checks:
- SHEET: a picture put on a material whose faces have UVs inside 0..1 (0.003-0.997 x 0.003-0.988) stays at offset 0;
- TILED: on UVs over the square (a texture repeated: 0.2-3.1) it is still centred by itself, as before;
- BACK: a material centred by itself before (offset of the centring kept, centerAt set) on such UVs goes back to
  offset 0 when the project is opened (matedit.upgrade_uv_sheet); one moved by hand since stays.
Prints UVSHEET_OK or UVSHEET_FAIL <why>."""
import os
import sys
import tempfile

import bpy
import numpy as np

sys.path.insert(0, os.environ.get("SIMPLER_ENGINE") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "engine"))
from simpler import history, core, matedit  # noqa: E402


def plane(name, u0, u1, v0, v1):
    bpy.ops.mesh.primitive_grid_add(x_subdivisions=8, y_subdivisions=8, size=1.0)
    o = bpy.context.object; o.name = name
    me = o.data
    uv = np.empty(len(me.loops) * 2); me.uv_layers.active.data.foreach_get("uv", uv); uv = uv.reshape(-1, 2)
    uv[:, 0] = u0 + (u1 - u0) * (uv[:, 0] - uv[:, 0].min()) / np.ptp(uv[:, 0])
    uv[:, 1] = v0 + (v1 - v0) * (uv[:, 1] - uv[:, 1].min()) / np.ptp(uv[:, 1])
    me.uv_layers.active.data.foreach_set("uv", uv.ravel())
    mat = bpy.data.materials.new(name + " mat"); mat.use_nodes = True
    me.materials.append(mat)
    core.ensure_id(o)
    return o, mat


bad = []
try:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    history.reset()
    d = tempfile.mkdtemp()
    pic = os.path.join(d, "albedo.png")
    im = bpy.data.images.new("albedo", 16, 16); im.filepath_raw = pic; im.file_format = "PNG"; im.save()
    sheet, ms = plane("Sheet", 0.0029, 0.9971, 0.0029, 0.9879)
    tiled, mt = plane("Tiled", 0.2, 3.1, 0.2, 3.1)
    out = {}
    for o, m in ((sheet, ms), (tiled, mt)):
        matedit.edit({"name": m.name, "id": o[core.ID_KEY], "params": {"color": {"map": {"image": pic}}}})
        p = matedit._merge(matedit.DEFAULTS, matedit.params_of(m))
        out[o.name] = [round(float(v), 5) for v in p["uv"]["offset"]]
    print(f"UVSHEET offset after a picture: sheet {out['Sheet']}, tiled {out['Tiled']}")
    if any(abs(v) > 1e-6 for v in out["Sheet"]):
        bad.append(f"SHEET: the picture was moved by {out['Sheet']} on UVs laid out for it")
    if all(abs(v) < 1e-6 for v in out["Tiled"]):
        bad.append("TILED: a repeated texture is no longer centred by itself")
    # BACK: as a project saved before - centred on the sheet
    p = matedit._merge(matedit.DEFAULTS, matedit.params_of(ms))
    at = matedit._centre_point_of(p["uv"], ms, [sheet])
    p["uv"]["centerAt"], p["uv"]["offset"] = at, matedit._centre_offset(p["uv"], at)
    matedit.apply(ms, p)
    moved, mm = plane("Moved", 0.0029, 0.9971, 0.0029, 0.9879)
    matedit.edit({"name": mm.name, "id": moved[core.ID_KEY], "params": {"color": {"map": {"image": pic}}}})
    q = matedit._merge(matedit.DEFAULTS, matedit.params_of(mm))
    q["uv"]["centerAt"], q["uv"]["offset"] = [0.5, 0.4954], [0.0, 0.1]          # (centred once, then moved by hand)
    matedit.apply(mm, q)
    before = [round(float(v), 5) for v in matedit._merge(matedit.DEFAULTS, matedit.params_of(ms))["uv"]["offset"]]
    n = matedit.upgrade_uv_sheet() if hasattr(matedit, "upgrade_uv_sheet") else 0
    after = [round(float(v), 5) for v in matedit._merge(matedit.DEFAULTS, matedit.params_of(ms))["uv"]["offset"]]
    hand = [round(float(v), 5) for v in matedit._merge(matedit.DEFAULTS, matedit.params_of(mm))["uv"]["offset"]]
    print(f"UVSHEET opening: centred before {before} -> {after} ({n} put back); moved by hand {hand}")
    if any(abs(v) > 1e-6 for v in after) or abs(before[1]) < 1e-4:
        bad.append(f"BACK: the texture centred by itself stays moved ({after})")
    if hand != [0.0, 0.1]:
        bad.append(f"BACK: a texture moved by hand was changed ({hand})")
except Exception as exc:  # noqa: BLE001
    import traceback
    traceback.print_exc()
    bad.append(f"RUN: {type(exc).__name__}: {exc}")
print("UVSHEET_OK" if not bad else "UVSHEET_FAIL " + "; ".join(bad))
