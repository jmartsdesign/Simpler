"""(1.79.4) The height of the ground with distributions in the scene (Luca, 8/12, official 1.79.3 on an island with
ecosystems, «Sunrise»: «Updating the environment» over 3 minutes on an RTX). ambience._ground_height cast 576 rays with
scene.ray_cast on the scene as Blender evaluates it: every copy of every distribution (354 M triangles there) had to be
evaluated and put in Blender's tree of triangles - minutes of CPU at every change of the Ambiente - and a copy lying
under z = 0 counted as a floor and lowered the ground. Now (as DEV 1.85.6) the rays meet only the floors - the
triangles of the objects of the scene in the band +3 mm / -10 cm, their own data - never the copies of a distribution.
Checks: a floor of 4 m at -6.5 mm -> ground at -10.5 mm, also with a distribution over 20 m whose copies (flat plates of
1,800 triangles, 3,600 of them) lie at -5 cm around the floor (before: ground at -54 mm); no floor -> -4 mm; the time of the measure is printed. Prints GROUNDCOPIES_OK / _FAIL."""
import os
import sys
import time

import bpy

sys.path.insert(0, os.environ.get("SIMPLER_ENGINE") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "engine"))
from simpler import ambience  # noqa: E402

bad = []


def copies(n_side=60):
    """A distribution as Simpler makes one: an object with Geometry Nodes putting a model on points - here flat plates
    of 40 cm at z = -5 cm over 60 x 60 points."""
    bpy.ops.mesh.primitive_grid_add(x_subdivisions=60, y_subdivisions=60, size=20, location=(0, 0, 0))
    pts = bpy.context.object
    pts.name = "distribution"
    bpy.ops.mesh.primitive_grid_add(x_subdivisions=30, y_subdivisions=30, size=0.4, location=(0, 0, -0.05))
    proto = bpy.context.object
    proto.name = "proto"
    proto.hide_render = True
    proto.hide_set(True)
    ng = bpy.data.node_groups.new("copies", "GeometryNodeTree")
    ng.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    gi, go = ng.nodes.new("NodeGroupInput"), ng.nodes.new("NodeGroupOutput")
    m2p = ng.nodes.new("GeometryNodeMeshToPoints")
    inst = ng.nodes.new("GeometryNodeInstanceOnPoints")
    oi = ng.nodes.new("GeometryNodeObjectInfo"); oi.inputs["Object"].default_value = proto
    oi.transform_space = "RELATIVE"
    ng.links.new(gi.outputs[0], m2p.inputs[0])
    ng.links.new(m2p.outputs[0], inst.inputs["Points"])
    ng.links.new(oi.outputs["Geometry"], inst.inputs["Instance"])
    ng.links.new(inst.outputs[0], go.inputs[0])
    mod = pts.modifiers.new("Simpler Scatter", "NODES"); mod.node_group = ng
    return pts


def measure():
    t = time.perf_counter()
    z = ambience._ground_height(None)
    return z, time.perf_counter() - t


try:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    z, _ = measure()
    if abs(z - ambience.GROUND_Z) > 1e-6:
        bad.append(f"no floor: ground at {z * 1000:.1f} mm (want {ambience.GROUND_Z * 1000:.1f})")
    bpy.ops.mesh.primitive_plane_add(size=4, location=(0, 0, -0.0065))
    z, _ = measure()
    if abs(z - (-0.0105)) > 1e-4:
        bad.append(f"floor at -6.5 mm: ground at {z * 1000:.1f} mm (want -10.5)")
    fl = bpy.context.object
    fl.hide_set(True)
    z, _ = measure()
    if abs(z - ambience.GROUND_Z) > 1e-6:
        bad.append(f"a hidden floor counted: ground at {z * 1000:.1f} mm")
    fl.hide_set(False)
    sol = fl.modifiers.new("thick", "SOLIDIFY"); sol.thickness = 0.02; sol.offset = -1.0
    bpy.context.view_layer.update()
    z, _ = measure()
    if abs(z - (-0.0105)) > 1e-4:
        bad.append(f"a floor with a Solidify (top at -6.5 mm): ground at {z * 1000:.1f} mm (want -10.5)")
    fl.modifiers.remove(sol)
    copies()
    bpy.context.view_layer.update()
    z, secs = measure()
    print(f"with the distribution: ground {z * 1000:.1f} mm, measured in {secs:.2f} s")
    if abs(z - (-0.0105)) > 1e-4:
        bad.append(f"with the copies of a distribution at -5 cm: ground at {z * 1000:.1f} mm (want -10.5: the copies are no floor)")
except Exception as e:
    import traceback
    traceback.print_exc()
    bad.append(f"{type(e).__name__}: {e}")
print("GROUNDCOPIES_FAIL " + "; ".join(bad) if bad else "GROUNDCOPIES_OK the ground under the floor, the copies of the distributions not counted")
sys.exit(1 if bad else 0)
