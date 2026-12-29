# Music Genre Sorter

Command-line tool that classifies local electronic music files by subgenre from the audio itself, then moves each file into a matching folder. Classification uses Essentia's MAEST Discogs models. Artist, title, and genre tags are read with mutagen only for logging; they are never used to choose a bucket.

## What it does

1. Recursively scans a library for `.mp3`, `.flac`, `.wav`, `.aiff`, and `.aif`. Folders whose names are subgenre buckets (`House`, `Techno`, `Minimal Techno`, `Other`, and the rest of the bucket list) are skipped. Incoming tracks belong in dated or numbered folders such as `202612`.
2. Before analysis, skips any file larger than 50 MB. The file stays where it is, the log prints `SKIP too large to analyze safely`, and the next file continues. Skipped files are not moved into `Other/`. The summary counts those skips. Preview prints the same skip and does not delete a folder just because a file was skipped. Files of 50 MB or smaller, including ordinary songs of a few MB, are loaded as mono 16 kHz audio with Essentia. By default, tracks are analyzed one at a time: the current file is shown, classified, and moved or planned before the next file starts. `--workers` and the window **Workers** field can raise that, up to 4. Workers above 1 still analyze several tracks at a time and place files after that batch.
3. Extracts MAEST embeddings with `discogs-maest-30s-pw-519l` and scores 519 Discogs style labels with `genre_discogs519-discogs-maest-30s-pw-519l-1.pb`. The default uses one MAEST model. A higher worker count loads one MAEST model per worker.
4. Maps the highest-scoring label to a subgenre bucket. If that score is below `--threshold` (default `0.3`) or the label cannot be mapped, the file goes to `Other/`.
5. Moves the file into a subgenre folder. With Workers at 1, that move happens as soon as the file is classified. The first successful sort creates those folders in the chosen library folder and remembers that destination. Later sorts of other folders move classified files into the same shared subgenre folders. Preview, the command line, and the desktop window all use this rule. Files already in a style folder are not scanned again. Existing files are never overwritten; a numeric suffix is appended on a name clash. After a successful sort, a dated or numbered source folder is deleted when it no longer contains any audio file. Style folders are never deleted. A source folder stays if any audio remains, including a track that failed to move or that was skipped for size. Preview does not delete folders.
6. Writes `analysis_results.json` (top 5 Discogs labels and scores per file) and `low_confidence.json` (files whose top score is below the threshold) into the folder being scanned, then prints a summary that includes the destination in use.

Target buckets: House, Deep House, Tech House, Progressive House, Electro House, Acid House, Garage House, Euro House, Tribal House, Minimal House, Techno, Acid Techno, Dub Techno, Minimal Techno, Hard Techno, Deep Techno, Industrial Techno, Electro, Electroclash, Breakbeat, Breaks, Big Beat, Progressive Breaks, Broken Beat, Drum & Bass, Jungle, Dubstep, UK Garage, Speed Garage, Bassline, Trance, Progressive Trance, Tech Trance, Psy-Trance, Goa Trance, Hard Trance, Ambient, Dark Ambient, Drone, Downtempo, Trip-Hop, IDM, Experimental, Glitch, Hardcore, Gabber, Hardstyle, Happy Hardcore, Speedcore, Synthwave, Vaporwave, Chiptune, Disco, Nu-Disco, EBM, Industrial, New Beat, New Wave, Eurodance, Eurobeat, Freestyle, and Other.

The Discogs 519 taxonomy does not include dedicated `Acid Techno`, `Industrial Techno`, or `Minimal House` labels. Those folders still exist. Nearby styles are mapped to the closest available bucket; see `sample_mapping.md`.

## Requirements

- Python 3.10 or newer
- `essentia-tensorflow` (Essentia with TensorFlow support)
- `mutagen`
- `numpy`
- FFmpeg libraries so Essentia can decode mp3/flac (a system `ffmpeg` install is enough on most Linux machines)
- For the desktop window: Tkinter (`python3-tk` on Ubuntu)

On this project's verification machine (Linux x86_64, Python 3.12), an unpinned `pip install essentia-tensorflow` selected `2.1b6.dev1389`, because the newer PyPI release `2.1b6.dev1438` currently publishes only CPython 3.14 wheels. Version `2.1b6.dev1389` imported successfully and exposed `TensorflowPredictMAEST`. If a later unpinned install fails on Python 3.10–3.13, pin that working build:

```bash
pip install 'essentia-tensorflow==2.1b6.dev1389'
```

CPU inference is supported. The CUDA messages printed by TensorFlow can be ignored when no GPU is present.

## Installation

