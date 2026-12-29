import os
import subprocess as sp
import tempfile
import time
from pathlib import Path

with tempfile.TemporaryDirectory() as tmp:
    base = Path(tmp)
    src, dst = base / "src", base / "mnt"
    src.mkdir()
    dst.mkdir()
    (src / "edit.txt").write_text("old")
    (src / "normal").write_text("first")
    with sp.Popen(
        [
            "build/gdrive-engine",
            "mount",
            src,
            dst,
            "--config",
            "/dev/null",
            "--vfs-cache-mode",
            "full",
            "--cache-dir",
            base / "cache",
            "--vfs-write-back",
            "2s",
        ],
        env={**os.environ, "RUNTIME_DIRECTORY": tmp},
    ) as proc:
        try:
            for i in range(100):
                if dst.is_mount():
                    break
                time.sleep(0.05)
            assert dst.is_mount()
            assert (dst / "edit.txt").read_text() == "old"
            (dst / "edit.txt").write_text("local")
            (src / "edit.txt").write_text("other writer")
            (dst / "normal").write_text("second")
            (dst / "new").write_text("new local")
            (src / "new").write_text("new remote")
            time.sleep(5)
            print([f.name for f in src.iterdir()])
            assert (src / "edit.txt").read_text() == "other writer"
            assert (src / "normal").read_text() == "second"
            assert (src / "new").read_text() == "new remote"
            assert sorted(f.read_text() for f in src.glob("*local conflict*")) == [
                "local",
                "new local",
            ]
            assert (dst / "edit.txt").read_text() == "other writer"
            assert (base / "metrics").exists() and (base / "conflict").exists()
            print("Concurrent edits, new file collision and normal update passed")
        finally:
            proc.terminate()
            proc.wait(timeout=10)
