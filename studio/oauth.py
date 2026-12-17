"""Sign-in for agents: OAuth 2.1 (authorization code + PKCE) as the MCP authorization spec describes it.

What the user sees: they add the server by URL, a browser opens, they sign in through Cloudflare Access like any other visit,
click Approve, and the agent holds its own token. No secret is pasted anywhere.

Endpoints (all under STUDIO_PUBLIC_URL):
  /.well-known/oauth-protected-resource      who the resource is and which server issues tokens for it   (public)
  /.well-known/oauth-authorization-server    where to register, authorize and fetch tokens               (public)
  /oauth/register    dynamic client registration (RFC 7591), public clients only                          (public, rate limited)
  /oauth/authorize   the consent page. This one stays behind Cloudflare Access: the person signing in is who the agent acts as.
  /oauth/token       code + PKCE verifier -> access token (1 hour) and refresh token (30 days, rotated)    (public)

An access token makes the agent act as the person who approved it, with that person's role as it is NOW (change or remove them and
the agent changes with them). Tokens are random, stored only as SHA-256 hashes, and a refresh token used twice revokes the whole
connection. Everything is kept in <workspace>/.studio/oauth.json (0600).
"""
import base64
import hashlib
import hmac
import html
import json
import os
import re
import secrets
import threading
import time
from urllib.parse import urlencode, urlparse

ACCESS_TTL, REFRESH_TTL, CODE_TTL = 3600, 30 * 86400, 600
TOKEN_PREFIX, REFRESH_PREFIX = "stuo_", "stur_"
BAD_SCHEMES = {"javascript", "data", "file", "vbscript", "about", "blob", "ftp"}
LOOPBACK = {"localhost", "127.0.0.1", "[::1]", "::1"}
MAX_CLIENTS = 200
DEVICE_TTL, DEVICE_INTERVAL, MAX_DEVICES = 600, 5, 200
DEVICE_GRANT = "urn:ietf:params:oauth:grant-type:device_code"
CODE_ALPHABET = "BCDFGHJKLMNPQRSTVWXZ"  # no vowels or look-alikes, so a code cannot spell a word or be misread


def _h(s):
    return hashlib.sha256(s.encode()).hexdigest()


def _b64url(b):
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def valid_redirect(uri):
    """https anywhere, plain http only to this machine, or an app's own scheme (cursor://, vscode://). Never a script or file."""
    try:
        u = urlparse(uri)
    except ValueError:
        return False
    if not u.scheme or u.fragment or len(uri) > 400:
        return False
    s = u.scheme.lower()
    if s in BAD_SCHEMES:
        return False
    if s == "http":
        return (u.hostname or "").lower() in {x.strip("[]") for x in LOOPBACK}
    if s == "https":
        return bool(u.hostname)
    return bool(re.fullmatch(r"[a-z][a-z0-9+.\-]*", s))


