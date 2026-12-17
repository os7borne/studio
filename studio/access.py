"""Who may do what, per person and per deck.

Cloudflare Access proves who someone is (their email). This file decides what they may do once in.
  viewer     open decks and read them
  commenter  viewer, plus leave and reply to comments
  editor     commenter, plus edit text, change slides, restore versions
  admin      editor, plus manage people (and see every deck)
A person has one role everywhere, and can be given a different role (or "none") for particular decks.
Someone who passes Cloudflare Access but is not listed here gets nothing. Stored in <workspace>/.studio/users.json.
Agents use scoped tokens instead: a write token acts as an editor on every deck, a read token as a viewer.
"""
import json
import os
import re
import threading
import time

ROLES = ("viewer", "commenter", "editor", "admin")
RANK = {"none": 0, "viewer": 1, "commenter": 2, "editor": 3, "admin": 4}
EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_LOCK = threading.Lock()


class Directory:
    def __init__(self, workspace, bootstrap_admins=()):
        self.path = os.path.join(os.path.abspath(workspace), ".studio", "users.json")
        self.bootstrap = {e.strip().lower() for e in bootstrap_admins if e.strip()}

    def _load(self):
        try:
            with open(self.path, encoding="utf-8") as f:
                return json.load(f).get("users", {})
        except (OSError, ValueError):
            return {}

    def _save(self, users):
        os.makedirs(os.path.dirname(self.path), mode=0o700, exist_ok=True)
        tmp = self.path + ".tmp"
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump({"users": users}, f, indent=1)
        os.replace(tmp, self.path)
        from .security import keep_owner
        keep_owner(self.path)

    def get(self, email):
        email = (email or "").strip().lower()
        u = self._load().get(email)
        if u:
            return u
        if email in self.bootstrap:  # an admin named in the server's settings can always get in, so nobody is locked out
            return {"role": "admin", "decks": {}, "bootstrap": True}
        return None

    def listing(self):
        users = self._load()
        for e in self.bootstrap:
            users.setdefault(e, {"role": "admin", "decks": {}, "bootstrap": True})
        return [{"email": e, **u} for e, u in sorted(users.items())]

    def set(self, email, role, decks=None, by=""):
        email = (email or "").strip().lower()
        if not EMAIL.match(email):
            raise ValueError("that does not look like an email address")
        if role not in ROLES:
            raise ValueError("role must be one of " + ", ".join(ROLES))
        decks = {k: v for k, v in (decks or {}).items() if v in ROLES + ("none",) and k and not k.startswith(".")}
        with _LOCK:
            users = self._load()
            if role != "admin" and users.get(email, {}).get("role") == "admin" and sum(1 for u in users.values() if u["role"] == "admin") + len(self.bootstrap - set(users)) <= 1:
                raise ValueError("there must be at least one admin")
            old = users.get(email, {})
            users[email] = {"role": role, "decks": decks, "added": old.get("added") or time.strftime("%Y-%m-%d"), "by": old.get("by") or by}
            self._save(users)

    def remove(self, email):
        email = (email or "").strip().lower()
        with _LOCK:
            users = self._load()
            if email not in users:
                raise ValueError("no such person")
            if users[email]["role"] == "admin" and sum(1 for u in users.values() if u["role"] == "admin") + len(self.bootstrap - set(users)) <= 1:
                raise ValueError("there must be at least one admin")
            del users[email]
            self._save(users)


def level(role, decks, deck):
    """The numeric level of a person with this role for one deck (deck None = their role everywhere)."""
    if deck and decks and deck in decks:
        return RANK.get(decks[deck], 0) if role != "admin" else RANK["admin"]
    return RANK.get(role, 0)
