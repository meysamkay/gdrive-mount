#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p build
source_dir=$(go mod download -json github.com/rclone/rclone@v1.76.0 | python -c 'import sys,json; x=json.load(sys.stdin);assert x["Sum"]=="h1:Gabl7KmhxyOXyMtFNA/s6wZ3LZ/2x0NP7xZLNEW3Guo="; print(x["Dir"])')
work=$(mktemp -d "$PWD/build/compiler-XXXXXX")
trap 'python -c "import shutil,sys;shutil.rmtree(sys.argv[1])" "$work"' EXIT
cp -r "$source_dir/." "$work"
chmod -R u+w "$work"
cp engine/main.go "$work/rclone.go"
cp engine/protect.go "$work/vfs/vfscache/"
cp engine/conditional.go "$work/backend/drive/"
patch -s -d "$work" -p1 < engine/writeback.patch
cd "$work"
CGO_ENABLED=0 go build -trimpath -ldflags="-s -w" -o ../gdrive-engine .
