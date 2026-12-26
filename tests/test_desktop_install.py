import os
import stat
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INSTALLER = ROOT / "scripts" / "install-desktop-shortcut.sh"
LAUNCHER = ROOT / "scripts" / "launch-gui.sh"
ICON = ROOT / "assets" / "music-genre-sorter.png"
TEMPLATE = ROOT / "scripts" / "music-genre-sorter.desktop.in"


def test_desktop_assets_exist() -> None:
    assert LAUNCHER.is_file()
    assert os.access(LAUNCHER, os.X_OK)
    assert INSTALLER.is_file()
    assert os.access(INSTALLER, os.X_OK)
    assert ICON.is_file()
    assert TEMPLATE.is_file()
    text = LAUNCHER.read_text(encoding="utf-8")
    assert ".venv/bin/music-genre-sorter-gui" in text
    assert ".venv/bin/python" in text


def test_installer_writes_ubuntu_desktop_shortcut(tmp_path: Path) -> None:
    desktop = tmp_path / "Desktop"
    home = tmp_path / "home"
    home.mkdir()
    env = os.environ.copy()
    env["HOME"] = str(home)
    env["XDG_DATA_HOME"] = str(home / ".local" / "share")
    env["MUSIC_GENRE_SORTER_DESKTOP_DIR"] = str(desktop)

    result = subprocess.run(
        [str(INSTALLER), "--desktop-dir", str(desktop), "--skip-windows"],
        check=True,
        capture_output=True,
        text=True,
        env=env,
        cwd=ROOT,
    )
    shortcut = desktop / "music-genre-sorter.desktop"
    assert shortcut.is_file()
    assert shortcut.stat().st_mode & stat.S_IXUSR
    body = shortcut.read_text(encoding="utf-8")
    assert "Name=Music Genre Sorter" in body
    assert "launch-gui.sh" in body
    assert "music-genre-sorter.png" in body
    assert "@EXEC@" not in body
    copied = home / ".local" / "share" / "music-genre-sorter" / "launch-gui.sh"
    assert copied.is_file()
    root_file = home / ".local" / "share" / "music-genre-sorter" / "music-genre-sorter.root"
    assert root_file.read_text(encoding="utf-8").strip() == str(ROOT)
    assert "Ubuntu desktop shortcut" in result.stdout
