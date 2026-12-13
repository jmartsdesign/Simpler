"""(1.79.4) The depth of field of the final image is the one of the view. The image is the part of the view
inside the frame guide: to frame it the camera of the final render takes a longer lens (a tall image in a wide view:
35 -> about 100 mm), and Blender opens the aperture with the focal length (diameter = lens / f-stop) - with the same
f-stop the background was blurred about three times as much as in the view. Checks, for a view 1600 x 900 and images
tall (600 x 1100), square, wide (1920 x 1080), lenses 24 / 35 / 85 mm, f-stops 1.4 / 2.8 / 8:
- APERTURE: the aperture of the final camera (lens / f-stop) is the one of the view (within 0.1%);
- FRAME: what the final camera frames is still the frame guide (its lens as before);
- IDEMPOTENT: fitting twice gives the same camera.
Prints DOFFINAL_OK or DOFFINAL_FAIL <why>."""
import math
import os
import sys

import bpy

sys.path.insert(0, os.environ.get("SIMPLER_ENGINE") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "engine"))
from simpler import history, render  # noqa: E402

bad = []
try:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    history.reset()
    render.STATE.vp_size = (1600, 900)
    worst = 0.0
    for lens in (24.0, 35.0, 85.0):
        for fstop in (1.4, 2.8, 8.0):
            for (w, h) in ((600, 1100), (1000, 1000), (1920, 1080)):
                render.STATE.camera.update({"lens": lens, "dof": True, "fstop": fstop, "focus": 300.0})
                render.apply_camera()
                cam = render.camera_object()
                a_view = cam.data.lens / cam.data.dof.aperture_fstop
                render.fit_camera_to_render(w, h)
                L1, f1 = cam.data.lens, cam.data.dof.aperture_fstop
                render.fit_camera_to_render(w, h)
                if abs(cam.data.lens - L1) > 1e-9 or abs(cam.data.dof.aperture_fstop - f1) > 1e-9:
                    bad.append(f"IDEMPOTENT: {lens} mm f/{fstop} {w}x{h}")
                a_fin = L1 / f1
                err = abs(a_fin / a_view - 1.0)
                worst = max(worst, err)
                # the lens that frames the guide (as before 1.88.178)
                av, ar = 1600 / 900, w / h
                hfov = 2 * math.atan(18.0 / lens)
                vfov = 2 * math.atan(math.tan(hfov / 2) / av)
                rect = hfov if ar >= av else 2 * math.atan(math.tan(vfov / 2) * ar)
                if abs(L1 / (18.0 / math.tan(rect / 2)) - 1.0) > 1e-5:
                    bad.append(f"FRAME: {lens} mm {w}x{h}: lens {L1:.3f}")
                if (lens, fstop, w) == (35.0, 2.8, 600):
                    print(f"DOFFINAL 35 mm f/2.8, image 600x1100 in a view 1600x900: final lens {L1:.1f} mm, f/{f1:.2f}, "
                          f"aperture {a_fin:.2f} mm (view {a_view:.2f} mm)")
    print(f"DOFFINAL worst difference of the aperture from the view: {worst * 100:.2f}%")
    if worst > 0.001:
        bad.append(f"APERTURE: the final image opens up to {worst * 100:.0f}% more (or less) than the view")
except Exception as exc:  # noqa: BLE001
    import traceback
    traceback.print_exc()
    bad.append(f"RUN: {type(exc).__name__}: {exc}")
print("DOFFINAL_OK" if not bad else "DOFFINAL_FAIL " + "; ".join(sorted(set(bad))[:4]))
