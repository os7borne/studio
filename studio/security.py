"""Access control for a studio that is hosted online.

Two locks, both required where they apply:
  1. Cloudflare Access. People and agents reach the host only through Cloudflare, which sends a signed JWT in the
     Cf-Access-Jwt-Assertion header. studio verifies the signature (RS256), the audience, the issuer and the expiry itself.
  2. Scoped bearer tokens for agents (MCP). Stored hashed in <workspace>/.studio/tokens.json. scope read = look only; write = change things.

Web (library, deck editor): a valid Access JWT of a signed-in person (it carries an email) can read and write.
MCP (POST /mcp): a valid Access JWT (service token or person) AND a valid bearer token. The token sets the scope.
Every change is recorded in <workspace>/.studio/audit.log (one JSON object per line).
"""
import base64
import hashlib
import hmac
import json
import os
import secrets
import threading
import time
import urllib.request

from . import access as A

READ, WRITE = "read", "write"
OPEN_PATHS = ("/health",)

# DigestInfo prefix for SHA-256 (RFC 8017, EMSA-PKCS1-v1_5)
_SHA256_PREFIX = bytes.fromhex("3031300d060960864801650304020105000420")


def _b64(s):
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def verify_rs256(signing_input, signature, n, e):
    """True when `signature` is a valid RSASSA-PKCS1-v1_5 SHA-256 signature of signing_input under public key (n, e)."""
    k = (n.bit_length() + 7) // 8
    if len(signature) != k:
        return False
    m = pow(int.from_bytes(signature, "big"), e, n).to_bytes(k, "big")
    t = _SHA256_PREFIX + hashlib.sha256(signing_input).digest()
    expected = b"\x00\x01" + b"\xff" * (k - len(t) - 3) + b"\x00" + t
    return hmac.compare_digest(m, expected)


def keep_owner(path):
    """When an admin runs `studio token add` or `studio user add` as root, the new file must still belong to whoever owns the .studio folder
    (the service account), or the running server can no longer read it and every agent is locked out."""
    try:
        if os.geteuid() == 0:
            st = os.stat(os.path.dirname(path))
            os.chown(path, st.st_uid, st.st_gid)
    except (OSError, AttributeError):
        pass


class Identity:
    """Who is asking. via: access (a signed-in person), token (an agent or script), local (this machine). role decides what they may do."""

    def __init__(self, actor, scope, via, role=None, decks=None, email=None):
        self.actor, self.scope, self.via = actor, scope, via
        self.role = role or ("editor" if scope == WRITE else "viewer")
        self.decks, self.email = decks or {}, email

    @property
    def can_write(self):
        return self.scope == WRITE

    def level(self, deck=None):
        return A.level(self.role, self.decks, deck)

    @property
    def kind(self):
        """person | agent, for the history shown in the library."""
        return "person" if self.via == "local" or (self.via == "access" and self.email) else "agent"


LOCAL = Identity("local", WRITE, "local", role="admin")


