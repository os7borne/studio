"""Command line: studio <command> ...   (or python3 -m studio <command> ...)

  init [folder]                   set up a workspace: decks/, AGENTS.md, CLAUDE.md, a Claude skill, a sample deck
  open [deck-or-decks-dir] [--port N] [--no-browser]
                                  start the library (or one deck) and open it in your browser

  new <name> [--title T] [--sections "A,B,C"] [--theme default]
                                  create a starter deck in decks/<name>/ (or at the path given)
  new-doc <name> [--title T] [--template doc-blank|memo|research-note|report]
                                  create an A4 doc in decks/<name>/ (doc.json, built to doc.html); build and check work on docs too
  guide                           print AGENTS.md: how an agent goes from a brief to a deck
  build <deck-dir> [--out file]   build deck.html from deck.json
  check <deck-dir> [--static|--render] [--json] [--strict]
                                  find problems: structure, links, assets, sources, chart data, overflow, type scale
  export <deck-dir> [--out f] [--view] [--comments]
                                  deck.html with saved edits baked in; --view = present only, no editing
  import <deck-dir> <changes.json>
                                  merge a downloaded changes file into edits.json and comments.json
  slides <deck-dir> move|dup|delete|add ...
                                  change slide order: move ID --after ID | --before ID; dup ID; delete ID; add --after ID [--title T]
  serve <dir> [port]              serve one deck, or a folder of decks as a searchable library (open /);
                                  edits and comments save to the deck folder
  library <dir> [--out file]      write a static studio.html listing everything in <dir>
  mcp [--http] [--host H] [--port N] [--token T] [--workspace DIR]
                                  MCP server for agents: stdio by default, or HTTP at /mcp (token required off localhost)
  host --cf-team T --cf-aud A [--workspace DIR] [--port N]
                                  library, editor and /mcp for hosting online, behind Cloudflare Access (see deploy/DEPLOY.md)
  token add <name> [--scope read|write] | list | revoke <name>
                                  bearer tokens for agents (stored hashed; shown once)
  user add EMAIL [--role viewer|commenter|editor|admin] [--decks deck=role,...] | list | remove EMAIL
                                  who may do what once signed in (roles; per-deck overrides)
  update [--check] [--json] [--yes] [--auto on|off|ask] [--checks on|off] [--snooze] [--workspace DIR]
                                  check for a newer release and install it (agents: see AGENTS.md); --check only reads
  layouts                         list the available layouts and their props
  blocks                          list the available blocks (the pieces slides are made of)
"""
import json
import os
import sys

from . import build as B, layouts


