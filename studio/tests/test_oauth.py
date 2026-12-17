"""End-to-end test of agent sign-in (OAuth + PKCE) on a hosted studio, with a fake Cloudflare Access. Needs the openssl command.
Run:  python3 -m studio.tests.test_oauth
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

PORT, JPORT = 8799, 8800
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

import hashlib
from urllib.parse import parse_qs, urlencode, urlsplit

ws = tmp + "/ws"
PUB = "https://studio.test"
env = {**os.environ, "STUDIO_CF_JWKS_URL": f"http://127.0.0.1:{JPORT}/", "STUDIO_CF_ISSUER": ISS, "STUDIO_PUBLIC_URL": PUB}
run = lambda *a: subprocess.run([sys.executable, "-m", "studio", *a], capture_output=True, text=True, env=env, cwd=os.getcwd())
os.makedirs(ws)
run("init", ws)
for who, role in (("admin@example.com", "admin"), ("ed@example.com", "editor"), ("vw@example.com", "viewer")):
    assert run("user", "add", who, "--role", role, "--workspace", ws).returncode == 0
srv = subprocess.Popen([sys.executable, "-m", "studio", "host", "--workspace", ws, "--cf-team", "team", "--cf-aud", AUD, "--port", str(PORT)], env=env, cwd=os.getcwd(), stderr=subprocess.PIPE)
time.sleep(2)
_n = [0]


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


opener = urllib.request.build_opener(NoRedirect)


def req(path, method="GET", body=None, headers=None, ip=None):
    _n[0] += 1
    r = urllib.request.Request(f"http://127.0.0.1:{PORT}{path}", body, {"CF-Connecting-IP": ip or f"10.1.0.{_n[0]}", **(headers or {})}, method=method)
    try:
        with opener.open(r) as x:
            return x.status, x.read(), dict(x.headers)
    except urllib.error.HTTPError as e:
        return e.code, e.read(), dict(e.headers)


P = lambda email: {"Cf-Access-Jwt-Assertion": jwt({"email": email})}
J_ = {"Content-Type": "application/json"}
ok = lambda name, cond: print(("PASS " if cond else "FAIL ") + name) or (cond or (print(srv.stderr.read1(2000) if hasattr(srv.stderr, "read1") else "") or sys.exit(1)))
b64u = lambda b: base64.urlsafe_b64encode(b).rstrip(b"=").decode()
CB = "http://localhost:9911/callback"


def connect(email="admin@example.com", name="Claude Code", redirect=CB, verifier=None):
    """The whole dance a client does. Returns (tokens, verifier, client_id)."""
    s, b, _ = req("/oauth/register", "POST", json.dumps({"client_name": name, "redirect_uris": [redirect]}).encode(), J_)
    cid = json.loads(b)["client_id"]
    v = verifier or b64u(os.urandom(40))
    ch = b64u(hashlib.sha256(v.encode()).digest())
    q = urlencode({"response_type": "code", "client_id": cid, "redirect_uri": redirect, "code_challenge": ch, "code_challenge_method": "S256", "state": "xyz"})
    s, page, _ = req("/oauth/authorize?" + q, headers=P(email))
    rid = page.decode().split('name="rid" value="')[1].split('"')[0]
    s, _, h = req("/oauth/authorize", "POST", urlencode({"rid": rid, "decision": "approve"}).encode(), {**P(email), "Content-Type": "application/x-www-form-urlencoded"})
    loc = urlsplit(h["Location"])
    qs = parse_qs(loc.query)
    return s, qs, v, cid


def exchange(cid, code, v, redirect=CB):
    s, b, _ = req("/oauth/token", "POST", urlencode({"grant_type": "authorization_code", "code": code, "code_verifier": v, "client_id": cid, "redirect_uri": redirect}).encode(), {"Content-Type": "application/x-www-form-urlencoded"})
    return s, json.loads(b)


def rpc(tok, method, params=None):
    s, b, h = req("/mcp", "POST", json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params or {}}).encode(), {**J_, **({"Authorization": "Bearer " + tok} if tok else {})})
    return s, (json.loads(b) if b else None), h


try:
    s, b, h = req("/mcp", "POST", b'{"jsonrpc":"2.0","id":1,"method":"tools/list"}', J_)
    ok("MCP with no credentials -> 401 that says where to sign in", s == 401 and "resource_metadata" in h.get("WWW-Authenticate", "") and PUB in h["WWW-Authenticate"])
    s, b, _ = req("/.well-known/oauth-protected-resource")
    ok("protected-resource metadata is public", s == 200 and json.loads(b)["authorization_servers"] == [PUB] and json.loads(b)["resource"] == PUB + "/mcp")
    s, b, _ = req("/.well-known/oauth-authorization-server")
    m = json.loads(b)
    ok("server metadata names PKCE S256 and public clients", s == 200 and m["code_challenge_methods_supported"] == ["S256"] and m["token_endpoint_auth_methods_supported"] == ["none"] and m["token_endpoint"] == PUB + "/oauth/token")
    ok("bad redirect URIs are refused at registration", all(req("/oauth/register", "POST", json.dumps({"redirect_uris": [u]}).encode(), J_)[0] == 400 for u in ("javascript:alert(1)", "http://evil.example/cb", "file:///etc/passwd", "data:text/html,x")))
    ok("app schemes and loopback are fine", all(req("/oauth/register", "POST", json.dumps({"redirect_uris": [u]}).encode(), J_)[0] == 201 for u in ("cursor://cb", "http://127.0.0.1:5000/cb", "https://app.example/cb")))

    # the consent page sits behind Access: no login, no page
    s, b, _ = req("/oauth/authorize?client_id=x")
    ok("consent page needs the Access login", s == 401)
    s, b, _ = req("/oauth/register", "POST", json.dumps({"client_name": "Claude <b>Code</b>", "redirect_uris": [CB]}).encode(), J_)
    cid0 = json.loads(b)["client_id"]
    ch0 = b64u(hashlib.sha256(b"v" * 50).digest())
    qq = lambda **kw: urlencode({"response_type": "code", "client_id": cid0, "redirect_uri": CB, "code_challenge": ch0, "code_challenge_method": "S256", **kw})
    s, page, h = req("/oauth/authorize?" + qq(), headers=P("admin@example.com"))
    ok("consent page names the agent, the person and the role, and cannot be framed", s == 200 and b"admin@example.com" in page and b"<b>admin</b>" in page and b"Claude" in page and b"<b>Code</b>" not in page and h.get("X-Frame-Options") == "DENY")
    s, page, _ = req("/oauth/authorize?" + qq().replace("redirect_uri=http%3A%2F%2Flocalhost%3A9911%2Fcallback", "redirect_uri=http%3A%2F%2Flocalhost%3A1%2Fx"), headers=P("admin@example.com"))
    ok("an unregistered redirect gets an error page, never a redirect", s == 400 and b"Redirect not allowed" in page)
    s, page, _ = req("/oauth/authorize?" + qq(code_challenge="short"), headers=P("admin@example.com"))
    ok("a request without a proper PKCE challenge is refused", s == 400)
    s, page, _ = req("/oauth/authorize?" + qq(), headers=P("stranger@example.com"))
    ok("someone not on the access list cannot start a connection", s == 403)
    s, page, _ = req("/oauth/authorize?" + qq(), headers={"Cf-Access-Jwt-Assertion": jwt({"email": None, "common_name": "svc"})})
    ok("an agent (service token) cannot approve a connection", s == 403)

    # the full dance, as the admin
    s, qs, v, cid = connect("admin@example.com", "Claude Code")
    ok("approving redirects back with a code, the state and the issuer", s == 302 and "code" in qs and qs["state"] == ["xyz"] and qs["iss"] == [PUB])
    code = qs["code"][0]
    s, bad = exchange(cid, code, b64u(os.urandom(40)))
    ok("the wrong PKCE verifier is refused", s == 400 and bad["error"] == "invalid_grant")
    ok("a code that failed once is spent", exchange(cid, code, v)[0] == 400)
    s, qs, v, cid = connect("admin@example.com", "Claude Code")
    code = qs["code"][0]
    s, t = exchange(cid, code, v, redirect="http://localhost:9911/other")
    ok("a different redirect_uri at the token step is refused", s == 400)
    s, qs, v, cid = connect("admin@example.com", "Claude Code")
    s, t = exchange(cid, qs["code"][0], v)
    cid_admin = cid
    ok("code + verifier gives access and refresh tokens", s == 200 and t["access_token"].startswith("stuo_") and t["refresh_token"].startswith("stur_") and t["expires_in"] == 3600)
    ok("a used code cannot be replayed", exchange(cid, qs["code"][0], v)[0] == 400)
    ok("tokens are stored only as hashes", t["access_token"] not in open(ws + "/.studio/oauth.json").read() and t["refresh_token"] not in open(ws + "/.studio/oauth.json").read()
       and oct(os.stat(ws + "/.studio/oauth.json").st_mode & 0o777) == "0o600")

    s, r, _ = rpc(t["access_token"], "tools/list")
    ok("the access token alone (no Access login, no studio token) opens MCP", s == 200 and len(r["result"]["tools"]) > 20)
    s, r, _ = rpc(t["access_token"], "tools/call", {"name": "create_doc", "arguments": {"name": "viaoauth", "title": "Made by an agent", "template": "memo"}})
    ok("an admin's agent can write", s == 200 and not r["result"].get("isError") and os.path.isfile(ws + "/decks/viaoauth/doc.json"))
    hist = [json.loads(x) for x in open(ws + "/decks/viaoauth/.history/log.jsonl")]
    ok("history shows an agent, named after the client and the person", hist[0]["via"] == "agent" and hist[0]["actor"] == "Claude Code for admin")
    ok("a made-up stuo_ token is refused", rpc("stuo_" + "a" * 43, "tools/list")[0] == 401)

    # roles follow the person
    s, qs, v, cid = connect("vw@example.com", "Hermes")
    s, tv = exchange(cid, qs["code"][0], v)
    s, r, _ = rpc(tv["access_token"], "tools/call", {"name": "create_doc", "arguments": {"name": "nope", "title": "x"}})
    ok("a viewer's agent is read-only", "read-only" in json.dumps(r) and not os.path.exists(ws + "/decks/nope"))
    ok("a viewer's agent can still read", rpc(tv["access_token"], "tools/call", {"name": "list_docs", "arguments": {}})[0] == 200)
    assert run("user", "remove", "vw@example.com", "--workspace", ws).returncode == 0
    ok("removing the person cuts their agent off at once", rpc(tv["access_token"], "tools/list")[0] == 401)

    # refresh rotation and theft detection
    form = lambda d: (urlencode(d).encode(), {"Content-Type": "application/x-www-form-urlencoded"})
    refresh = lambda rt, c=cid_admin: (lambda r: (r[0], json.loads(r[1])))(req("/oauth/token", "POST", *form({"grant_type": "refresh_token", "refresh_token": rt, "client_id": c})))
    s, t2 = refresh(t["refresh_token"])
    ok("a refresh token gives a new pair", s == 200 and t2["access_token"] != t["access_token"] and t2["refresh_token"] != t["refresh_token"] and rpc(t2["access_token"], "tools/list")[0] == 200)
    ok("a refresh token only works for its own client", refresh(t2["refresh_token"], "stuc_other")[0] == 400)
    s, again = refresh(t["refresh_token"])
    ok("reusing an old refresh token is refused", s == 400)
    ok("...and ends the whole connection, new tokens included", rpc(t2["access_token"], "tools/list")[0] == 401 and refresh(t2["refresh_token"])[0] == 400)

    # an admin can see and disconnect connections
    s, qs, v, cid = connect("ed@example.com", "Cursor")
    s, te = exchange(cid, qs["code"][0], v)
    ok("only admins see connections", req("/api/connections", headers=P("ed@example.com"))[0] == 403)
    conns = json.loads(req("/api/connections", headers=P("admin@example.com"))[1])["connections"]
    mine = next(c for c in conns if c["client"] == "Cursor")
    ok("the admin sees who connected and as whom", mine["email"] == "ed@example.com")
    ok("an editor cannot disconnect it", req("/api/connections", "POST", json.dumps({"revoke": mine["id"]}).encode(), {**P("ed@example.com"), **J_})[0] == 403)
    ok("the admin disconnects it", req("/api/connections", "POST", json.dumps({"revoke": mine["id"]}).encode(), {**P("admin@example.com"), **J_})[0] == 200 and rpc(te["access_token"], "tools/list")[0] == 401)
    log = open(ws + "/.studio/audit.log").read()
    ok("connect, approve and revoke are audited", "oauth-connect" in log and "oauth-approve" in log and "oauth-revoke" in log)

    # code-and-link sign-in for agents with no browser (RFC 8628)
    FORM = {"Content-Type": "application/x-www-form-urlencoded"}
    s, b, _ = req("/oauth/register", "POST", json.dumps({"client_name": "Hermes", "redirect_uris": ["http://localhost:1/cb"]}).encode(), J_)
    dcid = json.loads(b)["client_id"]
    ok("server metadata advertises the device endpoint", json.loads(req("/.well-known/oauth-authorization-server")[1])["device_authorization_endpoint"] == PUB + "/oauth/device_authorization")
    ok("an unknown client cannot ask for a code", req("/oauth/device_authorization", "POST", urlencode({"client_id": "stuc_nope"}).encode(), FORM)[0] == 400)
    s, b, _ = req("/oauth/device_authorization", "POST", urlencode({"client_id": dcid}).encode(), FORM)
    dv = json.loads(b)
    ok("the agent gets a code, a link and a poll interval", s == 200 and len(dv["user_code"]) == 9 and dv["verification_uri"] == PUB + "/oauth/device" and dv["interval"] == 5 and dv["user_code"] in dv["verification_uri_complete"])
    poll = lambda dev=dv, c=dcid: (lambda r: (r[0], json.loads(r[1])))(req("/oauth/token", "POST", urlencode({"grant_type": "urn:ietf:params:oauth:grant-type:device_code", "device_code": dev["device_code"], "client_id": c}).encode(), FORM))
    s, r = poll()
    ok("before approval the agent is told to keep waiting", s == 400 and r["error"] == "authorization_pending")
    s, r = poll()
    ok("polling too fast is told to slow down", r["error"] == "slow_down" and r["interval"] > 5)
    ok("the code page needs the Access login", req("/oauth/device")[0] == 401)
    ok("an agent cannot open the code page as a person", req("/oauth/device", headers={"Cf-Access-Jwt-Assertion": jwt({"email": None, "common_name": "svc"})})[0] == 403)
    s, page, _ = req("/oauth/device?user_code=" + dv["user_code"], headers=P("admin@example.com"))
    ok("the page shows the client, the person, the role and the code", s == 200 and b"Hermes" in page and b"admin@example.com" in page and dv["user_code"].encode() in page)
    ok("a wrong code is refused", req("/oauth/device?user_code=BBBB-BBBB", headers=P("admin@example.com"))[0] == 400)
    ok("approving needs the Access login", req("/oauth/device", "POST", urlencode({"user_code": dv["user_code"], "decision": "approve"}).encode(), FORM)[0] == 401)
    ok("approving from another site is refused", req("/oauth/device", "POST", urlencode({"user_code": dv["user_code"], "decision": "approve"}).encode(), {**FORM, **P("admin@example.com"), "Origin": "https://evil.example"})[0] == 403)
    s, page, _ = req("/oauth/device", "POST", urlencode({"user_code": dv["user_code"].lower(), "decision": "approve"}).encode(), {**FORM, **P("admin@example.com")})
    ok("the person approves", s == 200 and b"Connected" in page)
    time.sleep(11)  # the slow_down above raised the interval to 10 seconds
    s, r = poll()
    ok("the agent then receives its tokens", s == 200 and r["access_token"].startswith("stuo_") and r["refresh_token"].startswith("stur_"))
    ok("the tokens work on MCP as the approver", rpc(r["access_token"], "tools/list")[0] == 200)
    ok("a device code cannot be used twice", poll()[0] == 400)
    s, b, _ = req("/oauth/device_authorization", "POST", urlencode({"client_id": dcid}).encode(), FORM)
    dv2 = json.loads(b)
    req("/oauth/device", "POST", urlencode({"user_code": dv2["user_code"], "decision": "deny"}).encode(), {**FORM, **P("admin@example.com")})
    time.sleep(6)
    s, r = poll(dv2)
    ok("a denied request ends with access_denied", r["error"] == "access_denied")
    s, b, _ = req("/oauth/device_authorization", "POST", urlencode({"client_id": dcid}).encode(), FORM)
    dv3 = json.loads(b)
    time.sleep(6)
    ok("a device code is tied to its client", poll(dv3, "stuc_other")[1]["error"] == "invalid_grant")
    log = open(ws + "/.studio/audit.log").read()
    ok("device approvals are audited", "oauth-device-approve" in log and "oauth-device-deny" in log and "device code" in log)

    # the template page's API, with roles
    assert run("user", "add", "cm@example.com", "--role", "commenter", "--workspace", ws).returncode == 0
    assert run("user", "add", "vw2@example.com", "--role", "viewer", "--workspace", ws).returncode == 0
    jp = lambda d: json.dumps(d).encode()
    s, b, _ = req("/api/template/memo", headers=P("vw2@example.com"))
    tj = json.loads(b)
    ok("a viewer can read a template but not change or comment", s == 200 and tj["template"]["instructions"] and tj["can"] == {"edit": False, "comment": False}
       and req("/api/template/memo", "POST", jp({"update": {"instructions": "x"}}), {**P("vw2@example.com"), **J_})[0] == 403
       and req("/api/template/memo", "POST", jp({"comment": {"text": "hi"}}), {**P("vw2@example.com"), **J_})[0] == 403)
    ok("a commenter can comment but not edit", json.loads(req("/api/template/memo", headers=P("cm@example.com"))[1])["can"] == {"edit": False, "comment": True}
       and req("/api/template/memo", "POST", jp({"update": {"instructions": "x"}}), {**P("cm@example.com"), **J_})[0] == 403)
    s, b, _ = req("/api/template/memo", "POST", jp({"comment": {"text": "Add a risks section", "type": "Add something", "target": {"kind": "instructions"}}}), {**P("cm@example.com"), **J_})
    cj = json.loads(b)
    ok("the comment is saved with its author and target", s == 200 and cj["comments"][0]["author"] == "cm@example.com" and cj["comments"][0]["target"]["kind"] == "instructions")
    s, b, _ = req("/api/template/memo", "POST", jp({"update": {"label": "Board memo", "instructions": "Ask for the reader. One page."}}), {**P("ed@example.com"), **J_})
    uj = json.loads(b)
    ok("an editor can edit a built-in template", s == 200 and uj["template"]["label"] == "Board memo" and uj["history"][0]["action"] == "edit" and uj["history"][0]["actor"] == "ed@example.com")
    ok("the library lists the edited template with its open comment", next(t for t in json.loads(req("/api/library", headers=P("ed@example.com"))[1])["templates"] if t["name"] == "memo")["open_comments"] == 1)
    s, b, _ = req("/api/template/memo", "POST", jp({"comment_status": {"id": cj["comments"][0]["id"], "status": "done"}}), {**P("cm@example.com"), **J_})
    ok("a commenter can mark a comment done", s == 200 and json.loads(b)["comments"][0]["status"] == "done")
    base_id = next(e["id"] for e in uj["history"] if e["action"] == "baseline")
    ok("a commenter cannot restore", req("/api/template/memo", "POST", jp({"restore": base_id}), {**P("cm@example.com"), **J_})[0] == 403)
    s, b, _ = req("/api/template/memo", "POST", jp({"restore": base_id}), {**P("ed@example.com"), **J_})
    ok("an editor can restore the original", s == 200 and json.loads(b)["template"]["label"] != "Board memo")
    ok("an editor can reset the built-in", req("/api/template/memo", "POST", jp({"reset": True}), {**P("ed@example.com"), **J_})[0] == 200)
    ok("an unknown template is a 404", req("/api/template/nope", headers=P("ed@example.com"))[0] == 404)
    log = open(ws + "/.studio/audit.log").read()
    ok("template changes are audited", "template-update" in log and "template-comment" in log and "template-restore" in log)

    # sheets in the hosted library, with roles
    from studio import sheet as _SH
    _SH.scaffold("budget", "Budget", ws + "/decks")
    s, b, _ = req("/api/library", headers=P("vw2@example.com"))
    lib = json.loads(b)
    sh_item = next((i for i in lib["items"] if i["id"] == "budget"), None)
    ok("the hosted library lists a sheet for a viewer", s == 200 and sh_item and sh_item["kind"] == "sheet" and sh_item["open"] == "budget/sheet.html")
    ok("a viewer can open the sheet page and read its comments file", req("/budget/sheet.html", headers=P("vw2@example.com"))[0] == 200 and req("/budget/comments.json", headers=P("vw2@example.com"))[0] == 200)
    s, b, _ = req("/api/history/budget", headers=P("vw2@example.com"))
    ok("a sheet's history is readable, but a viewer cannot restore", s == 200 and json.loads(b)["can_restore"] is False and req("/budget/restore", "POST", jp({"id": "x"}), {**P("vw2@example.com"), **J_})[0] == 403)
    ok("slide and block operations refuse a sheet", json.loads(req("/budget/apply-ops", "POST", jp({"ops": []}), {**P("ed@example.com"), **J_})[1]).get("error", "").startswith("a sheet is changed with set_cells"))
    s, b, _ = req("/api/new", "POST", jp({"template": "sheet-blank", "title": "Team tracker"}), {**P("ed@example.com"), **J_})
    nj = json.loads(b)
    ok("an editor can create a sheet from the New dialog", s == 200 and nj["open"] == "team-tracker/sheet.html" and os.path.isfile(ws + "/decks/team-tracker/sheet.json"))
    ok("a viewer cannot", req("/api/new", "POST", jp({"template": "sheet-blank", "title": "Nope"}), {**P("vw2@example.com"), **J_})[0] == 403)
    sop = lambda who, ops: req("/budget/sheet-ops", "POST", jp({"ops": ops}), {**P(who), **J_})
    ok("a viewer reads the sheet's data and exports xlsx but cannot edit", req("/budget/sheet-view.json", headers=P("vw2@example.com"))[0] == 200 and req("/budget/export.xlsx", headers=P("vw2@example.com"))[0] == 200
       and sop("vw2@example.com", [{"op": "cells", "tab": "Sheet1", "cells": {"A1": "x"}}])[0] == 403)
    s, b, h_ = req("/budget/export.md", headers=P("vw2@example.com"))
    ok("a viewer can export a sheet as Markdown, as a download", s == 200 and b.startswith(b"# ") and "attachment" in str(h_).lower() and "budget.md" in str(h_))
    ok("a viewer can export a self-contained web page", req("/budget/export.html", headers=P("vw2@example.com"))[0] == 200 and b"STUDIO_STATIC" in req("/budget/export.html", headers=P("vw2@example.com"))[1])
    ok("an unsupported format is a 400 with a reason", req("/budget/export.docx", headers=P("vw2@example.com"))[0] == 400)
    ok("someone without access cannot export", req("/budget/export.md")[0] in (401, 302, 403))
    s, b, _ = sop("ed@example.com", [{"op": "cells", "tab": "Sheet1", "cells": {"A20": 5, "A21": "=A20*2"}}])
    jj = json.loads(b)
    ok("an editor edits cells and gets the recalculated values back", s == 200 and jj["changes"]["Sheet1"]["A21"]["t"] == "10")
    hj = json.loads(req("/api/history/budget", headers=P("ed@example.com"))[1])
    ok("the edit is in the sheet's history under the editor", "ed@example.com" in json.dumps(hj) and "Edited cells" in json.dumps(hj))
    ok("a bad formula is refused with a message and nothing changes", (lambda r: r[0] == 400 and "error" in json.loads(r[1]))(sop("ed@example.com", [{"op": "cells", "tab": "Sheet1", "cells": {"A22": "=SUM("}}])))

    # the old way still works
    tok = run("token", "add", "legacy", "--scope", "write", "--workspace", ws).stdout.split()
    TW = next(x for x in tok if x.startswith("stu_"))
    SV = {"Cf-Access-Jwt-Assertion": jwt({"email": None, "common_name": "svc"})}
    rpc_legacy = lambda tok: (lambda r: (r[0], r[1]))(req("/mcp", "POST", b'{"jsonrpc":"2.0","id":1,"method":"tools/list"}', {**J_, **SV, "Authorization": "Bearer " + tok}))
    s, b, _ = req("/mcp", "POST", b'{"jsonrpc":"2.0","id":1,"method":"tools/list"}', {**J_, **SV, "Authorization": "Bearer " + TW})
    ok("pasted studio token + Cloudflare service token still works", s == 200)
    s, b, _ = req("/api/connections", headers=P("admin@example.com"))
    tk = {t["name"]: t for t in json.loads(b)["tokens"]}
    ok("pasted tokens are listed with when they were last used", s == 200 and "legacy" in tk and tk["legacy"]["scope"] == "write" and tk["legacy"]["last_used"] and "sha256" not in json.dumps(tk))
    ok("an editor cannot revoke a token from the panel", req("/api/connections", "POST", json.dumps({"revoke_token": "legacy"}).encode(), {**P("ed@example.com"), **J_})[0] == 403)
    ok("an admin can revoke a pasted token from the panel", req("/api/connections", "POST", json.dumps({"revoke_token": "legacy"}).encode(), {**P("admin@example.com"), **J_})[0] == 200
       and rpc_legacy(TW)[0] == 401)
    ok("the web UI still needs the Access login", req("/")[0] == 401 and req("/", headers={"Authorization": "Bearer " + TW})[0] == 401)
finally:
    srv.terminate()
print("all passed")
