"""studio init: make a folder ready for decks and for an agent to work in."""
import os
import shutil

HERE = os.path.dirname(os.path.abspath(__file__))


def _copy(src, dst, made, skipped, root):
    rel = os.path.relpath(dst, root)
    if os.path.exists(dst):
        skipped.append(rel)
        return
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    shutil.copyfile(src, dst)
    made.append(rel)


def init(folder="."):
    """Create decks/, the agent instructions and a Claude skill in `folder`. Never overwrites an existing file."""
    root = os.path.abspath(folder)
    os.makedirs(os.path.join(root, "decks"), exist_ok=True)
    made, skipped = [], []
    _copy(os.path.join(HERE, "AGENTS.md"), os.path.join(root, "AGENTS.md"), made, skipped, root)
    _copy(os.path.join(HERE, "templates", "CLAUDE.md"), os.path.join(root, "CLAUDE.md"), made, skipped, root)
    _copy(os.path.join(HERE, "templates", "SKILL.md"), os.path.join(root, ".claude", "skills", "studio", "SKILL.md"), made, skipped, root)
    _copy(os.path.join(HERE, "examples", "gallery", "deck.json"), os.path.join(root, "decks", "gallery", "deck.json"), made, skipped, root)
    for name, fn in (("quarterly-review", "deck.json"), ("product-memo", "doc.json"), ("runway-model", "sheet.json")):   # one fictional sample each of a deck, a doc and a sheet
        _copy(os.path.join(HERE, "examples", name, fn), os.path.join(root, "decks", name, fn), made, skipped, root)
    gallery = os.path.join(root, "decks", "gallery")
    if os.path.exists(os.path.join(gallery, "deck.json")) and not os.path.exists(os.path.join(gallery, "deck.html")):
        from . import build as B
        B.build(gallery)
        made.append(os.path.join("decks", "gallery", "deck.html"))
    from . import build as B, docs as D, sheet as SH
    for name, mod in (("quarterly-review", B), ("product-memo", D), ("runway-model", SH)):
        folder = os.path.join(root, "decks", name)
        if os.path.exists(folder) and not any(f.endswith(".html") for f in os.listdir(folder)):
            try:
                mod.build(folder)
                made.append(os.path.join("decks", name, "(built)"))
            except Exception as e:  # noqa: BLE001  (a sample that will not build must not stop init)
                skipped.append(f"decks/{name} (not built: {e})")
    from . import update as U
    U.record_files(root)   # so `studio update` can tell an unedited instruction file from one you changed
    return root, made, skipped