def main(argv):
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    cmd = argv[0]
    if cmd == "--version":
        from . import __version__
        print(f"studio {__version__}")
        return 0
    if cmd == "update":
        from . import update as U
        a, ws, i = argv[1:], os.getcwd(), 0
        if "--workspace" in a:
            ws = os.path.abspath(a[a.index("--workspace") + 1])
        for opt in ("auto", "checks"):
            if "--" + opt in a:
                v = a[a.index("--" + opt) + 1]
                if v not in (("on", "off", "ask") if opt == "auto" else ("on", "off")):
                    print(f"--{opt} takes {'on, off or ask' if opt == 'auto' else 'on or off'}")
                    return 2
                U.set_option(ws, opt, v)
                print(f"{'automatic updates' if opt == 'auto' else 'the daily update check'}: {v}")
                return 0
        if "--snooze" in a:
            U.set_option(ws, "snooze")
            print("ok, will not ask again for 3 days")
            return 0
        if "--finish" in a:
            return U.finish(ws, a[a.index("--finish") + 1])
        if "--check" in a:
            info = U.check(ws, force="--force" in a)
            if "--json" in a:
                print(json.dumps(info))
            elif info["status"] == "available":
                print(f"studio {info['latest']} is available (you have {info['current']}).\n{info['notes']}\nRun: studio update --yes")
            else:
                print({"current": f"studio {info['current']} is up to date.", "disabled": "update checks are off (studio update --checks on).",
                       "unknown": "could not check (offline, or no release published yet)."}[info["status"]])
            return 0
        if "--yes" not in a:
            info = U.check(ws, force=True)
            if info["status"] != "available":
                print("studio is up to date." if info["status"] == "current" else "could not check (offline, or no release published yet).")
                return 0
            print(f"studio {info['latest']} is available (you have {info['current']}).\n{info['notes']}")
            if not sys.stdin.isatty():
                print("Run with --yes to install it.")
                return 1
            if input("Install it now? [y/N] ").strip().lower() not in ("y", "yes"):
                return 0
        return U.apply(ws)
    if cmd == "init":
        from .workspace import init
        root, made, skipped = init(argv[1] if len(argv) > 1 else ".")
        print(f"workspace ready: {root}")
        for m in made:
            print("  created", m)
        for m in skipped:
            print("  kept existing", m)
        print("next: studio open     (see and edit your decks)\n      studio new <name>  (start a deck), or ask your agent to build one from a brief")
        return 0
    if cmd == "open":
        from .serve import serve
        rest, skip = [], False
        for x in argv[1:]:
            if skip:
                skip = False
            elif x == "--port":
                skip = True
            elif not x.startswith("--"):
                rest.append(x)
        a = rest
        target = a[0] if a else ("decks" if os.path.isdir("decks") else None)
        if not target or not os.path.isdir(target):
            print("no decks folder here. Run `studio init` first, or give the folder: studio open <folder>")
            return 1
        serve(target, int(argv[argv.index("--port") + 1]) if "--port" in argv else None, open_browser="--no-browser" not in argv)
        return 0
    if cmd == "new":
        from .scaffold import scaffold
        opt = lambda k, d=None: argv[argv.index(k) + 1] if k in argv else d
        if len(argv) < 2 or argv[1].startswith("--"):
            print("usage: studio new <name> [--title T] [--sections \"A,B,C\"] [--theme default]")
            return 2
        try:
            secs = [x.strip() for x in opt("--sections").split(",") if x.strip()] if opt("--sections") else None
            folder = scaffold(argv[1], opt("--title"), secs, opt("--theme", "default"))
        except (FileExistsError, ValueError) as e:
            print("error:", e)
            return 1
        print(f"created {folder}/  (deck.json, assets/, deck.html)\nnext: edit {folder}/deck.json, then studio check {folder}\n      studio open {folder}")
        return 0
    if cmd == "new-doc":
        from . import docs as DC
        opt = lambda k, d=None: argv[argv.index(k) + 1] if k in argv else d
        if len(argv) < 2 or argv[1].startswith("--"):
            print("usage: studio new-doc <name> [--title T] [--template doc-blank|memo|research-note|report]")
            return 2
        parent, name = os.path.split(argv[1].rstrip("/"))
        try:
            folder = DC.scaffold(name, opt("--title"), parent or ("decks" if os.path.isdir("decks") else "."), opt("--template", "doc-blank"))
        except (FileExistsError, ValueError) as e:
            print("error:", e)
            return 1
        print(f"created {folder}/  (doc.json, doc.html)\nnext: edit {folder}/doc.json, then studio check {folder}\n      studio open")
        return 0
    if cmd == "export":
        from . import changes as C
        out = argv[argv.index("--out") + 1] if "--out" in argv else os.path.join(argv[1], ("deck-view" if "--view" in argv else "deck-export") + ".html")
        open(out, "w", encoding="utf-8").write(C.export_html(argv[1], "--view" in argv, "--comments" in argv))
        print(f"exported -> {out}  (edits baked in{', view only' if '--view' in argv else ''}; assets/ must travel with it until Phase 4)")
        return 0
    if cmd == "import":
        from . import changes as C
        try:
            n = C.merge_into(argv[1], json.load(open(argv[2], encoding="utf-8")))
        except (OSError, ValueError) as e:
            print("error:", e)
            return 1
        B.build(argv[1])
        print(f"imported {n['edits']} edit(s) and {n['comments']} comment(s) into {argv[1]}")
        return 0
    if cmd == "slides":
        from . import structure as S
        a = argv[2:]
        opt = lambda k: a[a.index(k) + 1] if k in a else None
        try:
            op = {"move": {"op": "move", "id": a[1], "after" if "--after" in a else "before": opt("--after") or opt("--before")},
                  "dup": {"op": "dup", "id": a[1] if len(a) > 1 else None}, "delete": {"op": "delete", "id": a[1] if len(a) > 1 else None},
                  "add": {"op": "add", "after": opt("--after"), "title": opt("--title")}}[a[0]]
            out = S.apply(argv[1], [op])
        except (S.OpError, KeyError, IndexError) as e:
            print("error:", e if isinstance(e, S.OpError) else "usage: slides <deck-dir> move ID --after ID | dup ID | delete ID | add --after ID [--title T]")
            return 1
        print("slide order:", ", ".join(out["slides"]))
        return 0
    if cmd == "library":
        from . import library as L
        out = L.write_static(argv[1], argv[argv.index("--out") + 1] if "--out" in argv else None)
        print(f"library -> {out}")
        return 0
    if cmd == "guide":
        print(open(os.path.join(os.path.dirname(__file__), "AGENTS.md"), encoding="utf-8").read())
        return 0
    if cmd == "build" and os.path.isfile(os.path.join(argv[1], "sheet.json")):
        from . import sheet as SH
        n, path = SH.build(argv[1])
        print(f"{n} cells -> {path}")
        return 0
    if cmd == "build" and os.path.isfile(os.path.join(argv[1], "doc.json")):
        from . import docs as DC
        n, path = DC.build(argv[1])
        print(f"{n} blocks -> {path}")
        return 0
    if cmd == "check" and os.path.isfile(os.path.join(argv[1], "doc.json")):
        from . import docs as DC
        r = DC.check(argv[1])
        for f in r["findings"]:
            print(f'  {f["severity"]:5}  [{f["rule"]}] {f["block"]}: {f["message"]}')
        print(f'{r["counts"]["error"]} error(s), {r["counts"]["warn"]} warning(s), {r["counts"]["info"]} note(s)')
        return 1 if r["counts"]["error"] or ("--strict" in argv and r["counts"]["warn"]) else 0
    if cmd == "build":
        out = argv[argv.index("--out") + 1] if "--out" in argv else None
        n, path = B.build(argv[1], out)
        print(f"{n} slides -> {path}")
        return 0
    if cmd == "check":
        from . import check as K
        mode = "static" if "--static" in argv else "render" if "--render" in argv else "auto"
        findings, r, how = K.run(argv[1], mode)
        print(K.report(findings, r, how, "--json" in argv))
        bad = {"error"} | ({"warn"} if "--strict" in argv else set())
        return 1 if any(f["severity"] in bad for f in findings) else 0
    if cmd == "host":
        from .host import host_main
        return host_main(argv[1:])
    if cmd == "token":
        from .host import token_main
        return token_main(argv[1:])
    if cmd == "user":
        from .host import user_main
        return user_main(argv[1:])
    if cmd == "mcp":
        from .mcp import main as mcp_main
        return mcp_main(argv[1:])
    if cmd == "serve":
        from .serve import serve
        serve(argv[1], int(argv[2]) if len(argv) > 2 else None)
        return 0
    if cmd == "blocks":
        from . import blocks as K
        for name, b in sorted(K.BLOCKS.items(), key=lambda x: (x[1]["group"], x[0])):
            print(f"\n{name}  [{b['group']}]\n  {b['doc']}")
            if b["props"]:
                print("  props: " + json.dumps(b["props"], ensure_ascii=False))
        return 0
    if cmd == "layouts":
        for name, l in sorted(layouts.LAYOUTS.items()):
            print(f"\n{name}  [{l['kind']}]\n  {l['doc']}")
            if l["props"]:
                print("  props: " + json.dumps(l["props"], ensure_ascii=False))
        return 0
    print(f"unknown command '{cmd}'\n{__doc__}")
    return 2


def cli():
    try:
        sys.exit(main(sys.argv[1:]))
    except KeyboardInterrupt:
        sys.exit(130)


if __name__ == "__main__":
    cli()
