"""(1.79.4) A model imported into a scene already in the real-time view is added alone (a chair from Poly Haven
into a scene of 40 M triangles - 53 s of «Preparing the 3D view», the scene gone meanwhile). Reads
MainWindow.Viewport.cs, SyncViewer:
  - PART: a frame asked on an object (import) with a view that has the scene goes the way of the parts (framePart),
    the whole view only for an empty view, a forced one, or one being prepared;
  - FRAME: after the part, the view is asked to frame the object (the message «frame», in order after «addPart»).
Prints IMPORTVIEW_OK or IMPORTVIEW_FAIL <why>."""
import os
import re
import sys

app = os.environ.get("APP") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "app", "Simpler")
src = open(os.path.join(app, "MainWindow.Viewport.cs"), encoding="utf-8").read()
m = re.search(r"async Task SyncViewer\(.*?\n        }\n", src, re.S)
bad = []
body = m.group(0) if m else ""
if not body:
    bad.append("SyncViewer not found")
if 'if (frameId != null) why = "frame requested' in body:
    bad.append("PART: an import prepares the whole view again")
if "framePart" not in body or "!_forceReload && _structure.Count > 0" not in body:
    bad.append("PART: no way of the parts for an import")
if 'if (framePart) SendToWeb(new { type = "frame"' not in body:
    bad.append("FRAME: the imported model is not framed after it is added")
print("IMPORTVIEW_FAIL " + "; ".join(bad) if bad else "IMPORTVIEW_OK a model imported is added alone to the view, then framed")
sys.exit(1 if bad else 0)
