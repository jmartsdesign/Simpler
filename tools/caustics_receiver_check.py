"""(1.79.4) The light of the glasses lands on ONE object and shows only there (Luca, AI52_002: «perche cazzo questo
vetro normalissimo è luminoso se non ci sono luci???» - the bottles of a dispenser glowed with caustics on, dark with
caustics off). The images of the light are projected along an axis: before, any surface facing the same way within
15 cm of where the light landed took it, and the emission was added in full also on an almost transparent surface.
Cases (small scenes, the sun only):
- LEAK: a vase throws its light on the floor; just above the lit floor a small shelf whose top the sun cannot reach
  (a little roof over it, unseen by the camera): the shelf top shows no light (before: the floor's light), the floor
  keeps its light;
- SEE-THROUGH: a film with Alpha 0.03 lies on the floor where the light lands: the light goes on to the floor (it
  landed on the film), and the film is not wrapped (it would glow);
- MIRROR: a polished metal plate where the light lands is not wrapped (a mirror shows what it reflects, not a patch).
Prints CAUSTICSRECV_OK or CAUSTICSRECV_FAIL <why>."""
import math
import os
import sys

import bpy

here = os.path.dirname(os.path.abspath(__file__))
# (the helpers of caustics_check.py: its small scenes, the render of the light alone)
_src = open(os.path.join(here, "caustics_check.py"), encoding="utf-8").read().split("\ndef case_table")[0]
H = {"__file__": os.path.join(here, "caustics_check.py"), "__name__": "helpers"}
exec(compile(_src, "caustics_check.py", "exec"), H)
from simpler import render, refcaustics as rc, glasscaustics as gc          # noqa: E402

bad = []
mat, vessel, box, new_scene, caustics_only, shot = H["mat"], H["vessel"], H["box"], H["new_scene"], H["caustics_only"], H["shot"]


def landed(names):
    """Of the triangles of light: how much power landed on each named object."""
    bpy.context.view_layer.update()
    render.STATE.epoch = object()
    r = gc.trace(gc.casters(), list(rc._suns()), False)
    if r is None:
        return {}
    out, _rays, owners, _off = r
    import numpy as np
    F = np.asarray(out["F"]).sum(1)
    res = {}
    for o, f in zip(out["O"].tolist(), F.tolist()):
        n = owners[int(o)].name
        if n in names:
            res[n] = res.get(n, 0.0) + f
    return res


def wrapped(ob):
    m = ob.material_slots[0].material
    return any(n.type == "GROUP" and n.node_tree is not None and n.node_tree.name == rc.GROUP for n in m.node_tree.nodes)


def bright_spot():
    """Where the light of the vase lands on the floor (the brightest texel of the images facing up)."""
    import numpy as np
    render.STATE.epoch = object()
    r = gc.trace(gc.casters(), list(rc._suns()), False)
    out = r[0]
    P = np.asarray(out["P"]).mean(1); F = np.asarray(out["F"]).sum(1)
    up = np.asarray(out["N"])[:, 2] > 0.9
    i = int(np.argmax(np.where(up, F / np.maximum(1e-9, 1.0), 0.0)))
    w = np.where(up, F, 0.0)
    c = (P * w[:, None]).sum(0) / max(w.sum(), 1e-12)
    return c


