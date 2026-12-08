"""(1.79.4, from the DEV 1.88.112) No falling flake inside an object (Luca: «basta solo che i fiocchi non penetrino negli oggetti, ad esempio
dentro un'auto»). Before, the flakes were kept out only of what shelters (the shelter map: roofs, porches, trees): an
object that does not shelter - a car - had flakes inside it. Now as the raindrops: none inside or under what the
weather hits (raindrops._surface), in the still picture. A box of 4 × 2 × 1.5 m (a car) 6 m in
front of the camera: no flake inside it; flakes all around it.
Prints SNOWINSIDE_OK or SNOWINSIDE_FAIL <why>."""
import os
import sys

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


CAM = {"pos": (0.0, -10.0, 1.7), "target": (0.0, 0.0, 1.0), "aspect": 1.5, "lens": 35.0, "width": 1200}


def inside(P):
    import numpy as np
    return int(np.sum((np.abs(P[:, 0]) < 1.9) & (np.abs(P[:, 1] + 4.0) < 0.9) & (P[:, 2] > 0.05) & (P[:, 2] < 1.45)))


def near(P):
    import numpy as np
    return int(np.sum((np.abs(P[:, 0]) < 4) & (np.abs(P[:, 1] + 4.0) < 3) & (P[:, 2] > 0.05) & (P[:, 2] < 3)))


try:
    previews.enqueue_sky = lambda blend, out, w, h, samples=4, key="sky": 1
    bpy.ops.wm.read_factory_settings(use_empty=True)
    history.reset()
    from simpler import snowfall
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, -4.0, 0.75))
    car = bpy.context.active_object
    car.scale = (4.0, 2.0, 1.5)
    bpy.context.view_layer.update()
    call("POST /api/ambience", sun={"hour": 12.0},
         snow={"fall": True, "fallAmount": 1.0, "fallGust": 0.3, "fallZones": 0.0, "fallFar": 30.0, "outdoor": False})
    st = snowfall.settings()
    P, _R, _V = snowfall.generate(st, CAM)
    if inside(P) or near(P) < 50:
        bad.append(f"still picture: {inside(P)} flakes inside the car ({near(P)} around it)")
except Exception as ex:  # noqa: BLE001
    import traceback
    traceback.print_exc()
    bad.append(f"error: {ex}")

print("SNOWINSIDE_FAIL " + "; ".join(bad) if bad else "SNOWINSIDE_OK no flake inside an object")
sys.exit(1 if bad else 0)
