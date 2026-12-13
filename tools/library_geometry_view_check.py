"""(1.79.4) A new geometry of pieces drawn from a library model («Ottimizza poligoni», «Modifica modello», «Adatta
all'oggetto») does not send the whole real-time view to be prepared again: their prototype changes with the geometry
(core.proto_key) and the view swaps it. Before, one such piece forced the whole view (the most frequent reason in the
log after the import, «forced (new geometry of «Ottimizza poligoni»)»). Reads MainWindow.Decimate.cs, ViewNewGeometry:
  - LIBRARY: the pieces of a library model are left out of what is exported, not a reason for the whole view;
  - OWN: the other pieces still take their new shape alone (AddPartToViewer replace).
Prints LIBGEOVIEW_OK or LIBGEOVIEW_FAIL <why>."""
import os
import re
import sys

app = os.environ.get("APP") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "app", "Simpler")
src = open(os.path.join(app, "MainWindow.Decimate.cs"), encoding="utf-8").read()
m = re.search(r"async Task ViewNewGeometry\(.*?\n        }\n", src, re.S)
body = m.group(0) if m else ""
bad = []
if not body:
    bad.append("ViewNewGeometry not found")
if "!fromLibrary" in body:
    bad.append("LIBRARY: a piece of a library model prepares the whole view again")
if "AddPartToViewer(own, replace: true)" not in body:
    bad.append("OWN: the other pieces do not take their new shape alone")
print("LIBGEOVIEW_FAIL " + "; ".join(bad) if bad else "LIBGEOVIEW_OK new geometry of library pieces: their prototype, not the whole view")
sys.exit(1 if bad else 0)
