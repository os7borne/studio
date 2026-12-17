"""Who changed what, and a version to go back to.

Each deck keeps <deck>/.history/log.jsonl (one JSON object per change) and, for changes to the deck itself, a compressed copy of
deck.json, edits.json and sources.json taken right after the change. Comments are logged but not versioned (they are a conversation,
not content). Text edits made in the browser are merged into one entry while the same person keeps editing (10 minutes).

An entry: {id, ts, actor, via, action, detail, n, snap}
  via   person | agent | system
  snap  true when a copy of the deck exists for this entry, so it can be restored
Restoring first saves the current state as its own entry, so a restore can itself be undone.
"""
import gzip
import json
import os
import shutil
import threading
import time

SNAP_FILES = ("deck.json", "doc.json", "sheet.json", "edits.json", "sources.json")
MAIN = ("deck.json", "doc.json", "sheet.json")
KEEP_SNAPSHOTS = 80
MERGE_SECONDS = 600
_LOCK = threading.RLock()


def _dir(folder):
    return os.path.join(folder, ".history")


def _log_path(folder):
    return os.path.join(_dir(folder), "log.jsonl")


def entries(folder):
    try:
        with open(_log_path(folder), encoding="utf-8") as f:
            return [json.loads(line) for line in f if line.strip()]
    except OSError:
        return []


def _write_log(folder, items):
    os.makedirs(_dir(folder), exist_ok=True)
    tmp = _log_path(folder) + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        for e in items:
            f.write(json.dumps(e, ensure_ascii=False) + "\n")
    os.replace(tmp, _log_path(folder))


def _names(folder):
    """What a version keeps: for a deck or doc its json files; for a template its details, instructions and starter files."""
    if os.path.isfile(os.path.join(folder, "template.json")):
        out = ["template.json", "instructions.md"]
        sd = os.path.join(folder, "starter")
        for base, _, fs in os.walk(sd):
            for f in fs:
                out.append(os.path.relpath(os.path.join(base, f), folder))
        return out
    return list(SNAP_FILES)


def _snapshot(folder, eid):
    d = os.path.join(_dir(folder), eid)
    os.makedirs(d, exist_ok=True)
    for name in _names(folder):
        p = os.path.join(folder, name)
        if os.path.isfile(p):
            os.makedirs(os.path.dirname(os.path.join(d, name)), exist_ok=True)
            with open(p, "rb") as f, gzip.open(os.path.join(d, name + ".gz"), "wb") as g:
                g.write(f.read())


def _prune(folder, items):
    """Keep the newest KEEP_SNAPSHOTS copies; older entries stay in the log with snap=false."""
    have = [e for e in items if e.get("snap")]
    for e in have[:-KEEP_SNAPSHOTS]:
        d = os.path.join(_dir(folder), e["id"])
        if os.path.isdir(d):
            shutil.rmtree(d, ignore_errors=True)
        e["snap"] = False


def record(folder, actor, via, action, detail="", snap=True, merge=False):
    """Log one change. snap=True keeps a copy of the deck as it is now. merge=True folds into the previous entry when it is the
    same person and action within ten minutes (used for browser saves, which happen every few seconds)."""
    with _LOCK:
        items = entries(folder)
        now = time.time()
        last = items[-1] if items else None
        if merge and last and last["actor"] == actor and last["action"] == action and now - last["ts"] < MERGE_SECONDS and bool(last.get("snap")) == snap:
            last["ts"], last["n"] = now, last.get("n", 1) + 1
            if detail:
                last["detail"] = detail
            if snap:
                _snapshot(folder, last["id"])
            _write_log(folder, items)
            return last
        eid = time.strftime("%Y%m%d-%H%M%S", time.gmtime(now)) + "-" + os.urandom(2).hex()
        e = {"id": eid, "ts": now, "actor": actor, "via": via, "action": action, "detail": detail[:300], "n": 1, "snap": bool(snap)}
        if snap:
            _snapshot(folder, eid)
        items.append(e)
        _prune(folder, items)
        _write_log(folder, items)
        return e


