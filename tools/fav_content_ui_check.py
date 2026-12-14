"""(1.88.198) The hearts of the favourites go on commands that are the same in every project, with the same words:
the key of a heart is the words of its command. A command whose words are made with L.F (a name, a count, a length
of THIS project: «Camera · 29 keyframe», «Percorso 1 · 9,7 m», «Elimina l'animazione della camera (29 keyframe)») got a
heart that meant nothing in another project and changed key at every keyframe. Checked in the code of the app:
every button, switch or slider whose words are made with L.F is marked Tag = "content" (no heart) within its
statement and the lines that set it up; the rows of the paths (RouteRow) and of the animated things (AnimRow) are
marked; the card «Movimenti di camera» lays its kinds out with equal buttons (SegmentedFill) - these last
where the app has them. Prints FAVCONTENT_OK or
FAVCONTENT_FAIL <why>."""
import glob
import os
import re
import sys

root = os.environ.get("SIMPLER_APP") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "app", "Simpler")
bad = []
pat = re.compile(r'(?:Theme\.Button|new Toggle|new ValueSlider)\(\s*(?:Theme\.IconText\([^,]+,\s*)?L\.F\(')
for p in sorted(glob.glob(os.path.join(root, "*.cs"))):
    lines = open(p, encoding="utf-8-sig").read().split("\n")
    for i, ln in enumerate(lines):
        if not pat.search(ln):
            continue
        m = re.search(r'var\s+(\w+)\s*=', ln)
        name = m.group(1) if m else None
        near = "\n".join(lines[i:i + 14])
        ok = ('Tag = "content"' in ln) or (name and re.search(r'\b%s\.Tag\s*=\s*"content"' % re.escape(name), near))
        if not ok:
            bad.append(f"{os.path.basename(p)}:{i + 1} words made with L.F and a heart: {ln.strip()[:90]}")
def read(f):
    p = os.path.join(root, f)
    return open(p, encoding="utf-8-sig").read() if os.path.exists(p) else ""


# (the animation, its paths and its camera: only where the app has them - not in the 1.79 line)
for f, fn in (("MainWindow.Routes.cs", "UIElement RouteRow("), ("MainWindow.Anim.cs", "UIElement AnimRow(")):
    s = read(f)
    i = s.find(fn)
    if i >= 0 and 'Tag = "content"' not in s[i:i + 600]:
        bad.append(f"{fn.split()[1]} rows (of this project) get a heart")
s = read("MainWindow.Anim.cs")
i = s.find('RouteTitle(L.T("Movimenti di camera")')
if i >= 0 and "Theme.SegmentedFill(out var cmBtns" not in s[i:i + 1500]:
    bad.append("the kinds of «Movimenti di camera» are not equal buttons as wide as the card")
print("FAVCONTENT_FAIL " + "; ".join(bad) if bad else "FAVCONTENT_OK no heart on the words of this project (names, counts, lengths); the kinds of the camera movements in equal buttons")