```bash
cd /path/to/music-genre-sorter
python3 -m venv .venv
source .venv/bin/activate
pip install -U pip
pip install -r requirements.txt
pip install -e .
```

For tests:

```bash
pip install -r requirements-dev.txt
pytest
```

The mapper, scanner, organizer, and CLI dry-run tests do not load the MAEST model.

## Model download

On first analysis run, the tool downloads these official Essentia files and caches them in `~/.cache/essentia/`:

| File | Official URL | Size |
| --- | --- | --- |
| `discogs-maest-30s-pw-519l-2.pb` | https://essentia.upf.edu/models/feature-extractors/maest/discogs-maest-30s-pw-519l-2.pb | 347,996,675 bytes |
| `discogs-maest-30s-pw-519l-2.json` | https://essentia.upf.edu/models/feature-extractors/maest/discogs-maest-30s-pw-519l-2.json | 23,232 bytes |
| `genre_discogs519-discogs-maest-30s-pw-519l-1.pb` | https://essentia.upf.edu/models/classification-heads/genre_discogs519/genre_discogs519-discogs-maest-30s-pw-519l-1.pb | 1,616,096 bytes |
| `genre_discogs519-discogs-maest-30s-pw-519l-1.json` | https://essentia.upf.edu/models/classification-heads/genre_discogs519/genre_discogs519-discogs-maest-30s-pw-519l-1.json | 19,463 bytes |

Downloads retry with backoff and print progress. Cached files are reused when the size matches.

The official Essentia classifier example uses the v2 embedding graph `discogs-maest-30s-pw-519l-2.pb` with output `PartitionedCall/Identity_12`, then the classification head `genre_discogs519-discogs-maest-30s-pw-519l-1.pb`. This tool follows that pipeline. Patch scores are averaged to a track-level ranking. `lastPatchMode=repeat` is set so tracks shorter than one 30-second patch still produce scores.

Pre-download only:

```bash
music-genre-sorter /path/to/music --download-only
```

## Usage

```bash
music-genre-sorter /path/to/music
```

Preview moves without touching files:

```bash
music-genre-sorter /path/to/music --dry-run
```

Raise the confidence cutoff:

```bash
music-genre-sorter /path/to/music --threshold 0.45
```

The default analyzes, then moves, one track at a time. Raise the worker count only when the machine has enough memory:

```bash
music-genre-sorter /path/to/music
music-genre-sorter /path/to/music --workers 2
```

The worker count is capped at 4. `1` is the default. With Workers at 1, each file is shown, classified, and moved before the next file starts. A higher number can use more memory, because each worker loads the MAEST model, and files are placed after that analysis batch. Preview (`--dry-run`) and Sort both use this setting. Preview never moves files. If one track fails, the other tracks still finish. A file larger than 50 MB is skipped for size, left in place, and not moved into `Other/`.

Equivalent module invocation:

```bash
python -m music_genre_sorter /path/to/music --dry-run
```

The first successful sort (not a preview) creates subgenre folders such as `/path/to/music/Deep House/` and remembers `/path/to/music` as the destination. The command line prints that destination at the start of every run. Put new downloads in a dated or numbered folder such as `/path/to/music/202612/`. Scanning `/path/to/music` skips the style folders and classifies the tracks in `202612`. After those tracks move into the shared style folders, `202612` is removed if no audio file is left in it. A later command such as `music-genre-sorter /path/to/other-folder` scans the new folder and moves files into the remembered destination. It does not create a second set of style folders inside `/path/to/other-folder`.

`--dry-run` / Preview uses the same destination and prints the planned shared paths, without moving files, remembering a destination, or deleting source folders. The remembered path is stored in `~/.config/music-genre-sorter/destination.json` (or under `$XDG_CONFIG_HOME` when that variable is set).

## Desktop window (Ubuntu / WSL)

Paulo runs this tool from Ubuntu under WSL because `essentia-tensorflow` has no Windows wheels. The same Ubuntu environment can open a Tkinter window.

Install Tkinter if the window fails to start (`No module named 'tkinter'`):

```bash
sudo apt update
sudo apt install python3-tk
```

From the project virtualenv:

```bash
cd /path/to/music-genre-sorter
source .venv/bin/activate
music-genre-sorter-gui
```

Equivalent module invocation:

```bash
python -m music_genre_sorter.gui
```

In the window:

