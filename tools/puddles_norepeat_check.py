"""(1.88.120) The puddles no longer repeat every «Dimensione» metres (Luca, a parking lot seen from above: «le pozzanghere a
ripetizione di schemi identici»). The map of the puddles was laid as a wallpaper: the same puddles in rows. Now (rain
v33, PUD_NS) it is turned and pushed around by two bigger maps, as the snow since v25. Checks, path traced from
straight above over a white plane of 5 x 5 tiles (Dimensione 0 = 2.5 m), puddles 50 %, clear sky light only:
- the picture against itself moved by one tile (x and y): correlation under 0.5 (before: ~1, the same puddles);
- the share of the ground under water stays the amount asked (within 0.06 of the old map's share): the warp takes
  the map's own values, it does not change how much is puddle.
Prints PUDNOREPEAT_OK or PUDNOREPEAT_FAIL <why>."""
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


try:
    import numpy as np
    from simpler import rain
    previews.enqueue_sky = lambda blend, out, w, h, samples=4, key="sky": 1
    bpy.ops.wm.read_factory_settings(use_empty=True)
    history.reset()
    T = rain.tile_size(0.0)                       # 2.5 m
    K = int(os.environ.get("PUD_TILES") or 5)     # tiles across
    bpy.ops.mesh.primitive_plane_add(size=K * T, location=(0.37, 0.21, 0))
    pl = bpy.context.active_object
    m = bpy.data.materials.new("white")
    m.use_nodes = True
    p = m.node_tree.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = (0.8, 0.8, 0.8, 1)
    p.inputs["Roughness"].default_value = 0.9
    pl.data.materials.append(m)
    call("POST /api/ambience", sun={"hour": 12.0}, rain={"drop": False, "wet": 0.0, "puddles": 0.5, "size": 0.0,
                                                           "look": 0.0, "outdoor": False})
    rain.ensure()
    sc = bpy.context.scene
    cam = bpy.data.objects.new("c", bpy.data.cameras.new("c"))
    sc.collection.objects.link(cam)
    sc.camera = cam
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = K * T
    cam.location = (0.37, 0.21, 30)
    cam.rotation_euler = (0, 0, 0)
    sc.render.engine = "CYCLES"
    sc.cycles.samples = 8
    sc.cycles.seed = 1
    R = 250
    sc.render.resolution_x = sc.render.resolution_y = R
    sc.render.filepath = os.environ.get("PUD_PNG") or f"{bpy.app.tempdir or '/tmp/'}pud_norepeat.png"
    bpy.ops.render.render(write_still=True)
    im = bpy.data.images.load(sc.render.filepath)
    a = np.array(im.pixels[:]).reshape(R, R, 4)[:, :, :3].mean(2)
    lag = R // K

    def corr(x, y):
        x, y = x.ravel() - x.mean(), y.ravel() - y.mean()
        return float((x @ y) / max(1e-12, np.sqrt((x @ x) * (y @ y))))
    cx, cy = corr(a[:, :-lag], a[:, lag:]), corr(a[:-lag], a[lag:])
    thr = 0.5 * (np.percentile(a, 5) + np.percentile(a, 95))
    share = float((a < thr).mean())
    # the old map's share, from the map itself: the threshold of the formula (t = 1 - 0.55 * amount)
    img = rain._mask_image()
    w_, h_ = img.size
    mp = np.array(img.pixels[:]).reshape(h_, w_, -1)[:, :, 0]
    share_map = float((mp > 1 - 0.55 * 0.5).mean())
    print(f"correlation one tile away: x {cx:.3f} y {cy:.3f}; under water {share:.3f} (the map: {share_map:.3f})")
    if max(cx, cy) > 0.5:
        bad.append(f"the puddles repeat every tile (correlation {max(cx, cy):.2f})")
    if abs(share - share_map) > 0.06:
        bad.append(f"the share under water changed: {share:.3f} against {share_map:.3f}")
except Exception as ex:  # noqa: BLE001
    import traceback
    traceback.print_exc()
    bad.append(f"error: {ex}")

print("PUDNOREPEAT_FAIL " + "; ".join(bad) if bad else "PUDNOREPEAT_OK the puddles do not repeat, as much ground under water")
sys.exit(1 if bad else 0)
