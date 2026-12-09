"""(1.88.119) A model whose faces are turned against their own normals is not black in the path tracing (Luca: «perché
è nero in path tracer?», a Sketchfab city in .glb: a building mirrored - a node with a negative scale - black in the
path tracing, right in the real-time view). Such files carry triangles whose winding disagrees with their normals;
Blender keeps the normals as custom normals and the faces the other way round, Cycles shades them black. The fixture
(made here) is a .glb with a box under a mirrored node whose triangles are wound clockwise, as the glTF rule asks for
a mirrored node (as that file): Blender's importer keeps that winding, so the faces point against the normals.
Checks, through «Importa» (importer.fix_mirrored_normals - also the library's preview_job):
- after the import no face of the box disagrees with its normals (before: all of them);
- the normals of the file are kept (each corner as in the file, turned by the node);
- a box that was right is left as it is (none turned);
- a project saved with the faces still wrong (a model imported before) is right after «Apri» (only the mirrored parts
  are looked at, at the opening).
Prints MIRNORMALS_OK or MIRNORMALS_FAIL <why>."""
import json
import os
import struct
import sys
import tempfile

import bpy

sys.path.insert(0, os.environ.get("SIMPLER_ENGINE") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "engine"))
from simpler import server, history, previews  # noqa: E402

bad = []


def call(key, **data):
    job = server._Job(key, data)
    server._run_job(job)
    if job.error:
        raise RuntimeError(f"{key}: {job.error}")
    return job.result


def box_glb(path):
    """Two boxes: «Wrong» under a node scaled -1 on x, its triangles clockwise (the glTF rule for a mirrored node),
    «Right» under a plain node, counter-clockwise. Positions and normals (outward) the same."""
    import numpy as np
    P, Nn, I = [], [], []
    for axis in range(3):
        for sgn in (-1.0, 1.0):
            n = np.zeros(3); n[axis] = sgn
            u = np.zeros(3); u[(axis + 1) % 3] = 1.0
            v = np.cross(n, u)
            base = len(P)
            for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                P.append(0.5 * n + 0.5 * a * u + 0.5 * b * v); Nn.append(n)
            I += [base, base + 1, base + 2, base, base + 2, base + 3]
    P = np.array(P, np.float32); Nn = np.array(Nn, np.float32); I = np.array(I, np.uint16)
    Iw = I.reshape(-1, 3)[:, ::-1].copy().reshape(-1)
    blob = P.tobytes() + Nn.tobytes() + I.tobytes() + Iw.tobytes()
    js = {"asset": {"version": "2.0"}, "scene": 0, "scenes": [{"nodes": [0, 1]}],
          "nodes": [{"name": "Wrong", "mesh": 0, "matrix": [-1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]},
                    {"name": "Right", "mesh": 1, "translation": [3, 0, 0]}],
          "meshes": [{"name": "WrongMesh", "primitives": [{"attributes": {"POSITION": 0, "NORMAL": 1}, "indices": 3}]},
                     {"name": "RightMesh", "primitives": [{"attributes": {"POSITION": 0, "NORMAL": 1}, "indices": 2}]}],
          "buffers": [{"byteLength": len(blob)}],
          "bufferViews": [{"buffer": 0, "byteOffset": 0, "byteLength": P.nbytes},
                          {"buffer": 0, "byteOffset": P.nbytes, "byteLength": Nn.nbytes},
                          {"buffer": 0, "byteOffset": P.nbytes + Nn.nbytes, "byteLength": I.nbytes},
                          {"buffer": 0, "byteOffset": P.nbytes + Nn.nbytes + I.nbytes, "byteLength": Iw.nbytes}],
          "accessors": [{"bufferView": 0, "componentType": 5126, "count": len(P), "type": "VEC3",
                         "min": P.min(0).tolist(), "max": P.max(0).tolist()},
                        {"bufferView": 1, "componentType": 5126, "count": len(P), "type": "VEC3"},
                        {"bufferView": 2, "componentType": 5123, "count": len(I), "type": "SCALAR"},
                        {"bufferView": 3, "componentType": 5123, "count": len(Iw), "type": "SCALAR"}]}
    j = json.dumps(js).encode()
    j += b" " * ((4 - len(j) % 4) % 4)
    blob += b"\0" * ((4 - len(blob) % 4) % 4)
    with open(path, "wb") as f:
        f.write(struct.pack("<III", 0x46546C67, 2, 12 + 8 + len(j) + 8 + len(blob)))
        f.write(struct.pack("<II", len(j), 0x4E4F534A) + j)
        f.write(struct.pack("<II", len(blob), 0x004E4942) + blob)


