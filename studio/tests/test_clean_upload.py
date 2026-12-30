"""Cleaning the HTML people send, and uploading pictures. No browser needed. Run: python3 -m studio.tests.test_clean_upload"""
import base64
import http.server
import json
import os
import tempfile
import threading
import urllib.error
import urllib.request

from studio import docs, serve as SV
from studio.clean import clean_block, clean_html

ok = 0


def check(name, cond):
    global ok
    assert cond, "FAIL " + name
    print("PASS", name)
    ok += 1


for s in ("a <b>x</b> &amp; y", "5 < 6 & 7", '<span style="color:#FF0000">x</span><br>', '<a href="https://a.b/c?x=1&amp;y=2">k</a>', 'x &nbsp; <a data-go="{{page:why}}">z</a>',
          '<svg viewBox="0 0 4 4"><path d="M0 0"/></svg>', 7, None):
    check(f"left exactly as it was: {str(s)[:40]}", clean_html(s) == s)
for s in ("<img src=x onerror=alert(1)>", "<script>alert(1)</script>", '<a href="java&#10;script:alert(1)">x</a>', "<svg onload=alert(1)>", "<!--><img src=x onerror=alert(1)>-->",
          '<iframe src="//e"></iframe>', '<a href="data:text/html,<script>1</script>">q</a>', "<svg><style><img src=x onerror=alert(1)></style></svg>", "<math><mtext><script>alert(1)</script></mtext></math>"):
    out = clean_html(s).lower()
    check(f"made safe: {s[:44]}", not any(x in out for x in ("onerror", "onload", "<script", "script:", "data:text", "<iframe", "<style")))
b = clean_block({"type": "table", "cols": '1fr" onclick="x', "rows": [["<i onclick=x>a</i>", 3]]})
check("a setting cannot break out of its attribute, and numbers stay numbers", '"' not in b["cols"] and b["rows"] == [["<i>a</i>", 3]])
check("chart labels are not treated as HTML", clean_block({"type": "chart", "categories": ["<b>"]})["categories"] == ["<b>"])

root = tempfile.mkdtemp(prefix="studio-up-")
docs.scaffold("d", "D", root)
f = os.path.join(root, "d")
docs.apply(f, [{"op": "add", "after": "start", "block": {"id": "x1", "type": "paragraph", "html": "hi<script>alert(1)</script>"}}])
check("a doc block is cleaned when it is saved, and keeps the id it was given", json.load(open(f + "/doc.json"))["blocks"][0] == {"id": "x1", "type": "paragraph", "html": "hi"})
srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), SV.make_handler(root, library=True, quiet=True))
threading.Thread(target=srv.serve_forever, daemon=True).start()
PNG = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==")


def post(path, data, **h):
    try:
        r = urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{srv.server_address[1]}{path}", data=data, headers=h, method="POST"))
        return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")


code, r = post("/d/upload-image?name=../../My%20Photo.png", PNG)
check("a picture is saved under a safe name in assets", code == 200 and r["src"].startswith("my-photo-") and os.path.isfile(f"{f}/assets/{r['src']}"))
check("the same picture twice gives the same file", post("/d/upload-image?name=My%20Photo.png", PNG)[1] == r)
check("an SVG or a page is refused", post("/d/upload-image?name=a.png", b"<svg onload=alert(1)>")[0] == 400)
check("another site cannot upload", post("/d/upload-image?name=a.png", PNG, Origin="https://evil.example")[0] == 403)
check("an item that does not exist is refused", post("/nope/upload-image", PNG)[0] == 403 and post("/../upload-image", PNG)[0] == 403)
srv.shutdown()
print(f"all passed ({ok})")
