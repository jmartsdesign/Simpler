"""(1.79.4 / 1.88.203) The whole WebView2 of the view gone (BrowserProcessExited: a crash, the memory, an update of
WebView2 or of the driver of the card): before, the view stayed empty with «Il visualizzatore 3D si è chiuso
inaspettatamente» until Simpler was started again, and the log said only the kind. Checked in the code of the app:
BrowserProcessExited makes a NEW WebView2 in place of the old one and starts it as at the opening (StartViewer),
with a limit (not again and again); the log of a failed process has the reason, the exit code, the process, the
file that failed (its name only) and the memory of the PC; with the view let go for a final render (DEV) the new
WebView2 is made when the view comes back. Prints VIEWERBROWSER_OK or VIEWERBROWSER_FAIL <why>."""
import os

root = os.environ.get("SIMPLER_APP") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "app", "Simpler")


def read(f):
    p = os.path.join(root, f)
    return open(p, encoding="utf-8-sig").read().replace("\r\n", "\n") if os.path.exists(p) else ""


bad = []
busy = read("MainWindow.Busy.cs")
i = busy.find("void OnViewerFailed(")
fn = busy[i:i + 2500] if i >= 0 else ""
if "CoreWebView2ProcessFailedKind.BrowserProcessExited" not in fn or "RestartViewerAfterBrowserExit()" not in fn:
    bad.append("BrowserProcessExited: the view is not started again (stays empty until Simpler is restarted)")
j = busy.find("async Task RestartViewerAfterBrowserExit()")
body = busy[j:j + 2200] if j >= 0 else ""
if not body or "new Microsoft.Web.WebView2.Wpf.WebView2" not in body or "await StartViewer();" not in body:
    bad.append("no new WebView2 started in place of the one gone")
if body and "_browserRestarts.Count >= 3" not in body:
    bad.append("no limit to the restarts")
vp = read("MainWindow.Viewport.cs")
if "OnViewerFailed(e.ProcessFailedKind, ViewerFailDetail(e))" not in vp:
    bad.append("the log of a failed process has only its kind")
k = busy.find("static string ViewerFailDetail(")
det = busy[k:k + 1400] if k >= 0 else ""
for w in ("e.Reason", "e.ExitCode", "e.ProcessDescription", "Path.GetFileName(e.FailureSourceModulePath)", "Ram()"):
    if w not in det:
        bad.append("the detail of a failed process misses " + w)
sleep = read("MainWindow.ViewSleep.cs")
if "bool _viewAsleep" in sleep or "_viewAsleep" in busy:
    s0 = sleep.find("void StartViewerPage()")
    if s0 < 0 or "_browserGone" not in sleep[s0:s0 + 400] or "_browserGone = true" not in fn:
        bad.append("the WebView2 gone during a final render is not made anew when the view comes back")
print("VIEWERBROWSER_FAIL " + "; ".join(bad) if bad else "VIEWERBROWSER_OK the whole WebView2 gone: a new one, the last view shown again; the log says why")