def against(ob):
    import numpy as np
    me = ob.data
    ln = np.empty(len(me.loops) * 3); me.corner_normals.foreach_get("vector", ln); ln = ln.reshape(-1, 3)
    pn = np.empty(len(me.polygons) * 3); me.polygons.foreach_get("normal", pn); pn = pn.reshape(-1, 3)
    lp = np.repeat(np.arange(len(me.polygons)), [p.loop_total for p in me.polygons])
    return float(((ln * pn[lp]).sum(1) < 0).mean())


try:
    previews.enqueue_sky = lambda blend, out, w, h, samples=4, key="sky": 1
    bpy.ops.wm.read_factory_settings(use_empty=True)
    history.reset()
    path = os.path.join(tempfile.mkdtemp(), "mirrored_boxes.glb")
    box_glb(path)
    # as Blender alone reads it: the faces of the mirrored box against their normals
    bpy.ops.import_scene.gltf(filepath=path)
    raw = {o.name: against(o) for o in bpy.data.objects if o.type == "MESH"}
    print("Blender alone, share of corners against their face:", raw)
    if not raw.get("Wrong", 0) > 0.9:
        bad.append(f"the fixture does not reproduce the file (mirrored box {raw.get('Wrong')})")
    proj = os.path.join(os.path.dirname(path), "before.simpler")
    bpy.ops.wm.save_as_mainfile(filepath=proj, copy=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    history.reset()
    call("POST /api/open", path=proj)
    opened = {o.name: against(o) for o in bpy.data.objects if o.type == "MESH"}
    print("a project saved before, opened:", opened)
    if opened.get("Wrong", 1) > 0.0 or opened.get("Right", 1) > 0.0:
        bad.append(f"a project saved before, opened: {opened}")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    history.reset()
    call("POST /api/import", path=path)
    obs = {o.name.split(".")[0]: o for o in bpy.data.objects if o.type == "MESH"}
    got = {k: against(o) for k, o in obs.items()}
    print("through Simpler:", got)
    if got.get("Wrong", 1) > 0.0:
        bad.append(f"the mirrored box still has faces against their normals ({got.get('Wrong')})")
    if got.get("Right", 1) > 0.0:
        bad.append(f"the right box was spoiled ({got.get('Right')})")
    # the normals kept: in the world, each face's corners point outward from the box's centre
    import numpy as np
    w = obs.get("Wrong")
    if w is not None:
        M = w.matrix_world
        me = w.data
        c = sum((M @ v.co for v in me.vertices), __import__("mathutils").Vector()) / len(me.vertices)
        out = 0
        for p in me.polygons:
            fc = M @ p.center
            for li in p.loop_indices:
                n = (M.to_3x3().inverted().transposed() @ me.corner_normals[li].vector).normalized()
                out += n.dot((fc - c).normalized()) > 0.5
        share = out / len(me.loops)
        if share < 0.99:
            bad.append(f"the normals of the file not kept: {share:.0%} point outward")
except Exception as ex:  # noqa: BLE001
    import traceback
    traceback.print_exc()
    bad.append(f"error: {ex}")

print("MIRNORMALS_FAIL " + "; ".join(bad) if bad else "MIRNORMALS_OK faces against their normals turned round at the import, the normals kept")
sys.exit(1 if bad else 0)
