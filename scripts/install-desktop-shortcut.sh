#!/usr/bin/env bash
# Install a Music Genre Sorter desktop shortcut on Ubuntu, and on the Windows
# desktop when this script is run from WSL and a Windows desktop is reachable.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
LAUNCHER="$ROOT/scripts/launch-gui.sh"
ICON_PNG="$ROOT/assets/music-genre-sorter.png"
ICON_ICO="$ROOT/assets/music-genre-sorter.ico"
TEMPLATE="$ROOT/scripts/music-genre-sorter.desktop.in"
APP_NAME="Music Genre Sorter"
DESKTOP_BASENAME="music-genre-sorter.desktop"

SKIP_WINDOWS=0
DESKTOP_DIR_OVERRIDE="${MUSIC_GENRE_SORTER_DESKTOP_DIR:-}"

usage() {
  cat <<EOF
Usage: $(basename "$0") [--desktop-dir PATH] [--skip-windows]

Install a desktop shortcut that starts the Music Genre Sorter window.

  --desktop-dir PATH  Write the Ubuntu shortcut into PATH instead of the
                      detected Desktop folder.
  --skip-windows      Do not try to create a Windows desktop shortcut.
  -h, --help          Show this help.
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --desktop-dir)
      DESKTOP_DIR_OVERRIDE="${2:-}"
      shift 2
      ;;
    --skip-windows)
      SKIP_WINDOWS=1
      shift
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      echo "error: unknown argument: $1" >&2
      usage >&2
      exit 1
      ;;
  esac
done

if [[ ! -x "$LAUNCHER" ]]; then
  chmod +x "$LAUNCHER"
fi
if [[ ! -f "$ICON_PNG" || ! -f "$TEMPLATE" ]]; then
  echo "error: icon or desktop template is missing from $ROOT" >&2
  exit 1
fi

quote_desktop_exec() {
  local value="$1"
  value="${value//\\/\\\\}"
  value="${value//\"/\\\"}"
  printf '"%s"' "$value"
}

detect_ubuntu_desktop() {
  if [[ -n "$DESKTOP_DIR_OVERRIDE" ]]; then
    printf '%s\n' "$DESKTOP_DIR_OVERRIDE"
    return
  fi
  if command -v xdg-user-dir >/dev/null 2>&1; then
    local detected
    detected="$(xdg-user-dir DESKTOP 2>/dev/null || true)"
    if [[ -n "$detected" && "$detected" != "$HOME" ]]; then
      printf '%s\n' "$detected"
      return
    fi
  fi
  printf '%s\n' "$HOME/Desktop"
}

write_desktop_file() {
  local dest="$1"
  local exec_path="$2"
  local icon_path="$3"
  local work_path="$4"
  local exec_quoted icon_quoted path_quoted
  exec_quoted="$(quote_desktop_exec "$exec_path")"
  icon_quoted="$icon_path"
  path_quoted="$work_path"
  sed \
    -e "s|@EXEC@|${exec_quoted}|g" \
    -e "s|@ICON@|${icon_quoted}|g" \
    -e "s|@PATH@|${path_quoted}|g" \
    "$TEMPLATE" > "$dest"
  chmod +x "$dest"
  if command -v gio >/dev/null 2>&1; then
    gio set "$dest" metadata::trusted true >/dev/null 2>&1 || true
  fi
}

install_ubuntu_shortcut() {
  local desktop_dir dest icon_dest share_dir
  desktop_dir="$(detect_ubuntu_desktop)"
  mkdir -p "$desktop_dir"

  share_dir="${XDG_DATA_HOME:-$HOME/.local/share}/music-genre-sorter"
  mkdir -p "$share_dir" "${XDG_DATA_HOME:-$HOME/.local/share}/applications" \
    "${XDG_DATA_HOME:-$HOME/.local/share}/icons"
  icon_dest="${XDG_DATA_HOME:-$HOME/.local/share}/icons/music-genre-sorter.png"
  cp "$ICON_PNG" "$icon_dest"
  cp "$LAUNCHER" "$share_dir/launch-gui.sh"
  chmod +x "$share_dir/launch-gui.sh"
  printf '%s\n' "$ROOT" > "$share_dir/music-genre-sorter.root"

  dest="$desktop_dir/$DESKTOP_BASENAME"
  write_desktop_file "$dest" "$share_dir/launch-gui.sh" "$icon_dest" "$ROOT"
  cp "$dest" "${XDG_DATA_HOME:-$HOME/.local/share}/applications/$DESKTOP_BASENAME"
  chmod +x "${XDG_DATA_HOME:-$HOME/.local/share}/applications/$DESKTOP_BASENAME"

  echo "Ubuntu desktop shortcut: $dest"
  echo "Launcher: $share_dir/launch-gui.sh"
  echo "Icon: $icon_dest"
}

is_wsl() {
  [[ -n "${WSL_DISTRO_NAME:-}" ]] && return 0
  grep -qiE 'microsoft|wsl' /proc/version 2>/dev/null
}

windows_path_to_unix() {
  local win="$1"
  win="${win//$'\r'/}"
  if command -v wslpath >/dev/null 2>&1; then
    wslpath -u "$win"
    return
  fi
  printf '%s\n' "$win"
}

unix_path_to_windows() {
  local unix="$1"
  if command -v wslpath >/dev/null 2>&1; then
    wslpath -w "$unix"
    return
  fi
  printf '%s\n' "$unix"
}

