#!/bin/bash
set -eu
name="probe_$RANDOM$RANDOM"
tmp=$(mktemp -d)
mount="$HOME/Google Drive/$name"
cache="$HOME/.local/share/gdrive-mount/$name"
unit=gdrive-mount@$name.service
mkdir -p "$(dirname "$cache")"
mkdir "$cache"
cleanup(){
 systemctl --user stop "$unit"
 systemctl --user stop "gdrive-vault@$name"
 if mountpoint -q "$cache/cache"; then exit 1; fi
 secret-tool clear application gdrive-mount profile "$name" || true
 secret-tool clear application gdrive-vault profile "$name" || true
 if mountpoint -q "$cache/cache"; then exit 1; fi
 rmdir "$mount" || true
 python -c 'import shutil, sys; [shutil.rmtree(p) for p in sys.argv[1:]]' "$tmp" "$cache"
}
trap cleanup EXIT
printf '{"type":"alias","remote":"%s"}' "$tmp" | secret-tool store --label="Temporary mount test" application gdrive-mount profile "$name"
./gdrive encrypt "$name"
systemctl --user start "$unit" || { journalctl --user -u "$unit" -n12; exit 1; }
mountpoint "$mount"
echo test > "$mount/a"
sleep 0.5
./gdrive status "$name" | grep -q "cache: 1"
if ./gdrive disable "$name" 2>/dev/null; then exit 1; fi
mountpoint -q "$mount"
sleep 7
cmp "$mount/a" "$tmp/a"
./gdrive status "$name" | grep -q "No pending"
mv "$mount/a" "$mount/b"
test -f "$tmp/b"
echo remote > "$tmp/c"
systemctl --user kill -s HUP "$unit"
sleep 2
cmp "$tmp/c" "$mount/c"
echo interrupted > "$mount/recovery"
sleep 0.5
test ! -e "$tmp/recovery"
echo local > "$mount/race"
sleep 0.4
echo remote > "$tmp/race"
systemctl --user restart "$unit"
for attempt in {1..20}; do
  if test -f "$tmp/recovery" && grep -qx interrupted "$tmp/recovery"; then break; fi
  sleep 1
done
grep -qx interrupted "$tmp/recovery"
grep -qx remote "$tmp/race"
grep -qx local "$tmp"/race*conflict*
echo "Interrupted creation preserved both versions"
echo "Pending write recovered after service restart"
rm "$mount/b"
test ! -f "$tmp/b"
systemctl --user stop "$unit"
test "$(systemctl --user show -p Result --value "$unit")" = success
! mountpoint -q "$mount"
echo PASS
