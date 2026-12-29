#!/bin/bash
set -eu
cd "$(dirname "$0")"
if (( EUID == 0 )); then echo 'Run as your desktop user.' >&2; exit 1; fi
for dep in python gocryptfs notify-send secret-tool zenity fusermount3 xdg-open systemctl; do
  command -v "$dep" >/dev/null || { echo "Missing $dep. See README.md." >&2; exit 1; }
done
python -c "import cryptography"
python -c 'import gi; gi.require_version("Secret","1"); from gi.repository import Secret'
test -w /dev/fuse || { echo 'FUSE unavailable' >&2; exit 1; }
bin="$HOME/.local/bin/gdrive"
unit="$HOME/.config/systemd/user/gdrive-mount@.service"
python -c 'import gi; gi.require_version("Adw","1"); from gi.repository import Adw; assert hasattr(Adw,"AlertDialog"),"libadwaita 1.5 or newer needed"'
if [[ -e "$bin" && ! -f "$unit" ]]; then echo "$bin already exists" >&2; exit 1; fi
if [[ ! -x build/gdrive-engine ]]; then bash engine/build.sh; fi
install -Dm755 build/gdrive-engine "$HOME/.local/lib/gdrive-mount/engine"
install -Dm644 engine/COPYING "$HOME/.local/lib/gdrive-mount/COPYING"
install -Dm644 dashboard.py "$HOME/.local/lib/gdrive-mount/dashboard.py"
install -Dm644 offline.py "$HOME/.local/lib/gdrive-mount/offline.py"
install -Dm644 VERSION "$HOME/.local/lib/gdrive-mount/VERSION"
install -Dm644 release.pub "$HOME/.local/lib/gdrive-mount/release.pub"
install -Dm755 gdrive "$bin"
install -Dm644 gdrive-mount@.service "$unit"
install -Dm644 gdrive-vault@.service "$HOME/.config/systemd/user/gdrive-vault@.service"
install -Dm644 gdrive-watch@.service "$HOME/.config/systemd/user/gdrive-watch@.service"
if [[ ${1:-} != --app-only && ! -e "$HOME/.config/omarchy/plugins/meysam.gdrive/.git" ]]; then
for file in manifest.json BarWidget.qml i18n/en.json; do
  install -Dm644 "meysam.gdrive/$file" "$HOME/.config/omarchy/plugins/meysam.gdrive/$file"
done
fi
mkdir -p "$HOME/.local/share/applications"
cat > "$HOME/.local/share/applications/gdrive-mount.desktop" <<DESKTOP
[Desktop Entry]
Type=Application
Name=Google Drive Mount
Exec="$bin"
Icon=drive-harddisk
Categories=Network;
Terminal=false
DESKTOP
systemctl --user daemon-reload
echo 'Open Google Drive Mount in your launcher.'
