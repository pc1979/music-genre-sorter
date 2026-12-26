#!/usr/bin/env bash
# Start the Music Genre Sorter Tkinter window.
# Prefers the project's .venv when that environment is present.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

resolve_root() {
  if [[ -n "${MUSIC_GENRE_SORTER_HOME:-}" ]]; then
    printf '%s\n' "$MUSIC_GENRE_SORTER_HOME"
    return
  fi
  if [[ -f "$SCRIPT_DIR/../pyproject.toml" ]]; then
    (cd "$SCRIPT_DIR/.." && pwd)
    return
  fi
  if [[ -f "$SCRIPT_DIR/music-genre-sorter.root" ]]; then
    tr -d '\r\n' < "$SCRIPT_DIR/music-genre-sorter.root"
    return
  fi
  if [[ -f "$SCRIPT_DIR/../music-genre-sorter.root" ]]; then
    tr -d '\r\n' < "$SCRIPT_DIR/../music-genre-sorter.root"
    return
  fi
  echo "error: cannot find the music-genre-sorter project folder" >&2
  exit 1
}

ROOT="$(resolve_root)"
if [[ ! -d "$ROOT" ]]; then
  echo "error: project folder does not exist: $ROOT" >&2
  exit 1
fi

CACHE_DIR="${XDG_CACHE_HOME:-$HOME/.cache}/music-genre-sorter"
mkdir -p "$CACHE_DIR"
LOG_FILE="$CACHE_DIR/launcher.log"

# Desktop launches have no terminal; keep a log so a failed start can be diagnosed.
if [[ ! -t 1 ]]; then
  exec >>"$LOG_FILE" 2>&1
  echo "---- $(date -Iseconds) starting Music Genre Sorter ----"
fi

if [[ -z "${DISPLAY:-}" && -z "${WAYLAND_DISPLAY:-}" ]]; then
  echo "error: no graphical display is available (DISPLAY / WAYLAND_DISPLAY)." >&2
  echo "On WSL, use a Windows 11 WSLg session or an X server, then start the window again." >&2
  exit 1
fi

cd "$ROOT"
export PYTHONPATH="$ROOT${PYTHONPATH:+:$PYTHONPATH}"

if [[ -x "$ROOT/.venv/bin/music-genre-sorter-gui" ]]; then
  exec "$ROOT/.venv/bin/music-genre-sorter-gui" "$@"
fi

if [[ -x "$ROOT/.venv/bin/python" ]]; then
  exec "$ROOT/.venv/bin/python" -m music_genre_sorter.gui "$@"
fi

if command -v music-genre-sorter-gui >/dev/null 2>&1; then
  exec music-genre-sorter-gui "$@"
fi

if command -v python3 >/dev/null 2>&1; then
  exec python3 -m music_genre_sorter.gui "$@"
fi

echo "error: no Python interpreter found. Create .venv and install the project first." >&2
exit 1
