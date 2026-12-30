"""Pictures added in the browser: checked, given a safe name and kept in the item's assets folder."""
import hashlib
import os
import re

MAX_BYTES = 15 * 1024 * 1024
# The three kinds the browser, Word and PowerPoint exports all read. The page turns anything else into a PNG first. SVG is refused: it can hold a script.
KINDS = ((b"\x89PNG\r\n\x1a\n", ".png"), (b"\xff\xd8\xff", ".jpg"), (b"GIF87a", ".gif"), (b"GIF89a", ".gif"))


class UploadError(ValueError):
    pass


def save_image(folder, name, data):
    """Write the picture and return its file name inside assets/. The same picture twice gives the same file."""
    if not data:
        raise UploadError("the picture is empty")
    if len(data) > MAX_BYTES:
        raise UploadError("pictures can be up to 15 MB")
    ext = next((e for magic, e in KINDS if data.startswith(magic)), None)
    if not ext:
        raise UploadError("use a PNG, JPEG or GIF picture")
    stem = re.sub(r"[^a-z0-9]+", "-", os.path.splitext(str(name or ""))[0].lower()).strip("-")[:40].strip("-") or "image"
    out = f"{stem}-{hashlib.sha256(data).hexdigest()[:8]}{ext}"
    assets = os.path.join(folder, "assets")
    os.makedirs(assets, exist_ok=True)
    path = os.path.join(assets, out)
    if not os.path.exists(path):
        with open(path + ".tmp", "wb") as f:
            f.write(data)
        os.replace(path + ".tmp", path)
        from .security import keep_owner
        keep_owner(path)
    return out