class OAuth:
    def __init__(self, guard, public_url):
        self.g = guard
        self.base = public_url.rstrip("/")
        self.path = os.path.join(guard.dir, "oauth.json")
        self._lock = threading.RLock()
        self._codes, self._reqs, self._reg_hits = {}, {}, {}
        self._devices, self._dev_hits, self._dev_miss = {}, {}, {}

    # ------------------------------------------------------------ storage
    def _load(self):
        try:
            with open(self.path, encoding="utf-8") as f:
                d = json.load(f)
        except (OSError, ValueError):
            d = {}
        for k in ("clients", "grants", "access", "refresh"):
            d.setdefault(k, {})
        return d

    def _save(self, d):
        os.makedirs(self.g.dir, mode=0o700, exist_ok=True)
        fd = os.open(self.path + ".tmp", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(d, f, indent=1)
        os.replace(self.path + ".tmp", self.path)

    def _prune(self, d):
        now = time.time()
        d["access"] = {h: v for h, v in d["access"].items() if v["exp"] > now and v["grant"] in d["grants"]}
        d["refresh"] = {h: v for h, v in d["refresh"].items() if v["exp"] > now and v["grant"] in d["grants"]}
        used = {g["client"] for g in d["grants"].values()}
        d["clients"] = {c: v for c, v in d["clients"].items() if c in used or now - v["created"] < 30 * 86400}

    # ------------------------------------------------------------ discovery
    def protected_resource(self):
        return {"resource": self.base + "/mcp", "authorization_servers": [self.base], "bearer_methods_supported": ["header"],
                "resource_name": "studio"}

    def server_metadata(self):
        return {"issuer": self.base, "authorization_endpoint": self.base + "/oauth/authorize", "token_endpoint": self.base + "/oauth/token",
                "registration_endpoint": self.base + "/oauth/register", "response_types_supported": ["code"],
                "grant_types_supported": ["authorization_code", "refresh_token", DEVICE_GRANT], "device_authorization_endpoint": self.base + "/oauth/device_authorization", "code_challenge_methods_supported": ["S256"],
                "token_endpoint_auth_methods_supported": ["none"], "scopes_supported": ["studio"], "authorization_response_iss_parameter_supported": True}

    def www_authenticate(self):
        return f'Bearer resource_metadata="{self.base}/.well-known/oauth-protected-resource"'

    # ------------------------------------------------------------ registration
    def register(self, body, ip):
        now = time.time()
        with self._lock:
            hits = [t for t in self._reg_hits.get(ip, []) if now - t < 3600]
            if len(hits) >= 10:
                return 429, {"error": "slow_down", "error_description": "too many registrations from this address"}
            self._reg_hits[ip] = hits + [now]
            uris = body.get("redirect_uris")
            if not isinstance(uris, list) or not uris or len(uris) > 5 or not all(isinstance(u, str) and valid_redirect(u) for u in uris):
                return 400, {"error": "invalid_redirect_uri", "error_description": "give 1 to 5 redirect URIs: https, http://localhost, or an app scheme"}
            name = re.sub(r"[\x00-\x1f<>]", "", str(body.get("client_name") or "An MCP client")).strip()[:60] or "An MCP client"
            d = self._load()
            self._prune(d)
            if len(d["clients"]) >= MAX_CLIENTS:
                return 503, {"error": "temporarily_unavailable", "error_description": "too many registered clients; try again later"}
            cid = "stuc_" + secrets.token_urlsafe(18)
            d["clients"][cid] = {"name": name, "redirect_uris": uris, "created": now}
            self._save(d)
        return 201, {"client_id": cid, "client_name": name, "redirect_uris": uris, "grant_types": ["authorization_code", "refresh_token"],
                     "response_types": ["code"], "token_endpoint_auth_method": "none", "client_id_issued_at": int(now)}

    # ------------------------------------------------------------ consent
    def start(self, q, email):
        """Validate an authorization request. Returns ("page", html) or ("error", html)."""
        d = self._load()
        c = d["clients"].get(q.get("client_id", ""))
        if not c:
            return "error", self._page("Unknown application", "This application is not registered with studio. Start the connection again from your agent.")
        if q.get("redirect_uri") not in c["redirect_uris"]:
            return "error", self._page("Redirect not allowed", "That return address was not registered by this application, so nothing was approved.")
        if q.get("response_type") != "code" or q.get("code_challenge_method") != "S256" or not re.fullmatch(r"[A-Za-z0-9_\-]{43,128}", q.get("code_challenge", "")):
            return "error", self._page("Request not supported", "This request does not use PKCE (S256). Update your agent and try again.")
        u = self.g.users.get(email)
        if not u:
            return "error", self._page("No access", f"{html.escape(email)} has not been given access to this studio. Ask the admin to add you.")
        rid = secrets.token_urlsafe(24)
        with self._lock:
            now = time.time()
            self._reqs = {k: v for k, v in self._reqs.items() if v["exp"] > now}
            self._reqs[rid] = {"client": q["client_id"], "redirect_uri": q["redirect_uri"], "challenge": q["code_challenge"], "state": q.get("state", ""), "email": email, "exp": now + CODE_TTL}
        host = urlparse(q["redirect_uri"])
        goes = (host.hostname or host.scheme + "://") if host.scheme in ("http", "https") else host.scheme + "://"
        writes = u["role"] in ("editor", "admin")
        body = (f'<p><b>{html.escape(c["name"])}</b> wants to connect to studio as you.</p>'
                f'<ul><li>It will act as <b>{html.escape(email)}</b>, with your role: <b>{html.escape(u["role"])}</b>.</li>'
                f'<li>{"It can read, comment and change decks and docs you can." if writes else "It can read and, where your role allows, comment."} Every change it makes is recorded in History as an agent.</li>'
                f'<li>You can disconnect it any time from People. After approving you are sent back to <b>{html.escape(goes)}</b>.</li></ul>'
                f'<form method="post" action="/oauth/authorize"><input type="hidden" name="rid" value="{rid}">'
                f'<button name="decision" value="approve" class="go">Approve</button> <button name="decision" value="deny">Deny</button></form>')
        return "page", self._page("Connect an agent to studio", body)

    def decide(self, form, email):
        """Handle the Approve / Deny click. Returns ("redirect", url) or ("error", html)."""
        with self._lock:
            r = self._reqs.pop(form.get("rid", ""), None)
        if not r or r["exp"] < time.time() or not hmac.compare_digest(r["email"], email):
            return "error", self._page("This request expired", "Start the connection again from your agent.")
        sep = "&" if "?" in r["redirect_uri"] else "?"
        extra = {"state": r["state"]} if r["state"] else {}
        if form.get("decision") != "approve":
            return "redirect", r["redirect_uri"] + sep + urlencode({"error": "access_denied", **extra, "iss": self.base})
        code = secrets.token_urlsafe(32)
        with self._lock:
            now = time.time()
            self._codes = {k: v for k, v in self._codes.items() if v["exp"] > now}
            self._codes[_h(code)] = {"client": r["client"], "redirect_uri": r["redirect_uri"], "challenge": r["challenge"], "email": email, "exp": now + CODE_TTL}
        return "redirect", r["redirect_uri"] + sep + urlencode({"code": code, **extra, "iss": self.base})

    @staticmethod
    def _page(title, body):
        return ('<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
                f'<title>{html.escape(title)}</title><style>body{{margin:0;background:#F5F7FA;font:16px/1.5 system-ui,sans-serif;color:#0F2038}}'
                'main{max-width:520px;margin:10vh auto;background:#fff;border:1px solid #DCE2EA;border-radius:14px;padding:28px}'
                'h1{font:600 26px Georgia,serif;margin:0 0 12px;color:#073763}ul{padding-left:20px;display:flex;flex-direction:column;gap:6px}'
                'button{height:44px;padding:0 22px;border-radius:8px;border:1px solid #C5CED9;background:#fff;font:600 15px system-ui,sans-serif;cursor:pointer}'
                'button.go{background:#073763;color:#fff;border-color:#073763}</style></head><body><main>'
                f'<h1>{html.escape(title)}</h1>{body}</main></body></html>')

    # ------------------------------------------------------------ tokens
    def _issue(self, d, grant_id):
        now = time.time()
        access, refresh = TOKEN_PREFIX + secrets.token_urlsafe(32), REFRESH_PREFIX + secrets.token_urlsafe(32)
        d["access"][_h(access)] = {"grant": grant_id, "exp": now + ACCESS_TTL}
        d["refresh"][_h(refresh)] = {"grant": grant_id, "exp": now + REFRESH_TTL}
        return {"access_token": access, "token_type": "Bearer", "expires_in": ACCESS_TTL, "refresh_token": refresh, "scope": "studio"}

    def token(self, form):
        """Returns (status, JSON). Errors follow RFC 6749 and never say which part was wrong beyond what the client needs."""
        gt = form.get("grant_type")
        with self._lock:
            d = self._load()
            self._prune(d)
            if gt == DEVICE_GRANT:
                return self._device_poll(d, form)
            if gt == "authorization_code":
                c = self._codes.pop(_h(form.get("code", "")), None)
                v = form.get("code_verifier", "")
                if (not c or c["exp"] < time.time() or c["client"] != form.get("client_id") or c["redirect_uri"] != form.get("redirect_uri")
                        or not re.fullmatch(r"[A-Za-z0-9\-._~]{43,128}", v) or not hmac.compare_digest(_b64url(hashlib.sha256(v.encode()).digest()), c["challenge"])):
                    return 400, {"error": "invalid_grant"}
                if c["client"] not in d["clients"]:
                    return 400, {"error": "invalid_client"}
                gid = "g_" + secrets.token_urlsafe(9)
                d["grants"][gid] = {"client": c["client"], "client_name": d["clients"][c["client"]]["name"], "email": c["email"], "created": time.time(), "last_used": None}
                out = self._issue(d, gid)
                self._save(d)
                self.g.audit(_Who(d["grants"][gid]["client_name"] + " for " + c["email"]), "oauth-connect", gid, True)
                return 200, out
            if gt == "refresh_token":
                h = _h(form.get("refresh_token", ""))
                row = d["refresh"].pop(h, None)
                if not row:
                    # a refresh token that was already used: someone may hold a stolen copy, so the whole connection ends
                    for gid in self._reused(d, h):
                        d["grants"].pop(gid, None)
                        self.g.audit(_Who("oauth"), "oauth-reuse-revoked", gid, False, "refresh token reused")
                    self._save(d)
                    return 400, {"error": "invalid_grant"}
                g = d["grants"].get(row["grant"])
                if not g or g["client"] != form.get("client_id") or not self.g.users.get(g["email"]):
                    self._save(d)
                    return 400, {"error": "invalid_grant"}
                d.setdefault("spent", {})[h] = row["grant"]
                d["spent"] = dict(list(d["spent"].items())[-500:])
                out = self._issue(d, row["grant"])
                self._save(d)
                return 200, out
        return 400, {"error": "unsupported_grant_type"}

    # ------------------------------------------------------------ device flow (RFC 8628): a code and a link, for agents with no browser
    def device_start(self, form, ip):
        """The agent asks for a code. Returns (status, JSON)."""
        now = time.time()
        with self._lock:
            hits = [t for t in self._dev_hits.get(ip, []) if now - t < 3600]
            if len(hits) >= 20:
                return 429, {"error": "slow_down"}
            self._dev_hits[ip] = hits + [now]
            self._devices = {k: v for k, v in self._devices.items() if v["exp"] > now}
            d = self._load()
            c = d["clients"].get(form.get("client_id", ""))
            if not c:
                return 400, {"error": "invalid_client", "error_description": "register first at /oauth/register"}
            if len(self._devices) >= MAX_DEVICES:
                return 503, {"error": "temporarily_unavailable"}
            user_code = "".join(secrets.choice(CODE_ALPHABET) for _ in range(8))
            device_code = secrets.token_urlsafe(32)
            self._devices[_h(device_code)] = {"client": form["client_id"], "user_code": user_code, "exp": now + DEVICE_TTL, "interval": DEVICE_INTERVAL,
                                              "last_poll": 0, "status": "pending", "email": None}
        shown = user_code[:4] + "-" + user_code[4:]
        link = self.base + "/oauth/device"
        return 200, {"device_code": device_code, "user_code": shown, "verification_uri": link, "verification_uri_complete": link + "?user_code=" + shown,
                     "expires_in": DEVICE_TTL, "interval": DEVICE_INTERVAL}

    @staticmethod
    def _norm(code):
        return re.sub(r"[^A-Z]", "", (code or "").upper())

    def _find_device(self, code):
        code, now = self._norm(code), time.time()
        for k, v in self._devices.items():
            if v["exp"] > now and v["status"] == "pending" and hmac.compare_digest(v["user_code"], code):
                return k, v
        return None, None

    def device_page(self, user_code, email):
        """The page at the link. With no code: ask for it. With a code: say who is asking and wait for Approve."""
        if not user_code:
            return 200, self._page("Connect an agent", '<p>Type the code your agent is showing.</p><form method="get" action="/oauth/device">'
                                   '<input name="user_code" autofocus autocomplete="off" placeholder="ABCD-EFGH" style="height:44px;font:600 20px monospace;letter-spacing:.1em;text-transform:uppercase;padding:0 12px;border:1px solid #C5CED9;border-radius:8px;width:12em"> '
                                   '<button class="go">Continue</button></form>')
        with self._lock:
            now = time.time()
            miss = [t for t in self._dev_miss.get(email, []) if now - t < 300]
            if len(miss) >= 8:
                return 429, self._page("Too many tries", "Wait a few minutes, then enter the code again.")
            k, v = self._find_device(user_code)
            if not v:
                self._dev_miss[email] = miss + [now]
                return 400, self._page("Code not found", 'That code is wrong or has expired. Ask your agent for a new one, then <a href="/oauth/device">enter it again</a>.')
            d = self._load()
        c, u = d["clients"].get(v["client"]), self.g.users.get(email)
        if not c or not u:
            return 403, self._page("No access", f"{html.escape(email)} has not been given access to this studio.")
        shown = v["user_code"][:4] + "-" + v["user_code"][4:]
        writes = u["role"] in ("editor", "admin")
        body = (f'<p><b>{html.escape(c["name"])}</b> is asking to connect to studio as you. Check the code matches the one your agent is showing:</p>'
                f'<p style="font:700 28px monospace;letter-spacing:.12em;margin:8px 0 14px">{shown}</p>'
                f'<ul><li>It will act as <b>{html.escape(email)}</b>, with your role: <b>{html.escape(u["role"])}</b>.</li>'
                f'<li>{"It can read, comment and change decks and docs you can." if writes else "It can read and, where your role allows, comment."} Every change is recorded in History as an agent.</li>'
                f'<li>Only approve if you just started this from your own agent. If you did not, press Deny.</li></ul>'
                f'<form method="post" action="/oauth/device"><input type="hidden" name="user_code" value="{shown}">'
                f'<button name="decision" value="approve" class="go">Approve</button> <button name="decision" value="deny">Deny</button></form>')
        return 200, self._page("Connect an agent to studio", body)

    def device_decide(self, form, email):
        with self._lock:
            k, v = self._find_device(form.get("user_code", ""))
            if not v or not self.g.users.get(email):
                return 400, self._page("Code not found", "That code is wrong or has expired. Ask your agent for a new one.")
            if form.get("decision") == "approve":
                v["status"], v["email"] = "approved", email
                return 200, self._page("Connected", "You can close this tab. Your agent will pick up the connection in a few seconds. Disconnect it any time from People.")
            v["status"] = "denied"
            return 200, self._page("Denied", "Nothing was connected. You can close this tab.")

    def _device_poll(self, d, form):
        k = _h(form.get("device_code", ""))
        v = self._devices.get(k)
        now = time.time()
        if not v or v["client"] != form.get("client_id"):
            return 400, {"error": "invalid_grant"}
        if v["exp"] < now:
            self._devices.pop(k, None)
            return 400, {"error": "expired_token"}
        if now - v["last_poll"] < v["interval"]:
            v["last_poll"] = now
            v["interval"] += 5  # asked too fast: slow the client down, as the spec says
            return 400, {"error": "slow_down", "interval": v["interval"]}
        v["last_poll"] = now
        if v["status"] == "pending":
            return 400, {"error": "authorization_pending"}
        self._devices.pop(k, None)
        if v["status"] == "denied":
            return 400, {"error": "access_denied"}
        if v["client"] not in d["clients"] or not self.g.users.get(v["email"]):
            return 400, {"error": "invalid_grant"}
        gid = "g_" + secrets.token_urlsafe(9)
        d["grants"][gid] = {"client": v["client"], "client_name": d["clients"][v["client"]]["name"], "email": v["email"], "created": now, "last_used": None}
        out = self._issue(d, gid)
        self._save(d)
        self.g.audit(_Who(d["grants"][gid]["client_name"] + " for " + v["email"]), "oauth-connect", gid, True, "device code")
        return 200, out

    @staticmethod
    def _reused(d, h):
        g = d.get("spent", {}).get(h)
        return [g] if g else []

    def verify(self, bearer):
        """An access token -> (grant, user record) or None. Looks the person up now, so removing them cuts the agent off at once."""
        if not bearer.startswith(TOKEN_PREFIX):
            return None
        with self._lock:
            d = self._load()
            row = d["access"].get(_h(bearer))
            if not row or row["exp"] < time.time():
                return None
            g = d["grants"].get(row["grant"])
            u = g and self.g.users.get(g["email"])
            if not u:
                return None
            if not g.get("last_used") or time.time() - g["last_used"] > 300:  # note use, but not on every call
                g["last_used"] = time.time()
                self._save(d)
            return {"id": row["grant"], **g}, u

    # ------------------------------------------------------------ management
    def connections(self, email=None):
        d = self._load()
        rows = [{"id": k, "client": v["client_name"], "email": v["email"], "created": v["created"], "last_used": v.get("last_used")} for k, v in d["grants"].items()
                if email is None or v["email"] == email]
        return sorted(rows, key=lambda r: -r["created"])

    def revoke(self, gid, email=None):
        with self._lock:
            d = self._load()
            g = d["grants"].get(gid)
            if not g or (email is not None and g["email"] != email):
                raise ValueError("no such connection")
            d["grants"].pop(gid)
            self._prune(d)
            self._save(d)


class _Who:
    """Just enough of an identity for the audit log."""
    via = "oauth"

    def __init__(self, actor):
        self.actor = actor