class Guard:
    def __init__(self, workspace, cf_team=None, cf_aud=None, jwks_url=None, issuer=None, admins=()):
        self.ws = os.path.abspath(workspace)
        self.dir = os.path.join(self.ws, ".studio")
        self.users = A.Directory(self.ws, admins)
        self.cf_team, self.cf_aud = cf_team, cf_aud
        self.issuer = issuer or (f"https://{cf_team}.cloudflareaccess.com" if cf_team else None)
        self.jwks_url = jwks_url or (f"{self.issuer}/cdn-cgi/access/certs" if self.issuer else None)
        self.oauth = None  # set by host when STUDIO_PUBLIC_URL is given: agents may then sign in instead of pasting tokens
        self._jwks, self._jwks_at = {}, 0.0
        self._fails = {}
        self._lock = threading.Lock()

    @property
    def cf_required(self):
        return bool(self.cf_team and self.cf_aud)

    # ---------------------------------------------------------- tokens
    def _tokens_path(self):
        return os.path.join(self.dir, "tokens.json")

    def tokens(self):
        try:
            return json.load(open(self._tokens_path(), encoding="utf-8"))
        except FileNotFoundError:
            return []
        except (OSError, ValueError) as e:  # not "no tokens": the file is there but cannot be used, so say so
            if time.time() - getattr(self, "_warned", 0) > 60:
                self._warned = time.time()
                print(f"studio: cannot read {self._tokens_path()}: {e}. Every agent token will be refused until this is fixed.", file=__import__("sys").stderr)
            return []

    def add_token(self, name, scope):
        if scope not in (READ, WRITE):
            raise ValueError("scope is read or write")
        if any(t["name"] == name for t in self.tokens()):
            raise ValueError(f"a token named '{name}' already exists")
        tok = "stu_" + secrets.token_urlsafe(32)
        os.makedirs(self.dir, mode=0o700, exist_ok=True)
        rows = self.tokens() + [{"name": name, "scope": scope, "sha256": hashlib.sha256(tok.encode()).hexdigest(), "created": time.strftime("%Y-%m-%d")}]
        p = self._tokens_path()
        fd = os.open(p + ".tmp", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w") as f:
            json.dump(rows, f, indent=1)
        os.replace(p + ".tmp", p)
        keep_owner(p)
        return tok

    def revoke_token(self, name):
        rows = self.tokens()
        keep = [t for t in rows if t["name"] != name]
        if len(keep) == len(rows):
            raise ValueError(f"no token named '{name}'")
        with open(self._tokens_path(), "w") as f:
            json.dump(keep, f, indent=1)

    def touch_token(self, name):
        """Note that a pasted token was used (at most once every 5 minutes), so People can show which agents are really connected."""
        try:
            rows = self.tokens()
            now = time.time()
            for t in rows:
                if t["name"] == name:
                    if now - t.get("last_used", 0) < 300:
                        return
                    t["last_used"] = now
                    break
            else:
                return
            p = self._tokens_path()
            fd = os.open(p + ".tmp", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
            with os.fdopen(fd, "w") as f:
                json.dump(rows, f, indent=1)
            os.replace(p + ".tmp", p)
            keep_owner(p)
        except OSError:
            pass

    def token_listing(self):
        return [{"name": t["name"], "scope": t["scope"], "created": t.get("created", ""), "last_used": t.get("last_used")} for t in self.tokens()]

    def _match_token(self, presented):
        h = hashlib.sha256(presented.encode()).hexdigest()
        found = None
        for t in self.tokens():  # compare every row so timing does not reveal which one matched
            if hmac.compare_digest(t["sha256"], h):
                found = t
        return found

    # ---------------------------------------------------------- Cloudflare Access JWT
    def _keys(self, force=False):
        if force or not self._jwks or time.time() - self._jwks_at > 3600:
            with urllib.request.urlopen(self.jwks_url, timeout=10) as r:
                data = json.load(r)
            self._jwks = {k["kid"]: k for k in data.get("keys", []) if k.get("kty") == "RSA"}
            self._jwks_at = time.time()
        return self._jwks

    def verify_jwt(self, token):
        """Returns the claims, or raises ValueError with the reason."""
        try:
            h, p, s = token.split(".")
            header, claims, sig = json.loads(_b64(h)), json.loads(_b64(p)), _b64(s)
        except Exception:
            raise ValueError("malformed token")
        if header.get("alg") != "RS256":
            raise ValueError("unsupported algorithm")
        keys = self._keys()
        if header.get("kid") not in keys:
            keys = self._keys(force=True)
        k = keys.get(header.get("kid"))
        if not k:
            raise ValueError("unknown signing key")
        n, e = int.from_bytes(_b64(k["n"]), "big"), int.from_bytes(_b64(k["e"]), "big")
        if not verify_rs256((h + "." + p).encode(), sig, n, e):
            raise ValueError("bad signature")
        now = time.time()
        if claims.get("exp", 0) < now - 30:
            raise ValueError("expired")
        if claims.get("nbf", 0) > now + 30:
            raise ValueError("not yet valid")
        aud = claims.get("aud")
        if self.cf_aud not in (aud if isinstance(aud, list) else [aud]):
            raise ValueError("wrong audience")
        if claims.get("iss") != self.issuer:
            raise ValueError("wrong issuer")
        return claims

    # ---------------------------------------------------------- the check
    def _throttled(self, ip):
        with self._lock:
            n, first = self._fails.get(ip, (0, time.time()))
            if time.time() - first > 300:
                n, first = 0, time.time()
            return n >= 10

    def _fail(self, ip):
        with self._lock:
            n, first = self._fails.get(ip, (0, time.time()))
            if time.time() - first > 300:
                n, first = 0, time.time()
            self._fails[ip] = (n + 1, first)

    def authenticate(self, headers, mcp=False, client_ip=""):
        """Returns (Identity, None) or (None, (http status, reason))."""
        if self._throttled(client_ip):
            return None, (429, "too many failed attempts; wait a few minutes")
        auth = headers.get("Authorization", "")
        bearer = auth[7:] if auth.startswith("Bearer ") else ""
        if mcp and self.oauth and bearer.startswith("stuo_"):  # an agent that signed in: it acts as the person who approved it
            v = self.oauth.verify(bearer)
            if not v:
                self._fail(client_ip)
                return None, (401, "this sign-in has expired or was disconnected; connect again")
            grant, u = v
            name = grant["email"].split("@")[0]
            ident = Identity(f"{grant['client_name']} for {name}", WRITE if u["role"] in ("editor", "admin") else READ, "oauth", u["role"], u.get("decks"))
            return ident, None
        cf = None
        if self.cf_required:
            jwt = headers.get("Cf-Access-Jwt-Assertion", "")
            if not jwt and mcp and self.oauth and bearer.startswith("stu_") and self._match_token(bearer):
                jwt = None  # /mcp is open at the edge when sign-in is on; a valid studio token is then the credential
            if jwt is None:
                pass
            elif not jwt:
                self._fail(client_ip)
                return None, (401, "sign in through Cloudflare Access" if not mcp else "a valid bearer token is required for MCP")
            else:
                try:
                    cf = self.verify_jwt(jwt)
                except (ValueError, OSError) as e:
                    self._fail(client_ip)
                    return None, (401, f"access token rejected: {e}")
        tok = self._match_token(bearer) if bearer else None
        who = (cf or {}).get("email") or (cf or {}).get("common_name") or ""
        if mcp:
            if not tok:
                self._fail(client_ip)
                return None, (401, "a valid bearer token is required for MCP")
            ident = Identity(tok["name"], tok["scope"], "token")
            ident.service = who  # the Cloudflare client behind it: for the audit log, not shown to people
            self.touch_token(tok["name"])
            return ident, None
        if cf and cf.get("email"):
            u = self.users.get(cf["email"])
            if not u:  # signed in through Cloudflare, but nobody gave them a role here
                self.audit(Identity(cf["email"], READ, "access", role="viewer"), "blocked", "login", False, "not on the access list")
                return None, (403, f"You are signed in as {cf['email']}, but you have not been given access to this studio. Ask the admin to add you.")
            return Identity(cf["email"], WRITE, "access", u["role"], u.get("decks"), cf["email"]), None
        if tok:  # an agent or script on the web side: the token's scope decides
            return Identity(tok["name"], tok["scope"], "token"), None
        if cf:  # service token with no bearer: look only
            return Identity(who or "service", READ, "access"), None
        self._fail(client_ip)
        return None, (401, "not signed in")

    # ---------------------------------------------------------- audit
    def audit(self, ident, action, target="", ok=True, detail=""):
        try:
            os.makedirs(self.dir, mode=0o700, exist_ok=True)
            with open(os.path.join(self.dir, "audit.log"), "a", encoding="utf-8") as f:
                f.write(json.dumps({"ts": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "actor": ident.actor + (f" ({ident.service})" if getattr(ident, "service", "") else ""), "via": ident.via, "action": action,
                                    "target": target, "ok": ok, "detail": detail[:200]}, ensure_ascii=False) + "\n")
        except OSError:
            pass


def same_origin(headers):
    """Reject cross-site writes from a browser. A request with no Origin (a script or agent) is judged by its credentials instead."""
    if headers.get("Sec-Fetch-Site") == "cross-site":
        return False
    origin = headers.get("Origin")
    if not origin:
        return True
    host = headers.get("X-Forwarded-Host") or headers.get("Host", "")
    return origin.split("://", 1)[-1].lower() == host.lower()
