"""(1.79.4) An object put inside a library piece in the tree (an animated admiral dragged under the ship that sails)
is an object of the scene of its own: the real-time view draws it as such. The prototype of the piece (paint.proto:
what the view draws for the piece) took it too - every object under the piece - and the view showed it twice, one
copy still where it was when the prototype was made; the path tracing had it once.
A ship (a library piece: root and a part, tag_pieces) and an admiral (another object) moved under it (POST /api/parent):
  PROTO:  the prototype has the ship and its part, not the admiral; nor the admiral's materials;
  KEY:    the key of the prototype does not change when the admiral moves on the ship (no new prototype at every move);
  PARTS:  a part added while the model is open (Apri il modello) is still a part of it once closed; the admiral, inside
          before the model was opened, is not made a part of it when it is closed;
  OLD:    a project where an older close of the model made an animated model inside it a part of it: left out of
          the prototype, and given back to itself when the project is opened (scene_ops.repair_foreign);
  OUT:    the admiral is still in the scene and drawn by the view on its own (not a painted piece).
Prints PROTOFOREIGN_OK or PROTOFOREIGN_FAIL <why>."""
import os
import sys

import bpy

here = os.path.dirname(os.path.abspath(__file__))
eng = os.environ.get("SIMPLER_ENGINE") or os.path.join(here, "..", "engine")
sys.path.insert(0, eng)
from simpler import server, history, core, paint, scene_ops  # noqa: E402

bad = []


def call(key, **data):
    job = server._Job(key, data)
    server._run_job(job)
    if job.error:
        raise RuntimeError(f"{key}: {job.error}")
    return job.result


def mesh(name, loc, mat):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc)
    o = bpy.context.object
    o.name = name
    m = bpy.data.materials.new(mat)
    o.data.materials.append(m)
    return o


try:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    history.reset()
    ship = mesh("Ship", (0, 0, 0), "Hull")
    part = mesh("Mast", (0, 0, 2), "Wood")
    part.parent = ship
    part.matrix_parent_inverse = ship.matrix_world.inverted()
    if not paint.tag_pieces(ship, "m_ship"):
        raise RuntimeError("the ship is not a library piece")
    adm = mesh("Admiral", (5, 0, 0), "Coat")
    for o in (ship, part, adm):
        core.ensure_id(o)
    bpy.context.view_layer.update()
    key0 = core.proto_key(ship)
    call("POST /api/parent", ids=[adm["simpler_id"]], parent=ship["simpler_id"])
    bpy.context.view_layer.update()
    if adm.parent is not ship:
        raise RuntimeError("the admiral did not go under the ship")
    # PROTO
    objs = paint.proto_objects(ship) if hasattr(paint, "proto_objects") else \
        [o for o in [ship] + list(ship.children_recursive) if o.type == "MESH"]      # (as the prototype took them before)
    names = sorted(o.name for o in objs)
    if names != ["Mast", "Ship"]:
        bad.append(f"PROTO: the prototype of the ship has {names} (Mast, Ship)")
    mats = paint._proto_mats(ship)
    if "Coat" in mats:
        bad.append("PROTO: the materials of the prototype have the admiral's")
    # KEY
    k1 = core.proto_key(ship)
    adm.location.x += 1.5
    bpy.context.view_layer.update()
    k2 = core.proto_key(ship)
    if k1 != k2 or k1 != key0:
        bad.append("KEY: the key of the prototype changes with the admiral on the ship (a new prototype at every move)")
    # OUT
    js = core.object_json(adm)
    if js.get("paintRoot") or js.get("paintModel") or adm.get("simpler_paint_model"):
        bad.append("OUT: the admiral became a part of the ship")
    # PARTS
    scene_ops.open_model({"id": ship["simpler_id"]})
    flag = mesh("Flag", (0, 0, 4), "Cloth")
    flag.parent = ship
    core.ensure_id(flag)
    scene_ops.close_models({})
    objs = paint.proto_objects(ship) if hasattr(paint, "proto_objects") else []
    if "Flag" not in [o.name for o in objs]:
        bad.append("PARTS: a part added to the opened model is not in its prototype once closed")
    if adm.get("simpler_paint_model") or "Admiral" in [o.name for o in objs]:
        bad.append("PARTS: opening and closing the ship made the admiral a part of it")
    # OLD: a project where closing the ship had made an animated model (a skeleton and its mesh) a part of it
    bpy.ops.object.armature_add(location=(1, 0, 0))
    arm = bpy.context.object
    arm.parent = ship
    body = mesh("Body", (1, 0, 0.5), "Skin")
    body.parent = arm
    body.modifiers.new("Armature", "ARMATURE").object = arm
    for o in (arm, body):
        core.ensure_id(o)
        o["simpler_paint_model"] = "m_ship"
    if "Body" in [o.name for o in (paint.proto_objects(ship) if hasattr(paint, "proto_objects") else [body])]:
        bad.append("OLD: an animated model marked as a part of the ship is in its prototype")
    if not hasattr(scene_ops, "repair_foreign") or scene_ops.repair_foreign() < 2 or body.get("simpler_paint_model"):
        bad.append("OLD: opening the project does not give the animated model back to itself")
except Exception as ex:                                 # noqa: BLE001
    import traceback
    traceback.print_exc()
    bad.append(f"error: {ex}")

print("PROTOFOREIGN_OK" if not bad else "PROTOFOREIGN_FAIL " + " | ".join(bad))
