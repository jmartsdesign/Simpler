"""(1.88.228 / 1.79.4) Opening a project: the old scene leaves the view at once (16/12: «è molto fastidioso vedere la
vecchia scena mentre si carica la nuova»). C# and JS only read here:
  APP:   OpenProjectPath sends «openStart» to the view before the engine opens the file, always asks a new reading of
         the view (ForcePreviewReload, also when the open fails: the view gets back what the engine has), and sends
         «openEnd» at the end;
  VIEW:  «openStart» empties the scene (clearScene, the gizmo, the materials) and covers the view; the cover goes when
         the new scene is read (end of loadScene, also when it could not be read) or at «openEnd» if no reading is on
         the way, and in any case after 3 minutes.
   python tools/open_clear_check.py [folder of the app]      → OPENCLEAR_OK / OPENCLEAR_FAIL
"""
import os
import re
import sys

here = os.path.dirname(os.path.abspath(__file__))
app = sys.argv[1] if len(sys.argv) > 1 else os.path.join(here, "..", "app", "Simpler")
bad = []


def read(p):
    try:
        with open(p, encoding="utf-8-sig") as f:
            return f.read()
    except OSError:
        return ""


cmd = read(os.path.join(app, "MainWindow.Commands.cs"))
js = read(os.path.join(app, "web", "viewer.js"))
op = cmd[cmd.find("async Task OpenProjectPath("):]
op = op[:op.find("\n        }\n")]
a, b, c = op.find('type = "openStart"'), op.find('api.Post("open"'), op.find('type = "openEnd"')
if a < 0 or b < 0 or c < 0 or not (a < b < c):
    bad.append("APP: openStart before the engine opens and openEnd at the end are not sent")
if re.search(r'if \(hasView\) ForcePreviewReload\("open"\)', op) or 'ForcePreviewReload("open")' not in op:
    bad.append("APP: the view is not read again at every opening")
if "case 'openStart':" not in js or "case 'openEnd':" not in js:
    bad.append("VIEW: openStart / openEnd not handled")
m = re.search(r"function openingOn\([^)]*\) \{(.*?)\n\}", js, re.S)
if not m or "clearScene()" not in m.group(1) or "attachGizmos(null)" not in m.group(1) or "releaseAll()" not in m.group(1) or "180000" not in m.group(1):
    bad.append("VIEW: openStart does not empty the scene and cover the view")
ls = js[js.find("async function loadScene("):]
ls = ls[:ls.find("\n}\n")]
if ls.count("openingOff()") < 2:
    bad.append("VIEW: the cover does not go when the new scene is read (or could not be)")
print("OPENCLEAR_FAIL " + "; ".join(bad) if bad else "OPENCLEAR_OK the old scene leaves the view when a project is opened")
sys.exit(1 if bad else 0)
