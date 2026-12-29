"""Opt-in folder synchronization in the encrypted per-profile volume."""

import fcntl
import hashlib
import json
import subprocess as sp
import time
from pathlib import Path


def locations(g, name):
    folder = g["profile"](name)
    if (folder / "view.json").exists():
        raise ValueError("This drive is read-only.")
    if not (folder / "vault").is_dir():
        raise ValueError("Offline folders require an encrypted profile.")
    if name == "primary" and (g["base"] / "protected-id").exists():
        raise ValueError("Protected account")
    return g["cache_path"](name) / "offline"


def locked(root, profile):
    root.mkdir(exist_ok=True)
    handle = (profile / "offline.lock").open("a")
    try:
        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        handle.close()
        raise ValueError("An offline sync is already running.") from None
    return handle


def records(root):
    for record in root.glob("*/folder.json"):
        rel = json.loads(record.read_text())
        if (
            not isinstance(rel, str)
            or not rel
            or rel.startswith("/")
            or any(part in ("", ".", "..") for part in rel.split("/"))
        ):
            raise ValueError("Invalid offline selection")
        if record.parent.name != hashlib.sha256(rel.encode()).hexdigest():
            raise ValueError("Invalid offline folder ID")
        yield record.parent, rel


def update(g, name, entry, rel, first=False):
    files = entry / "files"
    work = entry / "history"
    if not files.is_dir() or files.is_symlink() or work.is_symlink():
        raise ValueError("Offline directory missing. Sync paused.")
    if first and (any(files.iterdir()) or work.exists()):
        raise ValueError("Initial download requires an empty directory.")
    work.mkdir(exist_ok=True)
    opts = g["options"](name)
    cfg = g["credentials"](name)
    cmd = [
        g["engine"],
        "--stdin-config",
        "bisync",
        "cloud:" + rel,
        str(files),
        "--workdir",
        str(work),
        "--cache-dir",
        str(work / "tmp"),
        "--resilient",
        "--recover",
        "--compare",
        "size,modtime,checksum",
        "--max-delete",
        "0",
        "--create-empty-src-dirs",
        "--conflict-resolve",
        "none",
        "--conflict-loser",
        "num",
        "--drive-skip-gdocs",
        "--drive-use-trash=true",
        "--retries",
        "1",
        "--low-level-retries",
        "3",
    ]
    if opts["rate"]:
        cmd += ["--bwlimit", str(opts["rate"]) + "M"]
    if first:
        cmd += ["--resync"]
    result = sp.run(
        cmd,
        input=json.dumps(cfg).encode(),
        env={**g["env"], "TMPDIR": str(work)},
        stdout=sp.DEVNULL,
        stderr=sp.DEVNULL,
    )
    if result.returncode:
        (entry / "paused").touch()
        raise ValueError(
            "Offline sync paused. Check connectivity, deletions and permissions. Both locations need review before any reset."
        )
    (entry / "paused").unlink(missing_ok=True)
    (entry / "synced").touch()


def offline(g, name, action, path=None):
    root = locations(g, name)
    with locked(root, g["profile"](name)):
        if g["pending_uploads"](name):
            raise ValueError("Wait for pending mount uploads before syncing.")
        if action == "pin":
            mount = g["drives"] / name
            if not mount.is_mount() or path is None:
                raise ValueError("Connect the drive first.")
            selected = Path(path).resolve(strict=True)
            if (
                not selected.is_relative_to(mount)
                or selected == mount
                or not selected.is_dir()
            ):
                raise ValueError("Choose a subfolder of this drive.")
            rel = selected.relative_to(mount).as_posix()
            for _, other in records(root):
                if Path(rel).is_relative_to(other) or Path(other).is_relative_to(rel):
                    raise ValueError("This folder overlaps another offline selection.")
            entry = root / hashlib.sha256(rel.encode()).hexdigest()
            entry.mkdir()
            (entry / "files").mkdir()
            (entry / "folder.json").write_text(json.dumps(rel))
            update(g, name, entry, rel, True)
        elif action == "sync":
            for entry, rel in records(root):
                update(g, name, entry, rel)
        elif action == "unpin":
            for entry, rel in records(root):
                if path == rel:
                    archive = root / "retired"
                    archive.mkdir(exist_ok=True)
                    entry.rename(archive / (entry.name + "-" + str(time.time_ns())))
                    return
            raise ValueError("Unknown selection")
        else:
            raise ValueError("Unknown offline command")
    if (g["drives"] / name).is_mount():
        sp.run(
            [
                "systemctl",
                "--user",
                "kill",
                "-s",
                "HUP",
                "gdrive-mount@" + name + ".service",
            ]
        )
