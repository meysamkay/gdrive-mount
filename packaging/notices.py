import subprocess as sp
from pathlib import Path


def go(*args):
    return sp.check_output(["go", *args], text=True).strip()


cache = Path(go("env", "GOMODCACHE"))
go_license = Path(go("env", "GOROOT")) / "LICENSE"
if not go_license.exists():
    go_license = Path("/usr/share/licenses/go/LICENSE")
notices = [Path("engine/COPYING").read_text(), go_license.read_text()]
for row in go("version", "-m", "build/gdrive-engine").splitlines():
    if not row.startswith("\tdep\t"):
        continue
    _, _, name, version, *_ = row.split("\t")
    escaped = "".join("!" + c.lower() if c.isupper() else c for c in name)
    folder = cache / (escaped + "@" + version)
    notices.append(name + " " + version)
    files = [
        p
        for p in folder.glob("*")
        if p.is_file()
        and p.name.upper().startswith(("LICENSE", "NOTICE", "COPYING", "LICENCE"))
    ]
    if not files:
        print("Check license:", name)
    notices.extend(p.read_text(errors="replace") for p in sorted(files))
Path("build/NOTICES").write_text("\n\n".join(notices))
