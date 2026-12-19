"""The server compresses large pages and lets the browser keep versioned cover pictures."""
import gzip
import http.client
import http.server
import json
import os
import tempfile
import threading

from studio import serve as SV

n = 0


def check(name, cond):
    global n
    n += 1
    if not cond:
        raise SystemExit("FAIL: " + name)
    print("ok  ", name)


root = tempfile.mkdtemp(prefix="studio-speed-")
os.makedirs(os.path.join(root, "x"))
open(os.path.join(root, "x", "thumb-cover-v2.png"), "wb").write(b"\x89PNG" + b"0" * 50)
big = json.dumps({"items": [{"id": "a%d" % i, "title": "A long repeated title"} for i in range(200)]}).encode()
srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), SV.make_handler(root, overrides={"/big": big, "/small": b"hi"}, quiet=True))
threading.Thread(target=srv.serve_forever, daemon=True).start()


def get(path, enc=None):
    c = http.client.HTTPConnection("127.0.0.1", srv.server_address[1])
    c.request("GET", path, headers={"Accept-Encoding": enc} if enc else {})
    r = c.getresponse()
    return r, r.read()


try:
    r, b = get("/big", "gzip")
    check("a large response is compressed when the browser accepts gzip", r.getheader("Content-Encoding") == "gzip" and len(b) < len(big) / 2 and gzip.decompress(b) == big)
    r, b = get("/big")
    check("and left alone when it does not", r.getheader("Content-Encoding") is None and b == big)
    r, b = get("/small", "gzip")
    check("a tiny response is not compressed", r.getheader("Content-Encoding") is None and b == b"hi")
    r, _ = get("/x/thumb-cover-v2.png?v=123")
    check("a cover picture asked for by version is kept by the browser", r.status == 200 and "immutable" in (r.getheader("Cache-Control") or "") and "private" in r.getheader("Cache-Control"))
    r, _ = get("/x/thumb-cover-v2.png")
    check("without a version it is never kept", r.getheader("Cache-Control") == "no-store")
    r, _ = get("/nope/thumb-cover-v2.png?v=1")
    check("a missing cover is not kept either", r.status == 404 and r.getheader("Cache-Control") == "no-store")
    r, _ = get("/big?v=1", "gzip")
    check("other files stay uncached whatever the query", r.getheader("Cache-Control") == "no-store")
finally:
    srv.shutdown()
print("all passed (%d)" % n)
