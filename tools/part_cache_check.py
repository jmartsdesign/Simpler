"""(1.79.4) A part of the real-time view exported again with nothing changed comes from the cache at once. Selecting
a part of a library model opens it (MainWindow.OpenModel): its 94 parts were exported again at every click, 35 s of
«Adding to the 3D view» each time. Ten textured pieces (an image texture: the export in a second Blender, here a stand
in that writes a file and counts its runs). Checks:
- AGAIN: the same pieces asked again - done at once (no second export), the same file content;
- CHANGED: a colour of their material changed - exported again (not the file of before);
- OTHER: other pieces - exported (not the file of the first ones).
Prints PARTCACHE_OK or PARTCACHE_FAIL <why>."""
import os
import sys
import tempfile
import time

import bpy

sys.path.insert(0, os.environ.get("SIMPLER_ENGINE") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "engine"))
from simpler import core, history, render  # noqa: E402

bad = []
work = tempfile.mkdtemp(prefix="partcache_")
runs = os.path.join(work, "runs.txt")
fake = os.path.join(work, "fake_blender.py")
with open(fake, "w") as f:      # (the second Blender: writes the file it is asked for, with a number of its own)
    f.write("import sys, os\nargs = sys.argv[sys.argv.index('--') + 1:]\n"
            f"n = sum(1 for _ in open({runs!r})) if os.path.exists({runs!r}) else 0\n"
            f"open({runs!r}, 'a').write('run\\n')\n"
            "open(args[0], 'wb').write(b'glTF' + str(n).encode() * 100)\n")
cmd_py = os.path.join(work, "fake.cmd")
with open(cmd_py, "w") as f:
    f.write(f"#!/bin/sh\nexec {sys.executable} {fake} \"$@\"\n")
os.chmod(cmd_py, 0o755)
os.environ["SIMPLER_RENDER_EXE"] = cmd_py
os.environ["LOCALAPPDATA"] = work


def export(ids):
    t = time.time()
    r = render.export_part({"ids": ids})
    first = r.get("state")
    for _k in range(300):
        if r.get("state") != "running":
            break
        time.sleep(0.05)
        r = dict(r, state=render.part_status(r["key"])["state"])
    j = render.PART["jobs"].get(r.get("key"), {})
    data = open(j["path"], "rb").read() if j.get("path") else b""
    return first, r.get("state"), data, time.time() - t


def nruns():
    return sum(1 for _ in open(runs)) if os.path.exists(runs) else 0


try:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    history.reset()
    render.STATE.tmp = render.STATE.tmp or tempfile.mkdtemp()
    render.realtime_texture_px = lambda: 0            # (no reduced copies of the textures here)
    img = bpy.data.images.new("tex", 8, 8)
    mat = bpy.data.materials.new("Textured"); mat.use_nodes = True
    nt = mat.node_tree
    tex = nt.nodes.new("ShaderNodeTexImage"); tex.image = img
    bsdf = nt.nodes.get("Principled BSDF")
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    ids = []
    for k in range(12):
        bpy.ops.mesh.primitive_cube_add(size=0.5, location=(k, 0, 0))
        o = bpy.context.object; o.name = f"Piece {k}"; o.data.materials.append(mat)
        ids.append(core.ensure_id(o))
    core.refresh()
    a = ids[:10]
    s1, e1, d1, t1 = export(a); r1 = nruns()
    s2, e2, d2, t2 = export(a); r2 = nruns()
    print(f"PARTCACHE first: {s1} -> {e1} ({t1:.2f} s, exports {r1}); again: {s2} -> {e2} ({t2:.2f} s, exports {r2}); same file {d1 == d2}")
    if e1 != "done" or not d1:
        bad.append(f"RUN: the first export ended {e1}")
    if s2 != "done" or r2 != r1 or d2 != d1:
        bad.append(f"AGAIN: asked again it was {s2}, {r2 - r1} more exports, same file {d1 == d2}")
    bsdf.inputs["Roughness"].default_value = 0.123
    s3, e3, d3, _t3 = export(a); r3 = nruns()
    print(f"PARTCACHE material changed: {s3} -> {e3}, exports {r3}")
    if r3 != r2 + 1 or d3 == d1:
        bad.append("CHANGED: a changed material gave the file of before")
    s4, e4, d4, _t4 = export(ids[2:]); r4 = nruns()
    print(f"PARTCACHE other pieces: {s4} -> {e4}, exports {r4}")
    if r4 != r3 + 1:
        bad.append("OTHER: other pieces gave a file of before")
except Exception as exc:  # noqa: BLE001
    import traceback
    traceback.print_exc()
    bad.append("error " + repr(exc))
print("PARTCACHE_FAIL " + "; ".join(bad) if bad else "PARTCACHE_OK a part of the view asked again comes from the cache", flush=True)
