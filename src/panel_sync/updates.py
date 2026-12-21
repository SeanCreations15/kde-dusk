"""User-local stable releases for the installed Dusk Settings zipapp."""

import hashlib
import json
import os
import re
import shutil
import sys
import time
import urllib.request
import zipfile
from pathlib import Path
from panel_sync.state import exclusive_lock

VERSION = "0.1.1"
REPO = "SeanCreations15/kde-dusk"
ROOT = Path(os.getenv("XDG_DATA_HOME") or Path.home() / ".local/share") / "kde-dusk"
ASSET = "editor.pyz"
LIMIT = 8 * 1024 * 1024


def version(s):
    if not re.fullmatch(r"\d+\.\d+\.\d+", s):
        raise ValueError("Expected a stable release version")
    return tuple(map(int, s.split(".")))


def fetch(url, limit):
    with urllib.request.urlopen(url, timeout=15) as r:
        data = r.read(limit + 1)
        if len(data) > limit or not r.url.startswith("https://"):
            raise ValueError("Unexpected release response")
        return data


def check(root):
    release = json.loads(
        fetch(f"https://api.github.com/repos/{REPO}/releases/latest", 1024 * 1024)
    )
    tag = release["tag_name"]
    if release["draft"] or release["prerelease"] or not tag.startswith("v"):
        raise ValueError("Not a stable release")
    if version(tag[1:]) <= version(VERSION):
        return f"Dusk {VERSION} is current."
    asset = next((a for a in release["assets"] if a["name"] == ASSET), None)
    if not asset or not asset.get("digest"):
        raise ValueError("Missing GitHub asset or SHA-256 digest")
    data = fetch(f"https://github.com/{REPO}/releases/download/{tag}/{ASSET}", LIMIT)
    digest = "sha256:" + hashlib.sha256(data).hexdigest()
    if digest != asset["digest"]:
        raise ValueError("Release checksum mismatch")
    tmp = root / "download.tmp"
    tmp.write_bytes(data)
    try:
        with zipfile.ZipFile(tmp) as z:
            if sum(x.file_size for x in z.infolist()) > LIMIT or z.testzip():
                raise ValueError("Invalid editor archive")
            if (
                f'VERSION = "{tag[1:]}"'
                not in z.read("panel_sync/updates.py").decode().splitlines()
            ):
                raise ValueError("Release version mismatch")
            for module in ("settings", "dusk", "updates"):
                name = f"panel_sync/{module}.py"
                compile(z.read(name), name, "exec")
        tmp.replace(root / "pending.pyz")
    finally:
        tmp.unlink(missing_ok=True)
    return f"{tag} verified. Reopen Dusk Settings to finish updating."


def run(root, action):
    current = root / ASSET
    if (
        not current.is_file()
        or Path(__file__).parent.parent.resolve() != current.resolve()
    ):
        raise RuntimeError("Run the installed Dusk Settings to manage updates.")
    auto = root / "automatic"
    pending = root / "pending.pyz"
    previous = root / "previous.pyz"
    if action == "activate" and not pending.exists():
        return ""
    with exclusive_lock(root / "updates.lock"):
        if action == "activate":
            if pending.exists():
                shutil.copyfile(current, root / "backup.tmp")
                (root / "backup.tmp").replace(previous)
                pending.replace(current)
            return ""
        if action == "rollback":
            if not previous.exists():
                raise RuntimeError("No previous editor saved.")
            auto.unlink(missing_ok=True)
            pending.unlink(missing_ok=True)
            previous.replace(current)
            return "Previous editor restored. Automatic updates disabled."
        if action == "auto":
            stamp = root / "checked"
            if not auto.exists() or (
                stamp.exists() and time.time() - stamp.stat().st_mtime < 86400
            ):
                return ""
            stamp.touch()
        elif action != "check":
            raise ValueError("Unknown action")
        if pending.exists():
            return "An update is ready. Reopen Dusk Settings."
        return check(root)


if __name__ == "__main__":
    try:
        message = run(ROOT, sys.argv[1])
        if message:
            print(message)
    except (
        OSError,
        ValueError,
        KeyError,
        RuntimeError,
        zipfile.BadZipFile,
        SyntaxError,
    ) as error:
        sys.exit(f"Dusk update failed: {error}")
