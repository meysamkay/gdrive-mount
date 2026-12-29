#!/bin/bash
set -eu
cd "$(dirname "$0")"
mkdir -p dist build/units aur
version="$(cat VERSION)"
sed "s/{{ VERSION }}/$version/" packaging/nfpm.yaml > build/nfpm.yaml
if [[ ! -x build/nfpm ]]; then GOBIN="$PWD/build" go install github.com/goreleaser/nfpm/v2/cmd/nfpm@v2.43.4; fi
engine/build.sh
python packaging/notices.py
for f in gdrive-*@.service; do sed 's|%h/.local/bin/gdrive|/usr/bin/gdrive|g' "$f" > "build/units/$f"; done
for format in archlinux deb rpm; do
 build/nfpm package -f build/nfpm.yaml -p "$format" -t dist/
done
tar czf gdrive-omarchy.tar.gz LICENSE README.md VERSION gdrive gdrive-*@.service install.sh test.sh test-*.py test-views.sh verify-refresh.py live-test.sh meysam.gdrive dashboard.py offline.py engine release.pub packaging package.sh build/gdrive-engine build/NOTICES
sum=$(sha256sum gdrive-omarchy.tar.gz | cut -d' ' -f1)
sed -e "s/@VERSION@/$version/g" -e "s/@SUM@/$sum/g" packaging/PKGBUILD.in >aur/PKGBUILD
{
  echo "# version $version"
  sha256sum gdrive-omarchy.tar.gz aur/PKGBUILD dist/*"$version"*.{deb,rpm,pkg.tar.zst}
} > SHA256SUMS
python packaging/sign.py
sha256sum -c SHA256SUMS
