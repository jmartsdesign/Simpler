"""(1.88.182, NumText) The box of a slider shows the value whole: «Sposta Y» of a texture at -0.0046 was shown «-0,004»
(7 characters in a box for 6: the last figure cut away), and an offset of -0.00004 was written «-0» - the texture looked
not moved. ZERO: a value too small for the format is written with two significant figures, a zero never «-0». FITS: the
text of -0.0046 fits in the box of the slider (62 px, padding 6+6, edge 2) at the size given, at full size the short
ones. Builds app/Simpler/NumText.cs on its own with the dotnet SDK. Prints NUMTEXT_OK or NUMTEXT_FAIL <why>."""
import os
import shutil
import subprocess
import sys
import tempfile

here = os.path.dirname(os.path.abspath(__file__))
src = os.path.join(os.environ.get("SIMPLER_APP") or os.path.join(here, "..", "app", "Simpler"), "NumText.cs")
if not os.path.exists(src):
    print("NUMTEXT_FAIL no NumText.cs: the box writes the value with the format alone (-0.00004 → «-0», -0.0046 cut)")
    sys.exit(0)
d = tempfile.mkdtemp(prefix="numtext")
try:
    open(os.path.join(d, "t.csproj"), "w").write(
        '<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup><OutputType>Exe</OutputType><TargetFramework>net8.0</TargetFramework>'
        '<Nullable>enable</Nullable><InvariantGlobalization>false</InvariantGlobalization></PropertyGroup></Project>')
    shutil.copy(src, os.path.join(d, "NumText.cs"))
    open(os.path.join(d, "Main.cs"), "w").write(r'''
using System; using System.Globalization; using Simpler;
class P { static void Main() {
  var it = new CultureInfo("it-IT"); var bad = new System.Collections.Generic.List<string>();
  void Eq(string got, string want, string what) { if (got != want) bad.Add($"{what}: «{got}» (want «{want}»)"); }
  Eq(NumText.Format(-0.0046, "0.####", it), "-0,0046", "-0.0046");
  Eq(NumText.Format(-0.00004, "0.####", it), "-0,00004", "-0.00004");
  Eq(NumText.Format(-0.0, "0.####", it), "0", "-0.0");
  Eq(NumText.Format(-1e-9, "0.##", it), "0", "-1e-9");
  Eq(NumText.Format(0.25, "0.##", it), "0,25", "0.25");
  Eq(NumText.Format(12, "0", it), "12", "12");
  double room = 62 - 6 - 6 - 2;
  var t = NumText.Format(-0.0046, "0.####", it); double fs = NumText.FitSize(t, room);
  if (t.Length * NumText.CharEm * fs > room + 0.01) bad.Add($"«{t}» at {fs} px is {t.Length * NumText.CharEm * fs:0.0} px in {room} px");
  if (NumText.FitSize("0,25", room) != 12.5) bad.Add("a short value not at full size");
  Console.WriteLine(bad.Count == 0 ? "NUMTEXT_OK the box writes small values and fits them whole" : "NUMTEXT_FAIL " + string.Join(" | ", bad));
} }''')
    r = subprocess.run(["dotnet", "run", "--project", d], capture_output=True, text=True, timeout=600)
    out = (r.stdout or "") + (r.stderr or "")
    line = next((l for l in out.splitlines() if l.startswith("NUMTEXT_")), None)
    print(line or "NUMTEXT_FAIL build: " + out[-600:].replace("\n", " "))
finally:
    shutil.rmtree(d, ignore_errors=True)
