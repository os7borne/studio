"""End-to-end test of `studio host` with a fake Cloudflare Access (own RSA key, own JWKS server). Needs the openssl command.
Run:  python3 -m studio.tests.test_host
"""
import base64
import http.server
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request

PORT, JPORT = 8797, 8798
AUD, ISS = "aud-123", "https://team.example.cloudflareaccess.com"
tmp = tempfile.mkdtemp()
b64 = lambda b: base64.urlsafe_b64encode(b).rstrip(b"=").decode()
sh = lambda *a, **k: subprocess.run(a, check=True, capture_output=True, **k).stdout

sh("openssl", "genrsa", "-out", tmp + "/k.pem", "2048")
mod = sh("openssl", "rsa", "-in", tmp + "/k.pem", "-noout", "-modulus").decode().split("=")[1].strip()
JWKS = {"keys": [{"kty": "RSA", "kid": "k1", "alg": "RS256", "n": b64(bytes.fromhex(mod)), "e": b64((65537).to_bytes(3, "big"))}]}


def jwt(claims=None, tamper=False):
    c = {"aud": [AUD], "iss": ISS, "exp": int(time.time()) + 600, "email": "admin@example.com"}
    c.update(claims or {})
    for k in [k for k, v in c.items() if v is None]:
        del c[k]
    h, p = b64(json.dumps({"alg": "RS256", "kid": "k1"}).encode()), b64(json.dumps(c).encode())
    sig = sh("openssl", "dgst", "-sha256", "-sign", tmp + "/k.pem", input=(h + "." + p).encode())
    if tamper:
        p = b64(json.dumps({**c, "email": "attacker@example.com"}).encode())
    return f"{h}.{p}.{b64(sig)}"


class J(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        b = json.dumps(JWKS).encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def log_message(self, *a):
        pass


threading.Thread(target=http.server.ThreadingHTTPServer(("127.0.0.1", JPORT), J).serve_forever, daemon=True).start()
ws = tmp + "/ws"
env = {**os.environ, "STUDIO_CF_JWKS_URL": f"http://127.0.0.1:{JPORT}/", "STUDIO_CF_ISSUER": ISS}
run = lambda *a: subprocess.run([sys.executable, "-m", "studio", *a], capture_output=True, text=True, env=env, cwd=os.getcwd())
os.makedirs(ws)
run("init", ws)
# refuses to start without Access settings / tokens
r = run("host", "--workspace", ws)
assert r.returncode == 1 and "Cloudflare Access is not set up" in r.stderr, r.stderr
tw = run("token", "add", "writer", "--scope", "write", "--workspace", ws).stdout.split()
TW = next(x for x in tw if x.startswith("stu_"))
TR = next(x for x in run("token", "add", "reader", "--scope", "read", "--workspace", ws).stdout.split() if x.startswith("stu_"))
for who, role in (("admin@example.com", "admin"), ("ed@example.com", "editor"), ("cm@example.com", "commenter"), ("vw@example.com", "viewer")):
    assert run("user", "add", who, "--role", role, "--workspace", ws).returncode == 0
assert run("user", "add", "scoped@example.com", "--role", "editor", "--decks", "t1=none", "--workspace", ws).returncode == 0
assert oct(os.stat(ws + "/.studio/tokens.json").st_mode & 0o777) == "0o600"
assert TW not in open(ws + "/.studio/tokens.json").read(), "token stored in clear"
srv = subprocess.Popen([sys.executable, "-m", "studio", "host", "--workspace", ws, "--cf-team", "team", "--cf-aud", AUD, "--port", str(PORT)], env=env, cwd=os.getcwd(), stderr=subprocess.DEVNULL)
time.sleep(2)


_n = [0]


def req(path, method="GET", body=None, headers=None, ip=None):
    _n[0] += 1  # each case comes from its own address, so the failure throttle only trips where the test means it to
    r = urllib.request.Request(f"http://127.0.0.1:{PORT}{path}", body, {"CF-Connecting-IP": ip or f"10.0.0.{_n[0]}", **(headers or {})}, method=method)
    try:
        with urllib.request.urlopen(r) as x:
            return x.status, x.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


def rpc(method, params=None, headers=None):
    h = {"Content-Type": "application/json", **(headers or {})}
    s, b = req("/mcp", "POST", json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params or {}}).encode(), h)
    return s, (json.loads(b) if b else None)