1. Click **Browse…** and pick the music folder, or type the path. Windows folders are available in WSL as `/mnt/c/...` (for example `/mnt/c/Users/Paulo/Music`). A pasted `C:\Users\...` path is rewritten to that mount.
2. Check **Destination**. Before the first sort it names the chosen folder and notes that the first successful sort will remember it. After that sort it names the shared library folder that later sorts will use.
3. Leave **Threshold** at `0.3` unless you want a stricter cutoff.
4. Leave **Workers** at `1` unless you want more than one track analyzed at a time. The maximum is `4`. A higher number can use more memory.
5. Click **Preview** to run the existing dry-run path. Planned moves appear in the log and show the shared destination; files stay where they are and no folder is deleted. A file larger than 50 MB is shown as skipped for size and is not planned into `Other/`.
6. Click **Sort**, confirm, and the tool moves files with the same rules as the command-line sorter, including reuse of the remembered destination and removal of emptied dated or numbered source folders. A skipped oversized file stays in its source folder, so that folder is not deleted only because of the skip.

The window shows the current file as each track starts, and the progress bar moves as each file starts or finishes. Classification runs in a separate process so the window can keep updating while a track is scored. With Workers at 1, a classified file is moved before the next file starts. The window log shows the size-skip line when a file is too large to analyze. Preview and Sort both use the Workers setting. Classification and thresholds are unchanged. Preview still moves nothing.

### Desktop shortcut (Ubuntu)

Install a launcher icon so the window can be opened from the desktop. From the project folder:

```bash
cd /path/to/music-genre-sorter
chmod +x scripts/launch-gui.sh scripts/install-desktop-shortcut.sh
./scripts/install-desktop-shortcut.sh
```

The installer copies the launcher to `~/.local/share/music-genre-sorter/`, writes `Music Genre Sorter` onto the Ubuntu desktop, and adds the same entry to the applications menu. The launcher starts `music-genre-sorter-gui` from the project's `.venv` when that virtualenv exists.

Double-click **Music Genre Sorter**. On first launch Ubuntu may ask you to allow launching or to trust the shortcut; choose Allow / Trust.

If the window does not appear, read `~/.cache/music-genre-sorter/launcher.log`. Install Tkinter with `sudo apt install python3-tk` when the log says Tkinter is missing.

### Windows desktop shortcut (WSL)

Keep using Ubuntu under WSL. In the Ubuntu terminal, from the project folder:

```bash
cd /path/to/music-genre-sorter
./scripts/install-desktop-shortcut.sh
```

When a Windows desktop folder is reachable, the same installer writes **Music Genre Sorter** on that desktop. The shortcut starts `wsl.exe`, which runs the Ubuntu launcher and opens the Tkinter window through WSLg.

If the installer cannot create a `.lnk` file, it writes `Music Genre Sorter.bat` instead. Double-click that file to start the same WSL window.

WSLg (Windows 11, or Windows 10 with the WSLg update) is required for the Linux window to appear on the Windows desktop. After a project path change, run the installer again.

After the first successful sort, files live in folders such as `/path/to/music/Deep House/` and `/path/to/music/Other/`. Sorting another music folder afterwards moves its classified files into those same folders. Re-running the tool on the destination library skips the style folders, so already sorted tracks are not classified again. An emptied dated or numbered source folder such as `202612` is removed after a successful sort.

## CLI options

| Option | Description |
| --- | --- |
| `root` | Folder to scan recursively. Style folders are skipped. After the first successful sort, classified files move into the remembered destination rather than into new subgenre folders under `root`. |
| `--threshold FLOAT` | Minimum top Discogs score required to leave `Other/`. Default: `0.3` |
| `--workers INT` | Number of tracks to analyze at a time. Default: `1`. Maximum: `4`. With `1`, each file is shown, classified, and moved before the next file starts. A higher number can use more memory, because each worker loads the MAEST model. |
| `--dry-run` | Print planned operations, including the shared destination, and write JSON reports; do not move files, remember a destination, or delete source folders |
| `--cache-dir PATH` | Model cache directory. Default: `~/.cache/essentia/` |
| `--download-only` | Download and cache the model files, then exit |
| `--force-download` | Redownload model files even if they are already cached |
| `-h`, `--help` | Show help |

## Output files

Written into the folder being scanned, or into the shared destination when the scanned folder is a dated or numbered source folder that may be removed:

- `analysis_results.json` — per file: path, mutagen artist/title/genre, top 5 Discogs labels and scores, chosen bucket, destination, and action
- `low_confidence.json` — files whose highest score is below `--threshold`

Stdout ends with total files processed, failure count, skip count, and count per bucket.

## Mapping

`sample_mapping.md` lists every `Electronic---` Discogs style and the bucket it maps to, plus a few cross-genre aliases (`Funk / Soul---Disco`, `Hip Hop---Electro`, `Hip Hop---Trip Hop`). Any other non-electronic top label maps to `Other`.
