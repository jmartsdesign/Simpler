"""(1.79.4) Whatever shortcut of the light of the glasses goes wrong one day, its light does not reach the picture:
after every tracing glasscaustics checks a few glasses the exact way (every object of the scene, through glass only)
and takes away the light of a glass that is in the shade; one found wrong, every glass with light is checked
(Luca: «se domani hai un'altra scena completamente diversa… serve che tutto faccia quello che deve»; «non voglio che
questo inneschi elaborazioni in cui stai delle mezz'ore»).
Cases, on a tumbler under an opaque roof (in the shade) and one in the open:
- AGREE: nothing wrong: the glass in the open keeps its light, the one under the roof has none, the check agrees;
- SUN FAULT: a shortcut broken on purpose (the roof left out of what the tracing looks at, as a budget did): the
  tracing gives light to the glass under the roof - the check takes it away; the glass in the open keeps its light;
- LAMP FAULT: the same with a lamp instead of the sun;
- COST: the check of a scene with 40 glasses with light, under 1.5 s.
Prints CAUSTICSCHECK_OK or CAUSTICSCHECK_FAIL <why>."""
import math
import os
import sys
import time

import bpy
import bmesh
import numpy as np
from mathutils import Vector

sys.path.insert(0, os.environ.get("SIMPLER_ENGINE") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "engine"))
from simpler import core, history  # noqa: E402
from simpler import glasscaustics as gc, refcaustics as rc  # noqa: E402

bad = []


def mat(name, glass=False):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    if glass:
        b.inputs["Transmission Weight"].default_value = 1.0
        b.inputs["Roughness"].default_value = 0.0
    return m


def tumbler(name, at, m):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=32, radius1=0.035, radius2=0.04, depth=0.1)
    top = max(bm.faces, key=lambda f: f.calc_center_median().z)
    bmesh.ops.delete(bm, geom=[top], context="FACES")
    bmesh.ops.solidify(bm, geom=bm.faces[:], thickness=0.002)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob)
    ob.location = (at[0], at[1], 0.05)
    me.materials.append(m)
    core.ensure_id(ob)
    return ob


def light_of(names):
    """Power that the glasses send, per glass (triangles of light are of their owner: the floor; told apart by x)."""
    bpy.context.view_layer.update()
    lights = [o for o in bpy.context.scene.objects if o.type == "LIGHT"]
    r = gc.trace(gc.casters(), lights)
    if r is None:
        return {n: 0.0 for n in names}
    P = np.asarray(r[0]["P"]).mean(1); F = np.asarray(r[0]["F"]).sum(1)
    return {"open": float(F[P[:, 0] < 0.5].sum()), "roofed": float(F[P[:, 0] >= 0.5].sum())}


def scene(lamp=False):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    history.reset()
    bpy.ops.mesh.primitive_plane_add(size=20.0)
    fl = bpy.context.object; fl.data.materials.append(mat("Floor")); core.ensure_id(fl)
    g = mat("Glass", glass=True)
    tumbler("Open", (0.0, 0.0), g)
    tumbler("Roofed", (1.0, 0.0), g)
    if lamp:
        em = bpy.data.objects.new("Lamp", bpy.data.lights.new("Lamp", "POINT")); em.data.energy = 300.0
        em.data.shadow_soft_size = 0.02
        bpy.context.scene.collection.objects.link(em)
        em.location = (0.5, -0.6, 1.2)
    else:
        em = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN")); em.data.energy = 4.0
        bpy.context.scene.collection.objects.link(em)
        em.rotation_euler = (math.radians(40.0), 0.0, 0.0)
    bpy.context.view_layer.update()
    # an opaque roof between the second glass and its light (over it, towards the light)
    L = em.matrix_world.translation if lamp else None
    up = ((L - Vector((1.0, 0.0, 0.05))).normalized() if lamp
          else (em.matrix_world.to_quaternion() @ Vector((0, 0, 1))).normalized())
    bpy.ops.mesh.primitive_plane_add(size=0.6, location=tuple(Vector((1.0, 0.0, 0.05)) + up * 0.4))
    roof = bpy.context.object; roof.name = "Roof"; roof.data.materials.append(mat("Roof")); core.ensure_id(roof)
    roof.rotation_euler = up.to_track_quat("Z", "Y").to_euler()
    bpy.context.view_layer.update()


try:
    for lamp in (False, True):
        tag = "LAMP" if lamp else "SUN"
        scene(lamp)
        ok = light_of(("open", "roofed"))
        print(f"CAUSTICSCHECK {tag} AGREE: {ok}")
        if ok["open"] <= 0:
            bad.append(f"{tag} AGREE: the glass in the open has no light")
        if ok["roofed"] > 0.02 * max(ok["open"], 1e-9):
            bad.append(f"{tag} AGREE: the glass under the roof has light")
        # a shortcut broken on purpose: the roof left out of what the tracing looks at (as a budget did in 1.88.127)
        real_box = rc._blockers_box
        rc._blockers_box = lambda lo, hi, max_tris=4_000_000, skip=(), toward=(): real_box(lo, hi, max_tris, set(skip) | {"Roof"}, toward)
        try:
            bad_l = light_of(("open", "roofed"))
        finally:
            rc._blockers_box = real_box
        print(f"CAUSTICSCHECK {tag} FAULT: {bad_l}")
        if bad_l["roofed"] > 0.02 * max(bad_l["open"], 1e-9):
            bad.append(f"{tag} FAULT: with a broken shortcut the glass under the roof keeps the light ({bad_l})")
        if bad_l["open"] <= 0:
            bad.append(f"{tag} FAULT: the glass in the open lost its light ({bad_l})")
    # COST: 40 glasses in the open
    bpy.ops.wm.read_factory_settings(use_empty=True)
    history.reset()
    bpy.ops.mesh.primitive_plane_add(size=40.0)
    fl = bpy.context.object; fl.data.materials.append(mat("Floor")); core.ensure_id(fl)
    g = mat("Glass", glass=True)
    for i in range(40):
        tumbler(f"G{i}", ((i % 8) * 0.4, (i // 8) * 0.4), g)
    em = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN")); bpy.context.scene.collection.objects.link(em)
    em.rotation_euler = (math.radians(40.0), 0.0, 0.0)
    bpy.context.view_layer.update()
    real_cc = gc._crosscheck
    took = {}

    def cc_timed(*a, **kw):
        t = time.time(); r = real_cc(*a, **kw); took["s"] = time.time() - t; return r
    gc._crosscheck = cc_timed
    gc.gc_budget = None
    gc.trace(gc.casters(), [em])
    gc._crosscheck = real_cc
    print(f"CAUSTICSCHECK COST: the check took {took.get('s', -1):.2f} s")
    if took.get("s", 99) > 1.5:
        bad.append(f"COST: the check of 40 glasses took {took.get('s'):.2f} s")
except Exception as exc:  # noqa: BLE001
    import traceback
    traceback.print_exc()
    bad.append(f"error: {exc}")
print("CAUSTICSCHECK_FAIL " + "; ".join(bad) if bad else "CAUSTICSCHECK_OK a glass in the shade throws no light even when a shortcut goes wrong; the check is quick")
sys.exit(1 if bad else 0)
