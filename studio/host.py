"""studio host: run the library, the deck editor and the MCP endpoint for hosting online, behind Cloudflare Access.

    studio host --workspace /srv/studio --cf-team myteam --cf-aud <Access application AUD tag> [--port 8780]
    studio token add claude-code --scope write      (prints the token once)
    studio token list | revoke NAME

It listens on 127.0.0.1 only, so the one way in is the Cloudflare Tunnel on the same machine. It refuses to start without
Cloudflare Access settings and at least one token (the MCP endpoint needs one). See deploy/DEPLOY.md.
"""
import http.server
import os
import sys

from .mcp import Server
from .security import Guard
from .serve import make_handler


def opt(argv, k, env=None, default=None):
    if k in argv and argv.index(k) + 1 < len(argv):
        return argv[argv.index(k) + 1]
    return (os.environ.get(env) if env else None) or default


def host_main(argv):
    ws = os.path.abspath(opt(argv, "--workspace", "STUDIO_WORKSPACE", "."))
    team, aud = opt(argv, "--cf-team", "STUDIO_CF_TEAM"), opt(argv, "--cf-aud", "STUDIO_CF_AUD")
    guard = Guard(ws, team, aud, jwks_url=os.environ.get("STUDIO_CF_JWKS_URL"), issuer=os.environ.get("STUDIO_CF_ISSUER"),
                  admins=opt(argv, "--admins", "STUDIO_ADMINS", "").split(","))
    public = (opt(argv, "--public-url", "STUDIO_PUBLIC_URL") or "").rstrip("/")
    if public:
        if not public.startswith("https://"):
            print("studio host will not start: --public-url must be the https address people use, e.g. https://studio.example.com", file=sys.stderr)
            return 1
        from .oauth import OAuth
        guard.oauth = OAuth(guard, public)  # agents may sign in with a browser instead of pasting tokens
    problems = []
    if not guard.cf_required:
        problems.append("Cloudflare Access is not set up: pass --cf-team and --cf-aud (or STUDIO_CF_TEAM and STUDIO_CF_AUD). It is how people log in. For local use run `studio open`.")
    if not guard.tokens() and not guard.oauth:
        problems.append("agents have no way in: set STUDIO_PUBLIC_URL so they can sign in with a browser, or run `studio token add <name> --scope write`")
    bind = opt(argv, "--bind", None, "127.0.0.1")
    if bind not in ("127.0.0.1", "localhost", "::1") and "--allow-public-bind" not in argv:
        problems.append(f"refusing to listen on {bind}: keep it on 127.0.0.1 and reach it through the tunnel (or pass --allow-public-bind if a firewall already limits it)")
    decks = os.path.join(ws, "decks")
    if not os.path.isdir(decks):
        problems.append(f"{decks} does not exist: run `studio init {ws}` first")
    if not guard.users.listing():
        problems.append("nobody is allowed in yet: run `studio user add you@example.com --role admin` (or set STUDIO_ADMINS)")
    if problems:
        print("studio host will not start:\n  - " + "\n  - ".join(problems), file=sys.stderr)
        return 1
    from . import history
    for n in os.listdir(decks):  # give every deck a first version, so the state before tracking can be restored
        if (os.path.isfile(os.path.join(decks, n, "deck.json")) or os.path.isfile(os.path.join(decks, n, "doc.json"))) and not n.startswith("."):
            history.ensure_baseline(os.path.join(decks, n))
    port = int(opt(argv, "--port", "STUDIO_PORT", "8780"))
    srv = http.server.ThreadingHTTPServer((bind, port), make_handler(decks, library=True, guard=guard, mcp_server=Server(ws, guard=guard), quiet=True))
    print(f"studio host on http://{bind}:{port}  workspace {ws}\n  library and editor: Cloudflare Access login ({team})\n  MCP: POST /mcp with Access + bearer token", file=sys.stderr)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


def token_main(argv):
    ws = os.path.abspath(opt(argv, "--workspace", "STUDIO_WORKSPACE", "."))
    g = Guard(ws)
    sub = argv[0] if argv else "list"
    try:
        if sub == "add":
            if len(argv) < 2 or argv[1].startswith("--"):
                print("usage: studio token add <name> [--scope read|write]")
                return 2
            tok = g.add_token(argv[1], opt(argv, "--scope", None, "read"))
            print(f"token for '{argv[1]}' ({opt(argv, '--scope', None, 'read')}). It is shown once; store it now:\n\n  {tok}\n")
        elif sub == "list":
            for t in g.tokens():
                print(f"{t['name']:24} {t['scope']:6} created {t['created']}")
            if not g.tokens():
                print("no tokens yet")
        elif sub == "revoke" and len(argv) > 1:
            g.revoke_token(argv[1])
            print(f"revoked '{argv[1]}'")
        else:
            print("usage: studio token add <name> [--scope read|write] | list | revoke <name>   [--workspace DIR]")
            return 2
    except ValueError as e:
        print("error:", e)
        return 1
    return 0


def user_main(argv):
    ws = os.path.abspath(opt(argv, "--workspace", "STUDIO_WORKSPACE", "."))
    g = Guard(ws, admins=opt(argv, "--admins", "STUDIO_ADMINS", "").split(","))
    sub = argv[0] if argv else "list"
    try:
        if sub in ("add", "set") and len(argv) > 1 and not argv[1].startswith("--"):
            decks = {}
            for x in (opt(argv, "--decks", None, "") or "").split(","):  # --decks quarterly=viewer,gallery=none
                if "=" in x:
                    k, v = x.split("=", 1)
                    decks[k.strip()] = v.strip()
            g.users.set(argv[1], opt(argv, "--role", None, "viewer"), decks, by="cli")
            print(f"{argv[1].lower()} is now {opt(argv, '--role', None, 'viewer')}" + (f" (decks: {decks})" if decks else ""))
        elif sub == "list":
            for u in g.users.listing():
                print(f"{u['email']:36} {u['role']:10} {u.get('decks') or ''}")
            if not g.users.listing():
                print("nobody yet")
        elif sub == "remove" and len(argv) > 1:
            g.users.remove(argv[1])
            print(f"removed {argv[1]}")
        else:
            print("usage: studio user add EMAIL [--role viewer|commenter|editor|admin] [--decks deck=role,deck=none] | list | remove EMAIL   [--workspace DIR]")
            return 2
    except ValueError as e:
        print("error:", e)
        return 1
    return 0