detect_windows_desktop() {
  local profile unix candidate
  if command -v cmd.exe >/dev/null 2>&1; then
    profile="$(cmd.exe /c "echo %USERPROFILE%" 2>/dev/null | tr -d '\r' || true)"
    if [[ -n "$profile" && "$profile" != "%USERPROFILE%" ]]; then
      unix="$(windows_path_to_unix "$profile")"
      for candidate in \
        "$unix/Desktop" \
        "$unix/OneDrive/Desktop" \
        "$unix/OneDrive/Área de Trabalho" \
        "$unix/Área de Trabalho"
      do
        if [[ -d "$candidate" ]]; then
          printf '%s\n' "$candidate"
          return 0
        fi
      done
    fi
  fi

  local user_dir
  shopt -s nullglob
  for user_dir in /mnt/c/Users/*; do
    case "$(basename "$user_dir")" in
      Public|Default|"Default User"|All\ Users) continue ;;
    esac
    for candidate in \
      "$user_dir/Desktop" \
      "$user_dir/OneDrive/Desktop" \
      "$user_dir/OneDrive/Área de Trabalho"
    do
      if [[ -d "$candidate" ]]; then
        shopt -u nullglob
        printf '%s\n' "$candidate"
        return 0
      fi
    done
  done
  shopt -u nullglob
  return 1
}

create_windows_lnk() {
  local desktop_unix="$1"
  local distro="$2"
  local icon_unix="$3"
  local lnk_unix="$desktop_unix/${APP_NAME}.lnk"
  local lnk_win target_win args icon_win work_win ps1 ps1_win

  lnk_win="$(unix_path_to_windows "$lnk_unix")"
  target_win='C:\Windows\System32\wsl.exe'
  args="-d ${distro} --exec ${ROOT}/scripts/launch-gui.sh"
  icon_win="$(unix_path_to_windows "$icon_unix")"
  work_win="$(unix_path_to_windows "$ROOT")"

  if ! command -v powershell.exe >/dev/null 2>&1; then
    return 1
  fi

  ps1="$(mktemp --suffix=.ps1)"
  cat > "$ps1" <<'EOF'
param(
  [Parameter(Mandatory = $true)][string]$Lnk,
  [Parameter(Mandatory = $true)][string]$Target,
  [Parameter(Mandatory = $true)][string]$Arguments,
  [string]$Icon = "",
  [string]$WorkDir = ""
)
$shell = New-Object -ComObject WScript.Shell
$shortcut = $shell.CreateShortcut($Lnk)
$shortcut.TargetPath = $Target
$shortcut.Arguments = $Arguments
if ($WorkDir) { $shortcut.WorkingDirectory = $WorkDir }
if ($Icon) { $shortcut.IconLocation = "$Icon,0" }
$shortcut.WindowStyle = 1
$shortcut.Description = "Music Genre Sorter"
$shortcut.Save()
EOF
  ps1_win="$(unix_path_to_windows "$ps1")"
  if powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$ps1_win" \
      -Lnk "$lnk_win" -Target "$target_win" -Arguments "$args" \
      -Icon "$icon_win" -WorkDir "$work_win" >/dev/null; then
    rm -f "$ps1"
    echo "Windows desktop shortcut: $lnk_unix"
    return 0
  fi
  rm -f "$ps1"
  return 1
}

write_windows_batch_fallback() {
  local desktop_unix="$1"
  local distro="$2"
  local bat="$desktop_unix/${APP_NAME}.bat"
  cat > "$bat" <<EOF
@echo off
wsl.exe -d ${distro} --exec ${ROOT}/scripts/launch-gui.sh
EOF
  echo "Windows desktop starter: $bat"
}

install_windows_shortcut() {
  local desktop_unix distro share_dir icon_unix
  if ! desktop_unix="$(detect_windows_desktop)"; then
    echo "Windows desktop not found; skipped the Windows shortcut."
    return 0
  fi

  distro="${WSL_DISTRO_NAME:-Ubuntu}"
  share_dir="${XDG_DATA_HOME:-$HOME/.local/share}/music-genre-sorter"
  mkdir -p "$share_dir"
  icon_unix="$share_dir/music-genre-sorter.ico"
  if [[ -f "$ICON_ICO" ]]; then
    cp "$ICON_ICO" "$icon_unix"
  else
    cp "$ICON_PNG" "$share_dir/music-genre-sorter.png"
    icon_unix="$share_dir/music-genre-sorter.png"
  fi

  # Keep a Windows-readable copy of the icon so the .lnk can use it.
  if [[ -f "$ICON_ICO" ]]; then
    cp "$ICON_ICO" "$desktop_unix/.music-genre-sorter.ico" 2>/dev/null || true
    if [[ -f "$desktop_unix/.music-genre-sorter.ico" ]]; then
      icon_unix="$desktop_unix/.music-genre-sorter.ico"
    fi
  fi

  if create_windows_lnk "$desktop_unix" "$distro" "$icon_unix"; then
    return 0
  fi
  write_windows_batch_fallback "$desktop_unix" "$distro"
}

install_ubuntu_shortcut

if [[ "$SKIP_WINDOWS" -eq 1 ]]; then
  echo "Skipped the Windows shortcut."
elif is_wsl; then
  install_windows_shortcut
else
  echo "Not running under WSL; skipped the Windows shortcut."
fi

echo "Done. Open Music Genre Sorter from the desktop icon."
