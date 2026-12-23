"""The library's "Changed" time is when something was edited, not when a page was rebuilt; pictures are drawn in the background. Run: python3 -m studio.tests.test_library_order"""
import os
import tempfile
import time

from studio import docs, library as L, sheet as SH

ok = 0


def check(name, cond):
    global ok
    assert cond, "FAIL " + name
    print("PASS", name)
    ok += 1


root = tempfile.mkdtemp(prefix="studio-order-")
SH.scaffold("sh1", "Sheet one", root) if hasattr(SH, "scaffold") else None
docs.scaffold("doc1", "Doc one", root)
sj = os.path.join(root, "sh1", "sheet.json")
dj = os.path.join(root, "doc1", "doc.json")
old = time.time() - 30 * 86400
for p in (sj, dj):
    os.utime(p, (old, old))
# the page is older than the code, as after an update or a deploy
for f in ("sh1/sheet.html", "doc1/doc.html"):
    p = os.path.join(root, f)
    if os.path.exists(p):
        os.utime(p, (old - 100, old - 100))
d = L.scan(root, background=True)
by = {i["id"]: i for i in d["items"]}
check("a rebuilt sheet keeps the time it was last edited", abs(by["sh1"]["modified"] - old) < 2 and abs(os.path.getmtime(sj) - old) < 2)
check("a rebuilt doc keeps it too", abs(by["doc1"]["modified"] - old) < 2)
SH.edit(os.path.join(root, "sh1"), lambda spec: None)
check("saving a sheet that did not change does not touch the file", abs(os.path.getmtime(sj) - old) < 2)
SH.edit(os.path.join(root, "sh1"), lambda spec: spec["tabs"][0]["cells"].update({"A1": {"v": "hello"}}))
check("a real edit does move the time", os.path.getmtime(sj) > old + 100)
d = L.scan(root, background=True)
check("and the edited sheet now comes first", d["items"][0]["id"] == "sh1")
t = time.time()
L.scan(root, background=True)
check("a library scan does not wait for pictures to be drawn", time.time() - t < 3)
print("all passed (%d)" % ok)
