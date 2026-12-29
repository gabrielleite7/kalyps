#!/usr/bin/env bash
# Compila o dashboard e o aplicativo e gera build/kalyps_<versão>_amd64.deb.
# KALYPS_CARGO permite trocar o comando do cargo (por exemplo, para um ambiente isolado).
set -euo pipefail
cd "$(dirname "$0")/.."
root=$PWD
version=$(sed -n 's/^__version__ = "\(.*\)"/\1/p' backend/kalyps/__init__.py)
arch=$(dpkg --print-architecture)
target=${CARGO_TARGET_DIR:-$root/apps/desktop/src-tauri/target}

for tool in npm cargo dpkg-deb; do
  command -v "$tool" >/dev/null || { echo "Falta '$tool' para compilar." >&2; exit 1; }
done

echo "Dashboard"
[ -d apps/dashboard/node_modules ] || npm --prefix apps/dashboard ci --no-audit --no-fund
npm --prefix apps/dashboard run --silent build

echo "Aplicativo desktop"
# sem isto o executável carrega o caminho da pasta pessoal de quem compilou
export RUSTFLAGS="${RUSTFLAGS:-} --remap-path-prefix=$HOME=/build"
# shellcheck disable=SC2086
(cd apps/desktop/src-tauri && ${KALYPS_CARGO:-cargo} build --release --locked)

echo "Pacote"
pkg=$root/build/pkg
rm -rf "$pkg"
install -d "$pkg/DEBIAN" "$pkg/usr/bin" "$pkg/usr/lib/kalyps" "$pkg/usr/share/kalyps" "$pkg/usr/share/doc/kalyps"
cp -r backend/kalyps "$pkg/usr/lib/kalyps/"
find "$pkg" -name __pycache__ -prune -exec rm -rf {} +
cp -r apps/dashboard/dist "$pkg/usr/lib/kalyps/kalyps/ui"
install -m755 packaging/kalyps "$pkg/usr/bin/kalyps"
install -sm755 "$target/release/kalyps-desktop" "$pkg/usr/bin/kalyps-desktop"
install -Dm644 shell/zsh/kalyps.zsh "$pkg/usr/share/kalyps/kalyps.zsh"
install -Dm644 packaging/kalyps-observer.service "$pkg/usr/lib/systemd/user/kalyps-observer.service"
install -Dm644 packaging/kalyps.desktop "$pkg/usr/share/applications/kalyps.desktop"
install -Dm644 apps/dashboard/public/logo.svg "$pkg/usr/share/icons/hicolor/scalable/apps/kalyps.svg"
for size in 32 64 128; do
  install -Dm644 "apps/desktop/src-tauri/icons/${size}x${size}.png" "$pkg/usr/share/icons/hicolor/${size}x${size}/apps/kalyps.png"
done
install -Dm644 apps/desktop/src-tauri/icons/128x128@2x.png "$pkg/usr/share/icons/hicolor/256x256/apps/kalyps.png"
install -m644 packaging/copyright "$pkg/usr/share/doc/kalyps/copyright"
chmod -R u=rwX,go=rX "$pkg"

cat > "$pkg/DEBIAN/control" <<CONTROL
Package: kalyps
Version: $version
Architecture: $arch
Maintainer: KALYPS <kalyps@localhost>
Installed-Size: $(du -sk "$pkg/usr" | cut -f1)
Section: education
Priority: optional
Depends: python3 (>= 3.12), python3-fastapi, python3-uvicorn, python3-websockets, python3-httpx, python3-sqlalchemy (>= 2), python3-alembic, python3-pydantic (>= 2), python3-keyring, zsh, bubblewrap, libwebkit2gtk-4.1-0, libgtk-3-0t64 | libgtk-3-0, libayatana-appindicator3-1
Recommends: man-db, git, iproute2, shellcheck
Description: aprendizado de cibersegurança a partir da prática real
 Radar de competências calculado por evidências, mentor, revisões espaçadas,
 desafios isolados e acompanhamento voluntário do ZSH. Os dados ficam no
 computador do usuário e o registro só ocorre em sessões iniciadas por ele.
CONTROL
install -m755 packaging/postinst packaging/prerm "$pkg/DEBIAN/"
(cd "$pkg" && find usr -type f -exec md5sum {} + > DEBIAN/md5sums)
deb=build/kalyps_${version}_${arch}.deb
dpkg-deb --root-owner-group -Zxz --build "$pkg" "$deb" >/dev/null
rm -rf "$pkg"
echo "$deb"
