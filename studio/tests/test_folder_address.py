"""A folder address opens the item in it and never lists files. Run: python3 -m studio.tests.test_folder_address"""
import http.client
import http.server
import json
import os
import shutil
import tempfile
import threading

from studio import build as B, docs, serve as SV, sheet as SH

ok = 0


def check(name, cond, got=None):
    global ok
    assert cond, f"FAIL {name}: {got}"
    print("PASS", name)
    ok += 1


here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
lib = tempfile.mkdtemp(prefix="studio-folder-")
for src, name in (("quarterly-review", "dk"), ("runway-model", "sh"), ("product-memo", "dc"), ("product-memo", "own"), ("product-memo", "bad")):
    shutil.copytree(os.path.join(here, "examples", src), f"{lib}/{name}")
B.build(lib + "/dk")
SH.build(lib + "/sh")
docs.build(lib + "/dc")
for name, out in (("own", "my memo.html"), ("bad", "../dc/doc.html")):
    d = json.load(open(f"{lib}/{name}/doc.json"))
    d["meta"]["output"] = out
    json.dump(d, open(f"{lib}/{name}/doc.json", "w"))
docs.build(lib + "/own")
os.makedirs(lib + "/plain/assets")
open(lib + "/plain/secret-name.txt", "w").close()


def start(root, library):
    s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), SV.make_handler(root, library=library, quiet=True))
    threading.Thread(target=s.serve_forever, daemon=True).start()
    return s


def get(s, path, method="GET"):
    c = http.client.HTTPConnection("127.0.0.1", s.server_address[1], timeout=10)
    c.request(method, path)
    r = c.getresponse()
    return r.status, r.getheader("Location"), r.read()


s = start(lib, True)
for name, page in (("dk", "deck.html"), ("dc", "doc.html"), ("sh", "sheet.html")):
    r = get(s, f"/{name}/")
    check(f"/{name}/ opens {page}", r[:2] == (302, page), r[:2])
    check(f"/{name}/{page} is the page", get(s, f"/{name}/{page}")[0] == 200)
r = get(s, "/dk")
check("without the slash it is sent to the folder first", r[0] == 301 and r[1].endswith("/dk/"), r[:2])
check("the rest of the address is kept", get(s, "/dk/?mode=edit")[1] == "deck.html?mode=edit")
check("HEAD answers the same", get(s, "/dk/", "HEAD")[:2] == (302, "deck.html"))
check("a page with its own file name opens too", get(s, "/own/")[:2] == (302, "my%20memo.html"), get(s, "/own/")[:2])
check("an output outside the folder is not followed", get(s, "/bad/")[0] == 404, get(s, "/bad/")[:2])
for p in ("/plain/", "/plain/assets/", "/dk/assets/"):
    r = get(s, p)
    check(f"{p} lists nothing", r[0] in (301, 404) and b"secret-name" not in r[2] and b"Directory listing" not in r[2], r[:2])
check("the library still opens", get(s, "/")[0] == 200)
one = start(lib + "/dk", False)
check("serving one deck: / opens it", get(one, "/")[0] in (200, 302) and b"Directory listing" not in get(one, "/")[2])
s.shutdown()
one.shutdown()
shutil.rmtree(lib)
print(f"{ok} passed")