def ensure_baseline(folder):
    """Give a deck that predates tracking a first version to go back to. Who made it is not known, so it says so."""
    with _LOCK:
        if not entries(folder) and any(os.path.isfile(os.path.join(folder, m)) for m in MAIN + ("template.json",)):
            record(folder, "unknown", "system", "baseline", "The deck as it was when history started")


def summary(folder):
    """For the library: who created it, the latest change, how many versions."""
    items = entries(folder)
    created = next((e for e in items if e["action"] == "created"), None)
    content = [e for e in items if e["action"] not in ("comment", "baseline")]
    last = content[-1] if content else None
    cm = next((e for e in reversed(items) if e["action"] == "comment"), None)
    return {"created": _brief(created), "last": _brief(last), "last_comment": _brief(cm), "versions": sum(1 for e in items if e.get("snap"))}


def _brief(e):
    return {"actor": e["actor"], "via": e["via"], "ts": e["ts"], "action": e["action"], "detail": e.get("detail", "")} if e else None


def listing(folder, limit=60):
    items = entries(folder)
    return list(reversed(items))[:limit]


def _rebuild(folder):
    if os.path.isfile(os.path.join(folder, "sheet.json")):
        from . import sheet
        return sheet.build(folder)
    if os.path.isfile(os.path.join(folder, "doc.json")):
        from . import docs
        return docs.build(folder)
    from . import build as B
    return B.build(folder)


def restore(folder, eid, actor, via="person"):
    """Put deck.json, edits.json and sources.json back to how they were after entry eid, and rebuild."""
    with _LOCK:
        items = entries(folder)
        e = next((x for x in items if x["id"] == eid), None)
        if not e or not e.get("snap"):
            raise ValueError("that version is no longer stored")
        d = os.path.join(_dir(folder), eid)
        loaded = {}
        for base, _, fs in os.walk(d):
            for fn in fs:
                if fn.endswith(".gz"):
                    with gzip.open(os.path.join(base, fn), "rb") as g:
                        loaded[os.path.relpath(os.path.join(base, fn), d)[:-3]] = g.read()
        main = next((m for m in MAIN + ("template.json",) if m in loaded), None)
        if not main:
            raise ValueError("that version has no deck.json, doc.json or template.json")
        is_tpl = main == "template.json"
        json.loads(loaded[main])
        record(folder, actor, via, "before-restore", f"Saved before going back to {time.strftime('%d %b %H:%M', time.gmtime(e['ts']))} UTC")
        for name, data in loaded.items():
            os.makedirs(os.path.dirname(os.path.join(folder, name)), exist_ok=True)
            tmp = os.path.join(folder, name + ".tmp")
            with open(tmp, "wb") as f:
                f.write(data)
            os.replace(tmp, os.path.join(folder, name))
        if is_tpl:  # starter files that did not exist in that version go away
            for name in _names(folder):
                if name not in loaded and name.startswith("starter"):
                    try:
                        os.remove(os.path.join(folder, name))
                    except OSError:
                        pass
            record(folder, actor, via, "restore", f"Went back to the version from {time.strftime('%d %b %H:%M', time.gmtime(e['ts']))} UTC by {e['actor']}")
            return {"ok": True}
        try:
            n, _ = _rebuild(folder)
        except Exception:  # put back what was there, so a bad version cannot leave the deck unbuildable
            last = entries(folder)[-1]
            restore_files = os.path.join(_dir(folder), last["id"])
            for name in SNAP_FILES:
                p = os.path.join(restore_files, name + ".gz")
                if os.path.isfile(p):
                    with gzip.open(p, "rb") as g, open(os.path.join(folder, name), "wb") as f:
                        f.write(g.read())
            raise
        record(folder, actor, via, "restore", f"Went back to the version from {time.strftime('%d %b %H:%M', time.gmtime(e['ts']))} UTC by {e['actor']}")
        return {"ok": True, "slides": n}
