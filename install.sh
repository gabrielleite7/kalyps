#!/usr/bin/env bash
# Instalador do KALYPS.
#   ./install.sh               pacote .deb completo, com o aplicativo nativo (pede sudo)
#   ./install.sh --user        só para o seu usuário, sem root
#   ./install.sh --uninstall   remove, preservando seus dados
# Opções: --sem-zsh não altera o ~/.zshrc; --sim não pergunta nada.
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"

mode=deb zsh=1 yes=0
for arg in "$@"; do
  case $arg in
    --user) mode=user ;;
    --uninstall) mode=uninstall ;;
    --sem-zsh) zsh=0 ;;
    --sim) yes=1 ;;
    -h | --help) sed -n '2,6s/^# \{0,1\}//p' "$0"; exit 0 ;;
    *) echo "Opção desconhecida: $arg" >&2; exit 2 ;;
  esac
done

say() { printf '\033[1;34m[KALYPS]\033[0m %s\n' "$*"; }
die() { printf '\033[1;31m[KALYPS]\033[0m %s\n' "$*" >&2; exit 1; }
confirm() { [ "$yes" = 1 ] && return 0; local r; read -rp "$1 [s/N] " r; [[ $r == [sS]* ]]; }

[ "$(id -u)" != 0 ] || die "Execute como usuário comum. O sudo será pedido só quando necessário."
[ "$(uname -m)" = x86_64 ] || die "Só há suporte para x86_64."
command -v python3 >/dev/null || die "python3 não encontrado."
python3 -c 'import sys; sys.exit(sys.version_info < (3, 12))' || die "É necessário Python 3.12 ou mais novo."
command -v zsh >/dev/null || say "Aviso: zsh não encontrado. A integração com o terminal depende dele."

