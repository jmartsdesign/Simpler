"""(1.79.4) The animated admiral put on the ship (a library piece, «seatravel»: the FBX dragged under it in the tree)
was not in the real-time view after opening the project - it came back only when the model was opened from the tree.
The file of the view leaves out the pieces of a library model (the view draws them from their model): the root of
the ship went with them, and what was put inside it lost its parent and with it its place (and its turn, its scale).
A ship piece moved, turned and scaled; under it a part of its model and an object of its own (with a child):
  KEPT:  the object put inside the piece and its child are in the file of the view;
  PLACE: where they are in the scene (the same matrix as an object out of any piece);
  PARTS: the parts of the model are still not in the file (drawn from the model).
   set SIMPLER_ENGINE=<folder engine>   blender -b -P tools/view_inside_piece_check.py      → VIEWINSIDE_OK / VIEWINSIDE_FAIL
"""
import json, math, os, runpy, struct, sys, tempfile
import bpy
from mathutils import Matrix, Vector

ENGINE = os.environ.get("SIMPLER_ENGINE") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "engine")
sys.path.insert(0, ENGINE)
bad = []


def cube(name, loc, parent=None):
    me = bpy.data.meshes.new(name)
    me.from_pydata([(-.5, -.5, -.5), (.5, -.5, -.5), (.5, .5, -.5), (-.5, .5, -.5), (-.5, -.5, .5), (.5, -.5, .5), (.5, .5, .5), (-.5, .5, .5)], [],
                   [(0, 1, 2, 3), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)])
    ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob)
    ob.location = loc
    if parent is not None:
        ob.parent = parent
    return ob


def empty(name, loc, parent=None):
    ob = bpy.data.objects.new(name, None); bpy.context.scene.collection.objects.link(ob)
    ob.location = loc
    if parent is not None:
        ob.parent = parent
    return ob


def node_worlds(path):
    with open(path, "rb") as f:
        f.read(12)
        n, _t = struct.unpack("<II", f.read(8))
        g = json.loads(f.read(n))
    nodes = g.get("nodes", [])

    def local(nd):
        if "matrix" in nd:
            m = nd["matrix"]
            return Matrix([[m[c * 4 + r] for c in range(4)] for r in range(4)])
        t = Vector(nd.get("translation", (0, 0, 0)))
        q = nd.get("rotation", (0, 0, 0, 1))
        from mathutils import Quaternion
        s = nd.get("scale", (1, 1, 1))
        return Matrix.LocRotScale(t, Quaternion((q[3], q[0], q[1], q[2])), Vector(s))
    par = {}
    for i, nd in enumerate(nodes):
        for c in nd.get("children", []):
            par[c] = i
    out = {}
    for i, nd in enumerate(nodes):
        m, j = local(nd), i
        while j in par:
            j = par[j]
            m = local(nodes[j]) @ m
        out[nd.get("name", "")] = m.translation.copy()
    return out


try:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    ref = cube("RefFree", (3.0, 5.0, 7.0))
    ship = empty("ShipRoot", (10.0, -4.0, 1.0))
    ship.rotation_euler = (0.0, 0.0, math.radians(35)); ship.scale = (2.0, 2.0, 2.0)
    ship["simpler_paint_model"] = "m_ship"
    hull = cube("ShipHull", (0.0, 0.0, 0.0), ship); hull["simpler_paint_model"] = "m_ship"
    adm = empty("AdmiralRoot", (1.0, 2.0, 0.5), ship)
    adm.rotation_euler = (math.radians(90), 0.0, 0.0); adm.scale = (0.01, 0.01, 0.01)
    body = cube("AdmiralBody", (0.0, 50.0, 0.0), adm)
    bpy.context.view_layer.update()
    want = {n: bpy.data.objects[n].matrix_world.translation.copy() for n in ("RefFree", "AdmiralRoot", "AdmiralBody")}
    tmp = tempfile.mkdtemp()
    blend = os.path.join(tmp, "scene.blend")
    bpy.ops.wm.save_as_mainfile(filepath=blend, copy=True)
    out = os.path.join(tmp, "view.glb")
    argv = sys.argv
    sys.argv = ["blender", "--", out, "0"]
    try:
        runpy.run_path(os.path.join(ENGINE, "export_job.py"), run_name="__main__")
    finally:
        sys.argv = argv
    got = node_worlds(out)
    print("VIEWINSIDE nodes:", sorted(got))
    # the axes of the file: from the object out of any piece
    r = got.get("RefFree")
    if r is None:
        raise RuntimeError("the free cube is not in the file (nothing to compare)")
    axes = []
    for i in range(3):
        for j in range(3):
            if abs(abs(r[i]) - abs(want["RefFree"][j])) < 1e-4:
                axes.append((j, 1.0 if r[i] * want["RefFree"][j] > 0 else -1.0))
    conv = lambda v: Vector([s * v[j] for j, s in axes])  # noqa: E731
    for n in ("AdmiralRoot", "AdmiralBody"):
        if n not in got:
            bad.append(f"KEPT: «{n}» (put inside the piece) is not in the file of the view")
        elif (got[n] - conv(want[n])).length > 1e-3:
            bad.append(f"PLACE: «{n}» is at {tuple(round(x, 3) for x in got[n])} in the view, {tuple(round(x, 3) for x in conv(want[n]))} in the scene")
    for n in ("ShipHull", "ShipRoot"):
        if n in got:
            bad.append(f"PARTS: «{n}» (a part of the library model) is in the file of the view")
except Exception as exc:                                    # noqa: BLE001
    import traceback
    traceback.print_exc()
    bad.append(f"error {exc}")
print("VIEWINSIDE_FAIL " + "; ".join(bad) if bad else "VIEWINSIDE_OK what is put inside a library piece is in the view, where it is in the scene; the parts of the model are not")
