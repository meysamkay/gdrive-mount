#!/bin/bash
set -euo pipefail
name=readprobe_${RANDOM}_${RANDOM}
root="$HOME/.local/share/gdrive-mount/$name"
unit=gdrive-mount@$name
mount="$HOME/Google Drive/$name"
mkdir -m700 "$root"
cleanup(){
 systemctl --user stop "$unit"
 systemctl --user stop "gdrive-vault@$name"
 if mountpoint -q "$mount" || mountpoint -q "$root/cache"; then exit 1; fi
 secret-tool clear application gdrive-vault profile "$name" || true
 rmdir "$mount" || true
 python -c 'import shutil,sys;shutil.rmtree(sys.argv[1])' "$root"
}
trap cleanup EXIT
./gdrive encrypt "$name"
for view in links shared; do
 printf '{"parent":"test","kind":"%s"}' "$view" > "$root/view.json"
 systemctl --user start "$unit"
 mountpoint "$mount"
 python - "$mount" <<'PY'
import os,sys
from pathlib import Path
p=Path(sys.argv[1])
assert os.statvfs(p).f_flag & os.ST_RDONLY
with os.scandir(p) as items:
    next(items,None)
print('Read-only flag and listing passed')
PY
 systemctl --user stop "$unit"
 systemctl --user stop "gdrive-vault@$name"
done
