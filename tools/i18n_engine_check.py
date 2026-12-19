"""(1.79.4) Every text of the engine shown to the user has its English. With Simpler in English the bar of a
video read «Stoffa al vento: simulazione · 1 of 1» (the counter in English, the phase in Italian): the text had no
entry in i18n.EN, and tr() gives the Italian then. Reads every engine/simpler/*.py: each tr("...") with a written text
must have it in i18n.EN.
Prints I18NENGINE_OK or I18NENGINE_FAIL <the texts without English>."""
import ast
import glob
import os
import sys

eng = os.environ.get("SIMPLER_ENGINE") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "engine")
d = os.path.join(eng, "simpler")
src = open(os.path.join(d, "i18n.py"), encoding="utf-8").read()
EN = None
PT = None
for n in ast.parse(src).body:
    if isinstance(n, ast.Assign) and any(getattr(x, "id", "") == "EN" for x in n.targets):
        EN = ast.literal_eval(n.value)
    if isinstance(n, ast.Assign) and any(getattr(x, "id", "") == "PT" for x in n.targets):
        PT = ast.literal_eval(n.value)
miss = {}
for f in sorted(glob.glob(os.path.join(d, "*.py"))):
    try:
        tree = ast.parse(open(f, encoding="utf-8").read())
    except SyntaxError:
        continue
    for n in ast.walk(tree):
        if isinstance(n, ast.Call) and getattr(n.func, "id", getattr(n.func, "attr", "")) == "tr" and n.args:
            a = n.args[0]
            if isinstance(a, ast.Constant) and isinstance(a.value, str) and a.value not in (EN or {}):
                miss.setdefault(a.value, set()).add(os.path.basename(f))
            if isinstance(a, ast.Constant) and isinstance(a.value, str) and a.value not in (PT or {}):
                miss.setdefault(a.value, set()).add(os.path.basename(f) + " (pt)")
print(f"I18NENGINE {len(EN or {})} texts with English, {len(PT or {})} with Portuguese; without: {len(miss)}")
for k, v in sorted(miss.items())[:20]:
    print(f"  {k!r} ({', '.join(sorted(v))})")
print("I18NENGINE_OK" if not miss else "I18NENGINE_FAIL " + "; ".join(sorted(miss)[:6]))
sys.exit(1 if miss else 0)
