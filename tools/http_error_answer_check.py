"""(1.79.4) «Video failed: Failed to fetch» (video in real time, 15/12): an error inside a request of the engine closed
the connection with no answer - the view only saw «Failed to fetch» and engine.log said nothing.
A request whose work raises an error must now:
  ANSWER: get an answer (500, JSON {ok:false, error}) - the view says the reason, not «Failed to fetch»;
  LOG:    leave «SIMPLER_HTTP <method> <path> failed» with the error in engine.log;
  ALIVE:  the engine answers the next request.
   set SIMPLER_ENGINE=<folder engine>   python tools/http_error_answer_check.py      → HTTPERR_OK / HTTPERR_FAIL
"""
import io, json, re, os, sys, threading, contextlib, urllib.request, urllib.error
sys.path.insert(0, os.environ.get("SIMPLER_ENGINE", os.path.join(os.path.dirname(__file__), "..", "engine")))
from http.server import ThreadingHTTPServer
from simpler import server

bad = []
H = server.Handler
inner = getattr(H, "_handle_inner", None) and "_handle_inner" or "_handle"
orig = getattr(H, inner)


def boom(self, method):
    if self.path.startswith("/api/boom"):
        raise RuntimeError("test error in a request")
    return orig(self, method)


setattr(H, inner, boom)
httpd = ThreadingHTTPServer(("127.0.0.1", 0), H)
port = httpd.server_address[1]
threading.Thread(target=httpd.serve_forever, daemon=True).start()
out = io.StringIO()
code, body, err = None, None, None
with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
    try:
        r = urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{port}/api/boom", data=b"{}", method="POST"), timeout=10)
        code, body = r.status, r.read()
    except urllib.error.HTTPError as e:
        code, body = e.code, e.read()
    except Exception as e:                              # noqa: BLE001
        err = repr(e)
log = out.getvalue()
if err or code != 500:
    bad.append(f"ANSWER: no answer to a request with an error ({err or code})")
else:
    try:
        j = json.loads(body)
        if j.get("ok") is not False or "test error" not in j.get("error", ""):
            bad.append(f"ANSWER: the answer does not say the error ({j})")
    except Exception:                                   # noqa: BLE001
        bad.append("ANSWER: the answer is not JSON")
if not re.search(r"SIMPLER_HTTP [\d:.]+ POST /api/boom failed", log) or "test error in a request" not in log:
    bad.append("LOG: engine.log does not say which request failed")
try:
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{port}/api/nope", method="GET"), timeout=10)
except urllib.error.HTTPError:
    pass
except Exception as e:                                  # noqa: BLE001
    bad.append(f"ALIVE: the engine does not answer after the error ({e!r})")
httpd.shutdown()
print("HTTPERR_FAIL: " + "; ".join(bad) if bad else "HTTPERR_OK: a request with an error gets a 500 answer with the reason and a SIMPLER_HTTP line in engine.log")
sys.exit(1 if bad else 0)