ok = lambda name, cond: print(("PASS " if cond else "FAIL ") + name) or (cond or sys.exit(1))
try:
    H = {"Cf-Access-Jwt-Assertion": jwt()}  # admin@example.com, an admin
    ok("health is open", req("/health")[0] == 200)
    ok("no Access login -> 401", req("/")[0] == 401)
    ok("library page with Access login", req("/", headers=H)[0] == 200)
    ok("expired JWT -> 401", req("/", headers={"Cf-Access-Jwt-Assertion": jwt({"exp": int(time.time()) - 3600})})[0] == 401)
    ok("wrong audience -> 401", req("/", headers={"Cf-Access-Jwt-Assertion": jwt({"aud": ["other"]})})[0] == 401)
    ok("wrong issuer -> 401", req("/", headers={"Cf-Access-Jwt-Assertion": jwt({"iss": "https://evil.example"})})[0] == 401)
    ok("tampered JWT -> 401", req("/", headers={"Cf-Access-Jwt-Assertion": jwt(tamper=True)})[0] == 401)
    ok("alg none refused", req("/", headers={"Cf-Access-Jwt-Assertion": b64(b'{"alg":"none"}') + "." + b64(b'{"aud":["aud-123"],"iss":"' + ISS.encode() + b'","exp":9999999999}') + "."})[0] == 401)
    ok("person can save edits", req("/gallery/edits.json", "PUT", b"{}", H)[0] == 204)
    ok("cross-site save refused", req("/gallery/edits.json", "PUT", b"{}", {**H, "Origin": "https://evil.example"})[0] == 403)
    ok("sec-fetch-site cross-site refused", req("/gallery/edits.json", "PUT", b"{}", {**H, "Sec-Fetch-Site": "cross-site"})[0] == 403)
    SV = {"Cf-Access-Jwt-Assertion": jwt({"email": None, "common_name": "agent-client-id"})}
    ok("service token alone cannot write the web", req("/gallery/edits.json", "PUT", b"{}", SV)[0] == 403)
    ok("service token alone can read", req("/api/library", headers=SV)[0] == 200)
    ok("MCP without bearer -> 401", rpc("tools/list", headers=SV)[0] == 401)
    ok("MCP wrong bearer -> 401", rpc("tools/list", headers={**SV, "Authorization": "Bearer stu_wrong"})[0] == 401)
    ok("MCP bearer without Access -> 401", rpc("tools/list", headers={"Authorization": "Bearer " + TW})[0] == 401)
    s, r = rpc("tools/list", headers={**SV, "Authorization": "Bearer " + TW})
    ok("MCP write token lists tools", s == 200 and len(r["result"]["tools"]) >= 19)
    s, r = rpc("tools/call", {"name": "create_deck", "arguments": {"name": "t1", "title": "T1"}}, {**SV, "Authorization": "Bearer " + TW})
    ok("write token creates a deck", not r["result"].get("isError") and os.path.isdir(ws + "/decks/t1"))
    s, r = rpc("tools/call", {"name": "create_deck", "arguments": {"name": "t2", "title": "T2"}}, {**SV, "Authorization": "Bearer " + TR})
    ok("read token cannot write", r["result"].get("isError") and not os.path.exists(ws + "/decks/t2"))
    s, r = rpc("tools/call", {"name": "list_decks", "arguments": {}}, {**SV, "Authorization": "Bearer " + TR})
    ok("read token can read", s == 200 and not r["result"].get("isError"))
    s, b = req("/t1/apply-ops", "POST", json.dumps({"ops": []}).encode(), {"Authorization": "Bearer " + TR, **SV})
    ok("read token cannot change slides on the web", s == 403)
    # ---- people, roles, history
    P = lambda email: {"Cf-Access-Jwt-Assertion": jwt({"email": email})}
    gal = json.load(open(ws + "/decks/gallery/deck.json"))
    first = gal["slides"][0]["id"]
    s, b = req("/", headers=P("stranger@example.com"))
    ok("signed in but not listed -> 403", s == 403 and b"not been given access" in b)
    ok("viewer can open a deck", req("/gallery/deck.html", headers=P("vw@example.com"))[0] == 200)
    ok("viewer cannot comment", req("/gallery/comments.json", "PUT", b"[]", P("vw@example.com"))[0] == 403)
    ok("viewer cannot edit", req("/gallery/edits.json", "PUT", b"{}", P("vw@example.com"))[0] == 403)
    ok("commenter can comment", req("/gallery/comments.json", "PUT", b"[]", P("cm@example.com"))[0] == 204)
    ok("commenter cannot edit text", req("/gallery/edits.json", "PUT", b"{}", P("cm@example.com"))[0] == 403)
    ok("commenter cannot change slides", req("/gallery/apply-ops", "POST", json.dumps({"ops": [{"op": "dup", "id": first}]}).encode(), P("cm@example.com"))[0] == 403)
    s, b = req("/api/history/gallery", headers=P("vw@example.com"))
    h0 = json.loads(b)
    ok("history starts with a baseline", s == 200 and h0["entries"][-1]["action"] == "baseline" and not h0["can_restore"])
    base_id = h0["entries"][-1]["id"]
    s, b = req("/gallery/apply-ops", "POST", json.dumps({"ops": [{"op": "dup", "id": first}]}).encode(), P("ed@example.com"))
    ok("editor can change slides", s == 200 and len(json.load(open(ws + "/decks/gallery/deck.json"))["slides"]) == len(gal["slides"]) + 1)
    h1 = json.loads(req("/api/history/gallery", headers=P("ed@example.com"))[1])
    ok("history names who and how", h1["entries"][0]["actor"] == "ed@example.com" and h1["entries"][0]["via"] == "person" and h1["entries"][0]["action"] == "slides" and h1["can_restore"])
    ok("viewer cannot restore", req("/gallery/restore", "POST", json.dumps({"id": base_id}).encode(), P("vw@example.com"))[0] == 403)
    s, b = req("/gallery/restore", "POST", json.dumps({"id": base_id}).encode(), P("ed@example.com"))
    ok("editor can restore the first version", s == 200 and json.load(open(ws + "/decks/gallery/deck.json")) == gal)
    h2 = json.loads(req("/api/history/gallery", headers=P("ed@example.com"))[1])["entries"]
    ok("restore is itself recorded and undoable", h2[0]["action"] == "restore" and h2[1]["action"] == "before-restore" and h2[1]["snap"])
    ok("history files are never served", req("/gallery/.history/log.jsonl", headers=P("vw@example.com"))[0] == 404)
    lib = json.loads(req("/api/library", headers=P("vw@example.com"))[1])
    t1 = next(i for i in lib["items"] if i["id"] == "t1")
    ok("library shows an agent created the deck", t1["history"]["created"]["via"] == "agent" and t1["history"]["created"]["actor"].startswith("writer") and lib["me"]["role"] == "viewer")
    libs = json.loads(req("/api/library", headers=P("scoped@example.com"))[1])
    ok("per-deck 'none' hides the deck", all(i["id"] != "t1" for i in libs["items"]) and req("/t1/deck.html", headers=P("scoped@example.com"))[0] == 403)
    r = req("/gallery/", headers=P("vw@example.com"))
    ok("a folder address opens the deck, not a file list", r[0] == 200 and b"Directory listing" not in r[1] and b"DECK" in r[1])
    ok("a hidden deck's folder address is refused", all(req("/t1/", m, headers=P("scoped@example.com"))[0] == 403 for m in ("GET", "HEAD")))
    ok("only admins see the people list", req("/api/users", headers=P("ed@example.com"))[0] == 403 and req("/api/users", headers=P("admin@example.com"))[0] == 200)
    ok("admin can add a person", req("/api/users", "POST", json.dumps({"email": "new@example.com", "role": "viewer"}).encode(), {**P("admin@example.com"), "Content-Type": "application/json"})[0] == 200
       and req("/", headers=P("new@example.com"))[0] == 200)
    ok("editor cannot add a person", req("/api/users", "POST", json.dumps({"email": "x@example.com", "role": "admin"}).encode(), P("ed@example.com"))[0] == 403)
    s, b = req("/api/users", "POST", json.dumps({"remove": "admin@example.com"}).encode(), P("admin@example.com"))
    ok("last admin cannot be removed", s == 400 and b"at least one admin" in b)
    ok("api/me tells the page what this person may do on a deck", json.loads(req("/api/me?deck=gallery", headers=P("cm@example.com"))[1])["role"] == "commenter"
       and json.loads(req("/api/me?deck=gallery", headers=P("scoped@example.com"))[1])["role"] == "editor"
       and req("/api/me?deck=t1", headers=P("scoped@example.com"))[0] == 200 and json.loads(req("/api/me?deck=t1", headers=P("scoped@example.com"))[1])["role"] == "none")
    ok("agent token reads history", req("/api/history/gallery", headers={**SV, "Authorization": "Bearer " + TR})[0] == 200)
    log = [json.loads(x) for x in open(ws + "/.studio/audit.log")]
    ok("audit records saves and tool calls", any(x["action"] == "save" and x["actor"] == "admin@example.com" for x in log) and any(x["action"] == "tool:create_deck" and x["ok"] for x in log) and any(not x["ok"] for x in log))
    for _ in range(12):
        req("/", headers={}, ip="203.0.113.9")
    ok("repeated failures are throttled", req("/", headers={}, ip="203.0.113.9")[0] == 429)
    ok("throttle is per address", req("/", headers=H, ip="203.0.113.10")[0] == 200)
finally:
    srv.terminate()
print("all passed")