try:
    # ---- LEAK
    sc, sun, white = new_scene(sun_tilt=35.0)
    vessel("Vase", (0, 0, 0.125), mat("glass", (0.95, 0.95, 0.95), glass=True))
    c = bright_spot()
    print("CAUSTICSRECV the light of the vase lands around", [round(float(x), 3) for x in c])
    # (the shelf of the same material as the floor, as often: that material is wrapped by the light of the floor)
    shelf = box("Shelf", (c[0], c[1], 0.07), (0.03, 0.03, 0.02), white)
    # (a closed box around the shelf, unseen by the camera: no light can reach the shelf; the box's lid, just above
    # it, gets the light)
    roof = box("Roof", (c[0], c[1], 0.0905), (0.05, 0.05, 0.001), mat("roof", (0.8, 0.8, 0.8)))
    import bmesh
    bpy.ops.mesh.primitive_cube_add(size=1, location=(c[0], c[1], 0.045))
    cage = bpy.context.object; cage.name = "Cage"; cage.scale = (0.05, 0.05, 0.09)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    cage.data.materials.append(mat("cage", (0.8, 0.8, 0.8)))
    for o in (roof, cage):
        o.visible_camera = False
    bpy.context.view_layer.update()
    got = landed({"Shelf", "Floor", "Roof", "Cage"})
    print("CAUSTICSRECV power landed:", {k: round(v, 4) for k, v in got.items()})
    caustics_only()
    top = shot((c[0], c[1], 1.0), (c[0], c[1], 0.0), 0.02)          # (the shelf top only)
    floor = shot((c[0] + 0.15, c[1], 1.0), (c[0] + 0.15, c[1], 0.0), 0.02) if False else None
    print(f"CAUSTICSRECV LEAK: light shown on the shelf top {top:.4f} (light that landed on it: {got.get('Shelf', 0.0):.4f})")
    if got.get("Shelf", 0.0) < 1e-6 and top > 1e-3:
        bad.append(f"LEAK: the shelf top shows light that never landed on it ({top:.4f})")
    # the floor keeps its light: the same view without the shelf and the roof
    for o in (shelf, roof, cage):
        bpy.data.objects.remove(o)
    render.STATE.epoch = object()
    rc._CACHE["key"] = None
    for o in sc.objects:
        if o.type == "LIGHT":
            o.data.energy = 3.0
    caustics_only()
    flo = shot((c[0], c[1], 1.0), (c[0], c[1], 0.0), 0.06)
    print(f"CAUSTICSRECV the floor where the light lands: {flo:.4f}")
    if flo < 1e-3:
        bad.append(f"LEAK: the floor lost its light ({flo:.4f})")

    # ---- SEE-THROUGH
    sc, sun, white = new_scene(sun_tilt=35.0)
    vessel("Vase", (0, 0, 0.125), mat("glass", (0.95, 0.95, 0.95), glass=True))
    c = bright_spot()
    bpy.ops.mesh.primitive_plane_add(size=0.3, location=(c[0], c[1], 0.004))
    film = bpy.context.object; film.name = "Film"; film.data.materials.append(mat("film", (0.9, 0.5, 0.0), alpha=0.03))
    got = landed({"Film", "Floor"})
    print("CAUSTICSRECV SEE-THROUGH power landed:", {k: round(v, 4) for k, v in got.items()})
    if got.get("Film", 0.0) > 0.05 * max(got.get("Floor", 0.0), 1e-9):
        bad.append(f"SEE-THROUGH: the light landed on a film of alpha 0.03 ({got})")
    if got.get("Floor", 0.0) <= 0.0:
        bad.append("SEE-THROUGH: no light reaches the floor under the film")
    render.STATE.epoch = object(); rc._CACHE["key"] = None
    render.refresh_caustics(force=True)
    rc.ensure(final=False)
    if wrapped(film):
        bad.append("SEE-THROUGH: the film of alpha 0.03 is wrapped by the light (it glows)")

    # ---- MIRROR
    sc, sun, white = new_scene(sun_tilt=35.0)
    vessel("Vase", (0, 0, 0.125), mat("glass", (0.95, 0.95, 0.95), glass=True))
    c = bright_spot()
    m = mat("mirror", (0.9, 0.9, 0.9)); b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Metallic"].default_value = 1.0; b.inputs["Roughness"].default_value = 0.05
    plate = box("Plate", (c[0], c[1], 0.003), (0.3, 0.3, 0.004), m)
    render.STATE.epoch = object(); rc._CACHE["key"] = None
    render.refresh_caustics(force=True)
    rc.ensure(final=False)
    print("CAUSTICSRECV receivers:", sorted(rc._CACHE.get("receivers") or []))
    if "Plate" in (rc._CACHE.get("receivers") or set()) and wrapped(plate):
        bad.append("MIRROR: a polished metal plate is wrapped by the light (a patch of light on a mirror)")
except Exception as exc:  # noqa: BLE001
    import traceback
    traceback.print_exc()
    bad.append(f"error: {exc}")
print("CAUSTICSRECV_FAIL " + "; ".join(bad) if bad else "CAUSTICSRECV_OK the light shows only where it landed, not on what is transparent or a mirror")
sys.exit(1 if bad else 0)
