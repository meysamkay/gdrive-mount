import runpy
import tempfile
from pathlib import Path

import offline

g = runpy.run_path("gdrive")["credentials"].__globals__
with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    remote = root / "remote"
    src = remote / "Folder"
    src.mkdir(parents=True)
    entry = root / "entry"
    files = entry / "files"
    files.mkdir(parents=True)
    g["credentials"] = lambda name: dict(type="alias", remote=str(remote))
    g["options"] = lambda name: dict(rate=0)

    def sync(first=False):
        offline.update(g, "probe", entry, "Folder", first)

    (src / "a").write_text("original")
    sync(True)
    assert (files / "a").read_text() == "original"
    (files / "b").write_text("offline")
    (src / "c").write_text("cloud")
    sync()
    assert (src / "b").read_text() == "offline" and (files / "c").read_text() == "cloud"
    (files / "a").write_text("local revision")
    (src / "a").write_text("remote version")
    sync()
    for loc in (src, files):
        assert {"local revision", "remote version"} <= {
            p.read_text() for p in loc.iterdir() if p.is_file()
        }
    (files / "b").unlink()
    try:
        sync()
    except ValueError:
        pass
    assert (src / "b").exists()
    print(
        "Offline download, bidirectional sync, conflicting revisions and deletion guard passed"
    )