data=${XDG_DATA_HOME:-$HOME/.local/share}
app=$data/kalyps/app
manifest=$data/kalyps/install-manifest
bin=$HOME/.local/bin
unit=${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user/kalyps-observer.service

setup() { # $1 = executável kalyps
  if [ "$zsh" = 1 ] && confirm "Adicionar a integração ao seu ~/.zshrc? Uma cópia do arquivo será guardada."; then
    "$1" setup --zsh
  else
    "$1" setup
    say "Para integrar ao ZSH depois: kalyps setup --zsh"
  fi
  "$1" doctor || true
}

# Remove só os arquivos que o próprio instalador listou. Dados e ~/.zshrc não são tocados aqui.
remove_user_files() {
  [ -f "$manifest" ] || return 0
  systemctl --user stop kalyps-observer.service 2>/dev/null || true
  local f
  while IFS= read -r f; do
    case $f in "$HOME"/*kalyps*) rm -rf -- "$f" ;; esac
  done <"$manifest"
  rm -f "$manifest"
  systemctl --user daemon-reload 2>/dev/null || true
}

install_deb() {
  local deb
  deb=$(find . build -maxdepth 1 -name 'kalyps_*_amd64.deb' 2>/dev/null | sort -V | tail -1 || true)
  if [ -z "$deb" ]; then
    say "Pacote não encontrado. Compilando a partir do código."
    packaging/build.sh || die "A compilação falhou. As dependências estão no README."
    deb=$(find build -maxdepth 1 -name 'kalyps_*_amd64.deb' | sort -V | tail -1)
  fi
  dpkg-deb --info "$deb" >/dev/null || die "O pacote $deb está corrompido."
  say "Instalando $deb. O sudo é necessário para o apt."
  sudo apt-get install -y "$(readlink -f "$deb")"
  remove_user_files
  setup /usr/bin/kalyps
  say "Pronto. Abra KALYPS pelo menu de aplicativos."
}

install_user() {
  [ ! -x /usr/bin/kalyps ] || die "O pacote .deb já está instalado. Remova-o com: sudo apt remove kalyps"
  local ui=apps/dashboard/dist py=/usr/bin/python3 native=0 desktop
  if [ ! -f "$ui/index.html" ]; then
    command -v npm >/dev/null || die "Falta o npm para compilar o dashboard."
    [ -d apps/dashboard/node_modules ] || npm --prefix apps/dashboard ci --no-audit --no-fund
    npm --prefix apps/dashboard run --silent build
  fi
  remove_user_files
  install -d -m700 "$data/kalyps"
  install -d "$app/share" "$bin" "$data/applications" "$(dirname "$unit")"
  printf '%s\n' "$app" "$bin/kalyps" "$bin/kalyps-desktop" "$data/applications/kalyps.desktop" "$unit" \
    "$data/icons/hicolor/scalable/apps/kalyps.svg" "$data/icons/hicolor/256x256/apps/kalyps.png" >"$manifest"

  cp -r backend/kalyps "$app/"
  find "$app" -name __pycache__ -prune -exec rm -rf {} +
  cp -r "$ui" "$app/kalyps/ui"
  install -m644 shell/zsh/kalyps.zsh "$app/share/kalyps.zsh"

  if ! "$py" -c 'import fastapi, uvicorn, websockets, httpx, sqlalchemy, alembic, pydantic, keyring' 2>/dev/null; then
    say "Instalando as bibliotecas Python que faltam em um ambiente separado."
    "$py" -m venv --system-site-packages "$app/venv" || die "Falta o módulo venv: sudo apt install python3-venv"
    "$app/venv/bin/pip" install --quiet --disable-pip-version-check -r backend/requirements.txt || die "Não foi possível baixar as bibliotecas."
    py=$app/venv/bin/python3
  fi
  sed -e "1s|.*|#!$py -PE|" -e "s|/usr/lib/kalyps|$app|" packaging/kalyps >"$bin/kalyps"
  chmod 755 "$bin/kalyps"
  "$bin/kalyps" --version >/dev/null || die "O comando instalado não executa."

  desktop=$(find build apps/desktop/src-tauri/target/release -maxdepth 1 -name kalyps-desktop -type f 2>/dev/null | head -1 || true)
  if [ -n "$desktop" ] && ! ldd "$desktop" | grep -q 'not found'; then
    install -m755 "$desktop" "$bin/kalyps-desktop"
    native=1
  fi
  sed "s|^ExecStart=.*|ExecStart=$bin/kalyps serve|" packaging/kalyps-observer.service >"$unit"
  sed "s|^Exec=.*|Exec=$bin/kalyps dashboard|" packaging/kalyps.desktop >"$data/applications/kalyps.desktop"
  install -Dm644 apps/dashboard/public/logo.svg "$data/icons/hicolor/scalable/apps/kalyps.svg"
  install -Dm644 apps/desktop/src-tauri/icons/128x128@2x.png "$data/icons/hicolor/256x256/apps/kalyps.png"
  command -v update-desktop-database >/dev/null && update-desktop-database -q "$data/applications" || true
  command -v kbuildsycoca6 >/dev/null && kbuildsycoca6 >/dev/null 2>&1 || true

  setup "$bin/kalyps"
  case :$PATH: in *:"$bin":*) ;; *) say "Acrescente $bin ao seu PATH para usar o comando kalyps." ;; esac
  [ "$native" = 1 ] || say "O aplicativo nativo precisa do WebKitGTK, que vem com o .deb: ./install.sh. Por enquanto, o KALYPS abre em janela do navegador."
  say "Pronto. Abra KALYPS pelo menu de aplicativos."
}

uninstall() {
  local exe
  exe=$(command -v kalyps || true)
  [ -n "$exe" ] || exe=$bin/kalyps
  if [ -x "$exe" ]; then
    if [ "$yes" = 1 ]; then "$exe" uninstall --sim; else "$exe" uninstall; fi
  fi
  if [ -x /usr/bin/kalyps ] && confirm "Remover também o pacote do sistema (usa sudo)?"; then sudo apt-get remove -y kalyps; fi
}

case $mode in
  deb) install_deb ;;
  user) install_user ;;
  uninstall) uninstall ;;
esac
