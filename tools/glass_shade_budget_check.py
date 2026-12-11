"""(1.79.4) A glass in the shade throws no light of the sun, also when what shades it was too heavy for the BVH of the
caustics (refcaustics._blockers_box: a budget of triangles). Luca's AI52_002 (a restaurant, 20 M triangles): a ceiling
lamp of 2.5 M triangles inside the room used the budget up, the walls and the ceiling were left out, and the glasses
on the tables in the shade threw patches of sunlight on the tables and on the plates.
Here: a tumbler of glass on a floor, the sun at 40 degrees. Budgets made small (SHADE_TRIS, the budget of the BVH) so
that what shades does not all fit. Cases:
- OPEN: nothing over the glass: its light is traced (rays > 0) - before and after;
- CEILING: a ceiling (a few triangles) over the room and, beside the glass, a heavy ball (closer to the glasses, it
  came first and used the budget): the glass is in the shade - no light (before: as in the sun);
- HEAVY: only a heavy slab between the glass and the sun, too heavy for the budget: no light (looked at by itself);
- WINDOW: the heavy slab is of clear glass: the light goes on through it (rays > 0);
- PANE AND ROOF (1.79.4): the clear pane and, beyond it, an opaque roof: no light;
- LAMP (1.79.4): a lamp instead of the sun, the heavy slab between: no light; without the slab: light.
Prints GLASSSHADE_OK or GLASSSHADE_FAIL <why>."""
import math
import os
import sys

import bpy
import bmesh

sys.path.insert(0, os.environ.get("SIMPLER_ENGINE") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "engine"))
from simpler import core, history  # noqa: E402
from simpler import glasscaustics as gc, refcaustics as rc  # noqa: E402

bad = []


def glass_mat(name="Glass"):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Transmission Weight"].default_value = 1.0
    b.inputs["Roughness"].default_value = 0.0
    b.inputs["IOR"].default_value = 1.5
    return m


def plain_mat(name):
    m = bpy.data.materials.new(name); m.use_nodes = True
    return m


def tumbler():
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=48, radius1=0.035, radius2=0.04, depth=0.1)
    top = max(bm.faces, key=lambda f: f.calc_center_median().z)
    bmesh.ops.delete(bm, geom=[top], context="FACES")
    me = bpy.data.meshes.new("Tumbler"); bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new("Tumbler", me); bpy.context.scene.collection.objects.link(ob)
    ob.location = (0.0, 0.0, 0.05)
    mod = ob.modifiers.new("solid", "SOLIDIFY"); mod.thickness = 0.002
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.modifier_apply(modifier=mod.name)
    for p in me.polygons:
        p.use_smooth = True
    me.materials.append(glass_mat())
    core.ensure_id(ob)
    return ob


def box(name, size, at, mat, subdiv=0):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=at)
    ob = bpy.context.object; ob.name = name; ob.scale = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if subdiv:
        bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.subdivide(number_cuts=subdiv); bpy.ops.object.mode_set(mode="OBJECT")
    ob.data.materials.append(mat)
    core.ensure_id(ob)
    return ob


def ball(name, at, r, level):
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=level, radius=r, location=at)
    ob = bpy.context.object; ob.name = name
    ob.data.materials.append(plain_mat(name))
    core.ensure_id(ob)
    return ob


def rays_of(case):
    gl = gc.casters()
    sun = [o for o in bpy.context.scene.objects if o.type == "LIGHT"]
    if not gl:
        bad.append(f"{case}: the tumbler is not a caster")
        return -1
    r = gc.trace(gl, sun)
    n = r[1] if r else 0
    print(f"GLASSSHADE {case}: rays of sunlight through the glass {n}")
    return n


try:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    history.reset()
    rc.SHADE_TRIS = 20_000                  # (the budgets made small: what shades does not all fit)
    real_box = rc._blockers_box
    rc._blockers_box = lambda lo, hi, max_tris=4_000_000, skip=(), toward=(): real_box(lo, hi, 20_000, skip, toward)
    bpy.ops.mesh.primitive_plane_add(size=20.0, location=(0, 0, 0))
    floor = bpy.context.object; floor.data.materials.append(plain_mat("Floor")); core.ensure_id(floor)
    tum = tumbler()
    sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN")); bpy.context.scene.collection.objects.link(sun)
    sun.rotation_euler = (math.radians(50.0), 0.0, 0.0)       # (40 degrees over the horizon, from -y)
    sun.data.energy = 4.0
    bpy.context.view_layer.update()
    up = (sun.matrix_world.to_quaternion() @ __import__("mathutils").Vector((0, 0, 1))).normalized()
    open_n = rays_of("OPEN")
    if open_n <= 0:
        bad.append("OPEN: no light through the glass in the open sun")
    # CEILING: a ceiling over the room, and a heavy ball beside the glass (nearer: it came first)
    ceiling = box("Ceiling", (12.0, 12.0, 0.1), (0, 0, 3.0), plain_mat("Ceiling"), subdiv=12)
    # (in the way of the sun but small - a little of the glass in its shade -, nearer than the ceiling: it came first)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=128, ring_count=70, radius=0.006, location=tuple(up * 0.12 + __import__("mathutils").Vector((0.03, 0, 0.05))))
    heavy = bpy.context.object; heavy.name = "Heavy"; heavy.data.materials.append(plain_mat("Heavy")); core.ensure_id(heavy)
    n = rays_of("CEILING")
    if n > 0.02 * open_n:
        bad.append(f"CEILING: the glass under the ceiling threw the sun ({n} rays, {open_n} in the open)")
    # HEAVY: only a heavy slab between the glass and the sun
    for ob in (ceiling, heavy):
        bpy.data.objects.remove(ob)
    at = up * 1.0
    slab = box("Slab", (1.0, 1.0, 0.05), tuple(at), plain_mat("Slab"), subdiv=60)
    slab.rotation_euler = (math.radians(50.0), 0.0, 0.0)
    bpy.context.view_layer.update()
    print(f"GLASSSHADE slab triangles {sum(len(p.vertices) - 2 for p in slab.data.polygons)}")
    n = rays_of("HEAVY")
    if n > 0.02 * open_n:
        bad.append(f"HEAVY: the glass behind a heavy slab threw the sun ({n} rays)")
    # WINDOW: the same slab of clear glass
    slab.data.materials.clear(); slab.data.materials.append(glass_mat("Window"))
    n = rays_of("WINDOW")
    if n < 0.3 * open_n:
        bad.append(f"WINDOW: the light through a clear pane did not go on ({n} rays, {open_n} in the open)")
    # PANE AND ROOF (1.79.4): the pane of clear glass, and beyond it towards the sun an opaque roof: no light (before:
    # the pane was taken for the last thing on the way, the roof never looked at)
    bpy.ops.mesh.primitive_plane_add(size=1.0, location=tuple(up * 1.6))
    proof = bpy.context.object; proof.name = "Roof"; proof.rotation_euler = (math.radians(50.0), 0.0, 0.0)
    proof.data.materials.append(plain_mat("Roof")); core.ensure_id(proof)
    rc.SHADE_TRIS = 2_000_000
    rc._blockers_box = real_box                      # (all of it in the BVH: only the way through the pane counts)
    bpy.context.view_layer.update()
    n = rays_of("PANE AND ROOF")
    if n > 0.02 * open_n:
        bad.append(f"PANE AND ROOF: the glass threw the sun through a pane with a roof beyond it ({n} rays)")
    bpy.data.objects.remove(proof)
    # LAMP: a lamp over the glass instead of the sun; the heavy slab (opaque) between them: no light; without: light
    slab.data.materials.clear(); slab.data.materials.append(plain_mat("Slab2"))
    bpy.data.objects.remove(sun)
    lamp = bpy.data.objects.new("Lamp", bpy.data.lights.new("Lamp", "POINT")); bpy.context.scene.collection.objects.link(lamp)
    lamp.location = tuple(up * 2.0); lamp.data.energy = 200.0; lamp.data.shadow_soft_size = 0.02
    bpy.context.view_layer.update()
    n_shut = rays_of("LAMP behind the slab")
    slab.hide_render = True; slab.hide_set(True); bpy.context.view_layer.update()
    n_open = rays_of("LAMP open")
    if n_open <= 0:
        bad.append("LAMP: no light through the glass from a lamp in the open")
    elif n_shut > 0.02 * n_open:
        bad.append(f"LAMP: the glass behind a heavy slab threw the lamp's light ({n_shut} rays, {n_open} in the open)")
except Exception as exc:  # noqa: BLE001
    import traceback
    traceback.print_exc()
    bad.append(f"error: {exc}")
print("GLASSSHADE_FAIL " + "; ".join(bad) if bad else "GLASSSHADE_OK a glass in the shade throws no sunlight, whatever the budget")
sys.exit(1 if bad else 0)
