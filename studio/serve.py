"""Serve a deck folder and save edits.json and comments.json from the browser."""
import gzip
import http.server
import json
import os
import threading

from . import history as Hist
from .security import LOCAL, same_origin


_LOCK = threading.Lock()


def _is_item(folder):
    return any(os.path.isfile(os.path.join(folder, f)) for f in ("deck.json", "doc.json", "sheet.json"))


def make_handler(root, overrides=None, quiet=False, library=False, guard=None, mcp_server=None):
    overrides = overrides or {}

    class H(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *a, **k):
            super().__init__(*a, directory=root, **k)

        def _deny(self, code, why, headers=None):
            body = json.dumps({"error": why}).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            for k, v in (headers or {}).items():
                self.send_header(k, v)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _who(self):
            return getattr(self, "ident", None) or LOCAL

        def _allow(self, deck, need, what=""):
            """Without a guard (local use) everything is allowed. With one, the person's role for this deck must reach `need`."""
            if not guard:
                return True
            ident = self._who()
            if ident.level(deck) >= need:
                return True
            guard.audit(ident, "blocked", f"{deck}: {what}", False, f"needs {['', 'viewer', 'commenter', 'editor', 'admin'][need]}")
            self._deny(403, "your role does not allow that")
            return False

        def _level(self):
            """The signed-in person's role level on the whole studio (viewer 1, commenter 2, editor 3, admin 4). Local use is full access."""
            if not guard:
                return 4
            return self._who().level(None)

        def _json(self, obj, code=200):
            body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _me(self, deck=None):
            i = self._who()
            return {"email": i.email or i.actor, "role": ["none", "viewer", "commenter", "editor", "admin"][i.level(deck)] if deck else i.role, "admin": i.level() >= 4, "manage": bool(guard) and i.level() >= 4, "via": i.via}

        def _gate(self, write=False, mcp=False):
            """With a guard, every request needs an identity (except /health). Returns the identity or None after answering."""
            self.ident = None
            if not guard:
                return True
            if self.path.split("?")[0] in ("/health",):
                return True
            ip = self.headers.get("CF-Connecting-IP") or self.client_address[0]
            ident, err = guard.authenticate(self.headers, mcp=mcp, client_ip=ip)
            if not ident:
                if mcp and err[0] == 401 and guard.oauth:  # tells an agent where to sign in (MCP authorization discovery)
                    return self._deny(*err, headers={"WWW-Authenticate": guard.oauth.www_authenticate()}) or None
                self._deny(*err)
                return None
            if write and not same_origin(self.headers):
                guard.audit(ident, "blocked", self.path, False, "cross-site request")
                self._deny(403, "cross-site request refused")
                return None
            if write and not ident.can_write:
                guard.audit(ident, "blocked", self.path, False, "read-only")
                self._deny(403, "this credential is read-only")
                return None
            self.ident = ident
            return ident

        def do_HEAD(self):
            if self.path.split("?")[0] == "/health":
                self.send_response(200)
                self.end_headers()
                return
            if not self._gate():
                return
            segs = [x for x in self.path.split("?")[0].split("/") if x]   # the same limits as GET
            if any(x.startswith(".") for x in segs):
                return self._deny(404, "not found")
            if library and guard and segs and segs[0] not in ("api", "studio.html", "index.html") and not self._allow(segs[0], 1, "view"):
                return
            super().do_HEAD()

        def _page(self, code, html_text, headers=None):
            body = html_text.encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Frame-Options", "DENY")
            self.send_header("Content-Security-Policy", "frame-ancestors 'none'; default-src 'none'; style-src 'unsafe-inline'")
            for k, v in (headers or {}).items():
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(body)

        def _cors_json(self, obj, code=200):
            body = json.dumps(obj).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_OPTIONS(self):
            self.send_response(204)
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization, MCP-Protocol-Version")
            self.send_header("Access-Control-Max-Age", "600")
            self.end_headers()

        def _form(self):
            raw = self.rfile.read(min(int(self.headers.get("Content-Length", 0)), 20000)).decode("utf-8", "replace")
            if "json" in (self.headers.get("Content-Type") or ""):
                try:
                    b = json.loads(raw)
                    return b if isinstance(b, dict) else {}
                except ValueError:
                    return {}
            from urllib.parse import parse_qsl
            return dict(parse_qsl(raw, keep_blank_values=True))

        def _oauth_get(self, path):
            """Discovery documents (public) and the consent page (behind Cloudflare Access: whoever is signed in is who the agent acts as)."""
            oa = guard.oauth
            if path in ("/.well-known/oauth-protected-resource", "/.well-known/oauth-protected-resource/mcp"):
                return self._cors_json(oa.protected_resource()) or True
            if path in ("/.well-known/oauth-authorization-server", "/.well-known/oauth-authorization-server/mcp", "/.well-known/openid-configuration"):
                return self._cors_json(oa.server_metadata()) or True
            if path == "/oauth/device":
                if not self._gate():
                    return True
                me = self._who()
                if not me.email:
                    self._page(403, oa._page("Sign in as a person", "Agents cannot approve connections. Open this link in your browser."))
                    return True
                from urllib.parse import parse_qsl, urlsplit
                code, page = oa.device_page(dict(parse_qsl(urlsplit(self.path).query)).get("user_code", ""), me.email)
                self._page(code, page)
                return True
            if path == "/oauth/authorize":
                if not self._gate():
                    return True
                me = self._who()
                if not me.email:
                    self._page(403, oa._page("Sign in as a person", "Agents cannot approve connections. Open this link in your browser."))
                    return True
                from urllib.parse import parse_qsl, urlsplit
                kind, page = oa.start(dict(parse_qsl(urlsplit(self.path).query)), me.email)
                self._page(200 if kind == "page" else 400, page)
                return True
            return False

        def do_GET(self):
            path = self.path.split("?")[0]
            if guard and guard.oauth and (path.startswith("/.well-known/") or path in ("/oauth/authorize", "/oauth/device")) and self._oauth_get(path):
                return
            if path == "/health":
                body = b'{"ok":true}'
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            if not self._gate():
                return
            segs = [x for x in path.split("/") if x]
            if any(x.startswith(".") for x in segs):  # .history, .studio and the like are never served
                return self._deny(404, "not found")
            if library and guard and segs and segs[0] != "api" and segs[0] not in ("studio.html", "index.html") and not self._allow(segs[0], 1, "view"):
                return
            sv = (segs[1] if library and len(segs) == 2 else segs[0] if not library and len(segs) == 1 else None)
            if sv and (sv == "sheet-view.json" or sv.startswith("export.")) and not (library and segs[0] == "api"):
                from . import sheet as SH, exporter as EX
                folder = os.path.join(root, segs[0]) if library else root
                if not EX.kind_of(folder):
                    return self._deny(404, "not an item")
                try:
                    if sv == "sheet-view.json":
                        if not SH.is_sheet(folder):
                            return self._deny(404, "not a sheet")
                        body, ctype, fname = json.dumps(SH.view(SH.load(folder)), ensure_ascii=False).encode("utf-8"), "application/json", None
                    else:
                        from urllib.parse import parse_qs
                        q = parse_qs(self.path.split("?", 1)[1]) if "?" in self.path else {}
                        r = EX.export(folder, sv.split(".", 1)[1], (q.get("tab") or [None])[0])
                        body, ctype, fname = r.data, r.content_type, r.filename
                        if guard:
                            guard.audit(self.ident, "export", f"{segs[0] if library else ''}/{fname}")
                except EX.ExportError as e:
                    return self._deny(400, str(e))
                except (ValueError, OSError) as e:
                    return self._deny(500, str(e))
                self.send_response(200)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-store")
                if fname:
                    self.send_header("Content-Disposition", 'attachment; filename="%s"' % fname)
                self.end_headers()
                self.wfile.write(body)
                return
            if library and path == "/api/me":
                q = self.path.split("?", 1)[1] if "?" in self.path else ""
                from urllib.parse import parse_qs
                dk = (parse_qs(q).get("deck") or [None])[0]
                return self._json(self._me(dk if dk and not dk.startswith(".") else None))
            if library and path == "/api/users":
                if not self._allow(None, 4, "users"):
                    return
                return self._json({"users": guard.users.listing() if guard else [], "roles": ["viewer", "commenter", "editor", "admin"]})
            if library and path.startswith("/api/template/"):
                from . import doctemplates as T
                name = path.rsplit("/", 1)[-1]
                try:
                    t = T.get_template(os.path.dirname(os.path.abspath(root)), name)
                except ValueError:
                    return self._deny(404, "no such template")
                ws0 = os.path.dirname(os.path.abspath(root))
                td = os.path.join(ws0, "templates", name)
                return self._json({"template": t, "comments": T.comments(ws0, name), "history": Hist.listing(td, 40) if os.path.isdir(td) else [],
                                   "can": {"edit": self._level() >= 3, "comment": self._level() >= 2}})
            if library and path == "/api/connections":
                if not self._allow(None, 4, "connections"):
                    return
                return self._json({"connections": guard.oauth.connections() if guard and guard.oauth else [], "tokens": guard.token_listing() if guard else []})
            if library and path.startswith("/api/history/") and len(segs) == 3 and not segs[2].startswith("."):
                if not self._allow(segs[2], 1, "history"):
                    return
                folder = os.path.join(root, segs[2])
                if not _is_item(folder):
                    return self._deny(404, "no such deck")
                Hist.ensure_baseline(folder)
                return self._json({"deck": segs[2], "entries": Hist.listing(folder), "can_restore": (not guard) or self._who().level(segs[2]) >= 3})
            ctype = "text/html; charset=utf-8"
            body = overrides.get(path)
            if body is None and library and path in ("/", "/index.html", "/studio.html"):
                from . import library as L
                body = L.page_html().encode("utf-8")
            elif body is None and library and path == "/api/library":
                from . import library as L
                data = L.scan(root, background=True)
                if guard:
                    me = self._who()
                    data["items"] = [i for i in data["items"] if me.level(i["id"]) >= 1]
                data["me"] = self._me()
                from . import doctemplates as T
                data["templates"] = [{k: t[k] for k in ("name", "kind", "label", "description", "builtin", "edited", "open_comments")} for t in T.list_templates(os.path.dirname(os.path.abspath(root)))]
                data["templates"] += [{"name": r["id"], "kind": "gallery", "label": r["title"], "description": r.get("description") or r.get("summary", ""), "builtin": False,
                                       "reference": True, "open": r.get("open")} for r in data.get("references", [])]
                body, ctype = json.dumps(data).encode("utf-8"), "application/json"
            if body is None:
                return super().do_GET()
            gz = len(body) > 1024 and "gzip" in self.headers.get("Accept-Encoding", "") and (ctype.startswith("text/") or ctype == "application/json")
            if gz:   # the page and the library list are large and repeat a lot, so they compress well
                body = gzip.compress(body, 5)
            self.send_response(200)
            self.send_header("Content-Type", ctype)
            if gz:
                self.send_header("Content-Encoding", "gzip")
                self.send_header("Vary", "Accept-Encoding")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def list_directory(self, folder):
            """A folder address opens the deck, doc or sheet in it; the files in a folder are never listed."""
            from urllib.parse import quote
            for spec, page in (("deck.json", "deck.html"), ("doc.json", "doc.html"), ("sheet.json", "sheet.html")):
                if not os.path.isfile(os.path.join(folder, spec)):
                    continue
                try:
                    with open(os.path.join(folder, spec), encoding="utf-8") as f:
                        page = str((json.load(f).get("meta") or {}).get("output") or page)
                except (OSError, ValueError, AttributeError):
                    pass   # an unreadable file still opens its usual page
                if page != os.path.basename(page) or page.startswith(".") or not os.path.isfile(os.path.join(folder, page)):
                    break
                q = self.path.split("?", 1)
                self.send_response(302)
                self.send_header("Location", quote(page) + ("?" + q[1] if len(q) == 2 else ""))   # relative, so it cannot point at another site
                self.send_header("Content-Length", "0")
                self.end_headers()
                return None
            self.send_error(404, "Not found")
            return None

        def log_message(self, *a):
            if not quiet:
                super().log_message(*a)

        def do_PUT(self):
            if not self._gate(write=True):
                return
            name = self.path.split("?")[0]
            parts = name.strip("/").split("/")
            if library:  # /<deck>/edits.json, only inside a folder that holds a deck.json
                ok = (len(parts) == 2 and parts[1] in ("edits.json", "comments.json") and not parts[0].startswith(".")
                      and _is_item(os.path.join(root, parts[0])))
            else:
                ok = name in ("/edits.json", "/comments.json")
            if not ok:
                self.send_error(403)
                return
            if library and not self._allow(parts[0], 3 if parts[1] == "edits.json" else 2, "save " + parts[1]):
                return
            raw = self.rfile.read(int(self.headers.get("Content-Length", 0)))
            try:
                data = json.loads(raw)
            except ValueError:
                self.send_error(400)
                return
            if parts[-1] == "edits.json" and isinstance(data, dict):  # text typed into slides is shown to everyone who opens the deck
                from .clean import clean_edits
                try:
                    clean = clean_edits(data)
                except ValueError as e:
                    return self._deny(400, str(e))
                if clean != data:
                    raw = json.dumps(clean, indent=1, ensure_ascii=False).encode("utf-8")
            dest = os.path.join(root, *parts)
            with open(dest + ".tmp", "wb") as f:
                f.write(raw)
            os.replace(dest + ".tmp", dest)
            if guard:
                guard.audit(self.ident, "save", "/".join(parts))
            if library:
                who = self._who()
                Hist.ensure_baseline(os.path.join(root, parts[0]))
                if parts[1] == "edits.json":
                    Hist.record(os.path.join(root, parts[0]), who.actor, who.kind, "edit", "Edited text and layout", merge=True)
                else:
                    Hist.record(os.path.join(root, parts[0]), who.actor, who.kind, "comment", "Comments", snap=False, merge=True)
            self.send_response(204)
            self.end_headers()

        def do_POST(self):
            """POST apply-ops: change the slide structure in deck.json, rebuild, answer with the new slide order."""
            if mcp_server is not None and self.path.split("?")[0] == "/mcp":
                return self._mcp()
            if guard and guard.oauth and self.path.split("?")[0] in ("/oauth/register", "/oauth/token", "/oauth/authorize", "/oauth/device", "/oauth/device_authorization"):
                return self._oauth_post(self.path.split("?")[0])
            if not self._gate(write=True):
                return
            parts = self.path.split("?")[0].strip("/").split("/")
            if library and parts == ["api", "connections"]:
                return self._connections_post()
            if library and len(parts) == 3 and parts[:2] == ["api", "template"]:
                return self._template_post(parts[2])
            if library and parts == ["api", "users"]:
                return self._users_post()
            if library and parts == ["api", "new"]:
                return self._new()
            if library and len(parts) == 2 and parts[1] == "restore" and not parts[0].startswith("."):
                return self._restore(parts[0])
            if (library and len(parts) == 2 and parts[1] == "sheet-ops" and not parts[0].startswith(".")) or (not library and parts == ["sheet-ops"]):
                return self._sheet_ops(os.path.join(root, parts[0]) if library else root, parts[0] if library else None)
            if parts[-1] == "save-edits" and len(parts) == (2 if library else 1):
                return self._save_edits(os.path.join(root, parts[0]) if library else root, parts[0] if library else None)
            if parts[-1] == "upload-image" and len(parts) == (2 if library else 1):
                return self._upload_image(os.path.join(root, parts[0]) if library else root, parts[0] if library else None)
            if library:
                folder = os.path.join(root, parts[0]) if len(parts) == 2 and parts[1] == "apply-ops" and not parts[0].startswith(".") else None
            else:
                folder = root if parts == ["apply-ops"] else None
            if not folder or not _is_item(folder):
                self.send_error(403)
                return
            if library and not self._allow(parts[0], 3, "change slides"):
                return
            if os.path.isfile(os.path.join(folder, "sheet.json")):
                return self._json({"error": "a sheet is changed with set_cells, not with slide or block operations"}, 400)
            try:
                ops = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))["ops"]
                from . import structure, docs
                from .clean import clean_block
                is_doc = docs.is_doc(folder)
                if not is_doc:
                    ops = [dict(o, slide=clean_block(o["slide"])) if isinstance(o.get("slide"), dict) else o for o in ops]
                with _LOCK:
                    Hist.ensure_baseline(folder)
                    try:
                        out, code = (docs.apply(folder, ops) if is_doc else structure.apply(folder, ops)), 200
                    except docs.OpError as e:
                        raise ValueError(str(e))
                    who = self._who()
                    Hist.record(folder, who.actor, who.kind, "blocks" if is_doc else "slides", ", ".join(sorted({str(o.get("op")) for o in ops})) + (" blocks" if is_doc else " slides"),
                                merge=bool(is_doc and all(o.get("op") == "replace" for o in ops)))
            except Exception as e:  # noqa: BLE001
                out, code = {"error": str(e).strip("'") or type(e).__name__}, 409
            if guard:
                guard.audit(self.ident, "slides", parts[0] if library else "", code == 200, "" if code == 200 else out.get("error", ""))
            body = json.dumps(out).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _oauth_post(self, path):
            oa = guard.oauth
            ip = self.headers.get("CF-Connecting-IP") or self.client_address[0]
            if path == "/oauth/authorize":  # the Approve / Deny click: a signed-in person, from this site
                if not self._gate(write=True):
                    return
                me = self._who()
                if not me.email:
                    return self._deny(403, "only a signed-in person can approve")
                kind, out = oa.decide(self._form(), me.email)
                guard.audit(me, "oauth-approve" if kind == "redirect" and "code=" in out else "oauth-decision", "", kind == "redirect")
                if kind == "redirect":
                    self.send_response(302)
                    self.send_header("Location", out)
                    self.send_header("Cache-Control", "no-store")
                    self.send_header("Content-Length", "0")
                    return self.end_headers()
                return self._page(400, out)
            if path == "/oauth/device":  # the Approve / Deny click on the code page
                if not self._gate(write=True):
                    return
                me = self._who()
                if not me.email:
                    return self._deny(403, "only a signed-in person can approve")
                form = self._form()
                code, page = oa.device_decide(form, me.email)
                guard.audit(me, "oauth-device-" + ("approve" if form.get("decision") == "approve" else "deny"), "", code == 200)
                return self._page(code, page)
            if guard._throttled(ip):
                return self._cors_json({"error": "slow_down"}, 429)
            form = self._form()
            if path == "/oauth/register":
                code, out = oa.register(form, ip)
            elif path == "/oauth/device_authorization":
                code, out = oa.device_start(form, ip)
            else:
                code, out = oa.token(form)
                if code != 200:
                    guard._fail(ip)
            self._cors_json(out, code)

        def _save_edits(self, folder, name):
            """POST save-edits {"changes": {key: edit or null}}: merge what one page changed into edits.json, so two open pages do not undo each other."""
            if (name or "").startswith(".") or not os.path.isfile(os.path.join(folder, "deck.json")):
                return self._deny(404, "not a deck")
            if not same_origin(self.headers):
                return self._deny(403, "cross-site request refused")
            if library and not self._allow(name, 3, "save edits.json"):
                return
            from .clean import clean_edit
            try:
                changes = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))["changes"]
                changes = {str(k): None if v is None else clean_edit(v) for k, v in changes.items()}
            except (ValueError, KeyError, TypeError, AttributeError) as e:
                return self._deny(400, str(e) or "changes is an object of edits")
            path = os.path.join(folder, "edits.json")
            with _LOCK:
                try:
                    with open(path, encoding="utf-8") as f:
                        edits = json.load(f)
                except FileNotFoundError:
                    edits = {}
                except ValueError:
                    return self._deny(409, "edits.json is not valid JSON, so nothing was saved over it")
                if library:
                    Hist.ensure_baseline(folder)
                for k, v in changes.items():
                    if v is None:
                        edits.pop(k, None)
                    else:
                        edits[k] = v
                with open(path + ".tmp", "w", encoding="utf-8") as f:
                    json.dump(edits, f, indent=1, ensure_ascii=False)
                os.replace(path + ".tmp", path)
                if library:
                    who = self._who()
                    Hist.record(folder, who.actor, who.kind, "edit", "Edited text and layout", merge=True)
            if guard:
                guard.audit(self.ident, "save", (name or "") + "/edits.json")
            return self._json({"ok": True})

        def _upload_image(self, folder, name):
            """A picture chosen, dropped or pasted in the page: the raw file is the request body, ?name= is what it was called. Answers {"src": file name in assets/}."""
            from urllib.parse import parse_qs, urlsplit
            from . import uploads as U
            if (name or "").startswith(".") or not _is_item(folder):
                return self._deny(403, "no such item")
            if not same_origin(self.headers):
                return self._deny(403, "cross-site request refused")
            if library and not self._allow(name, 3, "add a picture"):
                return
            try:
                n = int(self.headers.get("Content-Length", 0))
                if n > U.MAX_BYTES:
                    self.close_connection = True
                    return self._deny(413, "pictures can be up to 15 MB")
                out, code = {"src": U.save_image(folder, (parse_qs(urlsplit(self.path).query).get("name") or [""])[0], self.rfile.read(n))}, 200
            except (U.UploadError, ValueError) as e:
                out, code = {"error": str(e)}, 400
            if guard:
                guard.audit(self.ident, "upload", name or "", code == 200, out.get("error", ""))
            self._json(out, code)

        def _sheet_ops(self, folder, name):
            """The sheet page's edits: cells, formats, widths, tabs. Needs the editor role for this sheet."""
            from . import sheet as SH
            if not SH.is_sheet(folder):
                return self._deny(404, "not a sheet")
            if library and not self._allow(name, 3, "edit the sheet"):
                return
            try:
                ops = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))["ops"]
                with _LOCK:
                    Hist.ensure_baseline(folder)
                    out = SH.apply_ops(folder, ops)
                    who = self._who()
                    kinds = {str(o.get("op")) for o in ops if isinstance(o, dict)}
                    plain = kinds <= {"cells", "format"}
                    Hist.record(folder, who.actor, who.kind, "edit", "Edited cells" if plain else "Changed tabs or layout", merge=plain)
                code = 200
            except (SH.SheetError, ValueError, KeyError, TypeError) as e:
                out, code = {"error": str(e).strip("'") or type(e).__name__}, 400
            if guard:
                guard.audit(self.ident, "sheet-edit", name or "", code == 200, "" if code == 200 else out.get("error", ""))
            self._json(out, code)

        def _template_post(self, name):
            """One request, one action: update (editor), comment / comment_status (commenter), comment_delete / restore / reset (editor)."""
            from . import doctemplates as T
            ws0 = os.path.dirname(os.path.abspath(root))
            try:
                body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
            except ValueError:
                return self._deny(400, "bad request")
            who = self._who()
            actor, via = (who.email or who.actor, "person" if who.kind == "person" else "agent")
            need = 2 if ("comment" in body or "comment_status" in body) else 3
            if not self._allow(None, need, "template " + name):
                return
            try:
                if "update" in body:
                    u = body["update"] or {}
                    T.update_template(ws0, name, u.get("label"), u.get("description"), u.get("instructions"), actor=actor, via=via)
                    what = "update"
                elif "comment" in body:
                    c = body["comment"] or {}
                    T.add_comment(ws0, name, c.get("text"), c.get("type", "Other"), c.get("target"), actor=actor, via=via)
                    what = "comment"
                elif "comment_status" in body:
                    c = body["comment_status"] or {}
                    T.set_comment(ws0, name, c.get("id"), status=c.get("status"))
                    what = "comment-status"
                elif "comment_delete" in body:
                    T.set_comment(ws0, name, body["comment_delete"], delete=True)
                    what = "comment-delete"
                elif "restore" in body:
                    Hist.restore(os.path.join(ws0, "templates", name), body["restore"], actor, via)
                    what = "restore"
                elif body.get("reset"):
                    T.reset_template(ws0, name)
                    what = "reset"
                else:
                    return self._deny(400, "nothing to do")
            except (ValueError, FileExistsError) as e:
                return self._deny(400, str(e))
            if guard:
                guard.audit(who, "template-" + what, name)
            td = os.path.join(ws0, "templates", name)
            self._json({"template": T.get_template(ws0, name), "comments": T.comments(ws0, name), "history": Hist.listing(td, 40) if os.path.isdir(td) else [],
                        "can": {"edit": self._level() >= 3, "comment": self._level() >= 2}})

        def _connections_post(self):
            """An admin disconnects an agent that signed in."""
            if not self._allow(None, 4, "connections"):
                return
            try:
                body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
                if body.get("revoke_token"):
                    guard.revoke_token(body["revoke_token"])
                    guard.audit(self.ident, "token-revoke", str(body["revoke_token"]))
                else:
                    guard.oauth.revoke(body.get("revoke"))
                    guard.audit(self.ident, "oauth-revoke", str(body.get("revoke")))
            except (ValueError, KeyError, AttributeError) as e:
                return self._json({"error": str(e).strip("'")}, 400)
            self._json({"connections": guard.oauth.connections() if guard.oauth else [], "tokens": guard.token_listing()})

        def _new(self):
            """Create a deck, doc or other item from a template. Needs the editor role."""
            if not self._allow(None, 3, "create"):
                return
            try:
                from . import doctemplates as T, history
                import re as _re
                b = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
                title = str(b.get("title") or "").strip()
                if not title:
                    raise ValueError("give it a title")
                base = _re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:40] or "new"
                name, n = base, 2
                while os.path.exists(os.path.join(root, name)):
                    name, n = f"{base}-{n}", n + 1
                with _LOCK:
                    folder, t = T.create(os.path.dirname(os.path.abspath(root)), root, str(b.get("template") or "deck-blank"), name, title)
                    who = self._who()
                    history.record(folder, who.actor, who.kind, "created", f"Created from template {b.get('template') or 'deck-blank'}")
                openf = {"deck": "deck.html", "doc": "doc.html", "sheet": "sheet.html"}.get(t["kind"])
                out, code = {"ok": True, "id": name, "open": f"{name}/{openf}" if openf else None}, 200
            except (ValueError, FileExistsError, KeyError) as e:
                out, code = {"error": str(e).strip("'") or type(e).__name__}, 400
            if guard:
                guard.audit(self.ident, "create", out.get("id", ""), code == 200, "" if code == 200 else out.get("error", ""))
            self._json(out, code)

        def _users_post(self):
            if not self._allow(None, 4, "manage people"):
                return
            try:
                b = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
                if b.get("remove"):
                    guard.users.remove(b["remove"])
                    guard.audit(self.ident, "user-removed", b["remove"])
                else:
                    guard.users.set(b.get("email"), b.get("role"), b.get("decks"), by=self._who().actor)
                    guard.audit(self.ident, "user-set", str(b.get("email")), True, str(b.get("role")))
            except (ValueError, KeyError) as e:
                return self._json({"error": str(e).strip("'")}, 400)
            self._json({"users": guard.users.listing()})

        def _restore(self, deck):
            if not self._allow(deck, 3, "restore"):
                return
            folder = os.path.join(root, deck)
            if not _is_item(folder):
                return self._deny(404, "no such deck")
            try:
                eid = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))["id"]
                who = self._who()
                with _LOCK:
                    out = Hist.restore(folder, eid, who.actor, who.kind)
            except (ValueError, KeyError) as e:
                return self._json({"error": str(e).strip("'")}, 409)
            if guard:
                guard.audit(self.ident, "restore", deck, True, eid)
            self._json(out)

        def _mcp(self):
            ident = self._gate(mcp=True) if guard else None
            if guard and not ident:
                return
            n = int(self.headers.get("Content-Length", 0))
            if n > 8_000_000:
                return self._deny(413, "too large")
            try:
                msg = json.loads(self.rfile.read(n))
            except ValueError:
                return self._deny(400, "parse error")
            msgs = msg if isinstance(msg, list) else [msg]
            out = [r for r in (mcp_server.handle(m, ident) for m in msgs) if r is not None]
            if not out:
                self.send_response(202)
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            body = json.dumps(out if isinstance(msg, list) else out[0], ensure_ascii=False).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def send_response(self, code, message=None):
            self._status = code
            super().send_response(code, message)

        def end_headers(self):
            p = self.path.split("?", 1)
            if getattr(self, "_status", 0) == 200 and len(p) == 2 and "v=" in p[1] and p[0].rsplit("/", 1)[-1].startswith("thumb-") and p[0].endswith(".png"):
                # a cover picture asked for by version: a changed item gets a new version, so this one can be kept for good (still private to the browser)
                self.send_header("Cache-Control", "private, max-age=31536000, immutable")
            else:
                self.send_header("Cache-Control", "no-store")
            if guard:
                self.send_header("X-Content-Type-Options", "nosniff")
                self.send_header("Referrer-Policy", "no-referrer")
                self.send_header("X-Frame-Options", "DENY")
            super().end_headers()
    return H


def serve(root, port=None, open_browser=False):
    """Serve one deck or a folder of decks. With no port, use 8765 or the next free one."""
    import socket
    import webbrowser
    root = os.path.abspath(root)
    explicit = port is not None
    port = port or 8765

    def free(p):
        with socket.socket() as s:
            return s.connect_ex(("127.0.0.1", p)) != 0

    if not free(port):
        if explicit:
            print(f"error: port {port} is already in use; pick another with --port")
            return
        while not free(port):
            port += 1
    is_deck = os.path.isfile(os.path.join(root, "deck.json")) or os.path.isfile(os.path.join(root, "doc.json"))
    url = f"http://localhost:{port}/" + (("doc.html" if os.path.isfile(os.path.join(root, "doc.json")) else "deck.html") if is_deck else "")
    print(f"{'Deck' if is_deck else 'Library'}: {url}   (Ctrl+C to stop)")
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", port), make_handler(root, library=not is_deck))
    if open_browser:
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
