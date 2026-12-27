"""Tkinter window for previewing and sorting a music folder."""

from __future__ import annotations

import io
import os
import queue
import re
import subprocess
import sys
import threading
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
import tkinter as tk

from music_genre_sorter.cli import build_parser, run
from music_genre_sorter.destination import destination_status_text, load_destination
from music_genre_sorter.mapper import DEFAULT_THRESHOLD
from music_genre_sorter.parallel import DEFAULT_WORKERS, MAX_WORKERS, MIN_WORKERS, validate_workers

WINDOWS_DRIVE = re.compile(r"^([A-Za-z]):[\\/](.*)$")
PROGRESS_LINE = re.compile(r"^\[(\d+)/(\d+)\] ")
NOISE_PREFIXES = (
    "[   INFO",
    "[ WARNING",
    "[   ERROR",
)
NOISE_MARKERS = (
    "tensorflow/",
    "Could not load dynamic library",
    "Ignore above cudart",
    "This TensorFlow binary is optimized",
    "To enable them in other operations",
    "failed call to cuInit",
    "kernel driver does not appear",
    "NodeDef mentions attribute",
)


def normalize_library_path(raw: str) -> Path:
    """Turn a folder string into a Path the sorter can scan.

    Ubuntu/WSL users can type or pick a Windows folder as /mnt/c/... .
    A pasted Windows path such as C:\\Users\\... is rewritten to that mount.
    """
    text = raw.strip().strip('"').strip("'")
    match = WINDOWS_DRIVE.match(text)
    if match:
        drive = match.group(1).lower()
        rest = match.group(2).replace("\\", "/")
        text = f"/mnt/{drive}/{rest}" if rest else f"/mnt/{drive}"
    return Path(text).expanduser()


def parse_threshold(raw: str) -> float:
    text = raw.strip()
    if not text:
        raise ValueError("Threshold is required")
    try:
        value = float(text)
    except ValueError as exc:
        raise ValueError("Threshold must be a number between 0 and 1") from exc
    if value < 0 or value > 1:
        raise ValueError("Threshold must be between 0 and 1")
    return value


def parse_workers(raw: str) -> int:
    text = raw.strip()
    if not text:
        raise ValueError("Workers is required")
    try:
        value = int(text)
    except ValueError as exc:
        raise ValueError(
            f"Workers must be a whole number between {MIN_WORKERS} and {MAX_WORKERS}"
        ) from exc
    try:
        return validate_workers(value)
    except ValueError as exc:
        raise ValueError(
            f"Workers must be between {MIN_WORKERS} and {MAX_WORKERS}. "
            "A higher number can use more memory."
        ) from exc


def default_browse_dir() -> str:
    windows_root = Path("/mnt/c")
    if windows_root.is_dir():
        return str(windows_root)
    return str(Path.home())


def run_sorter(
    root: Path,
    threshold: float,
    *,
    dry_run: bool,
    analyzer: object | None = None,
    workers: int = DEFAULT_WORKERS,
) -> int:
    """Run the existing CLI path: dry-run preview or a real sort."""
    parser = build_parser()
    argv = [str(root), "--threshold", str(threshold), "--workers", str(workers)]
    if dry_run:
        argv.append("--dry-run")
    args = parser.parse_args(argv)
    return run(args, analyzer=analyzer)


def planned_moves_from_log(log: str) -> list[str]:
    return [line.strip() for line in log.splitlines() if "PLAN " in line]


def is_runtime_noise(line: str) -> bool:
    stripped = line.strip()
    if not stripped:
        return True
    if stripped.startswith(NOISE_PREFIXES):
        return True
    return any(marker in stripped for marker in NOISE_MARKERS)


def summary_from_log(log: str) -> str:
    marker = "\nSummary\n"
    index = log.rfind(marker)
    if index == -1:
        if log.startswith("Summary\n"):
            return log.strip()
        return ""
    return log[index + 1 :].strip()


class _QueueWriter(io.TextIOBase):
    def __init__(self, output: queue.Queue[tuple[str, str]], channel: str) -> None:
        super().__init__()
        self._output = output
        self._channel = channel
        self._buffer = ""

    def write(self, data: str) -> int:  # type: ignore[override]
        if not data:
            return 0
        self._buffer += data
        while "\n" in self._buffer:
            line, self._buffer = self._buffer.split("\n", 1)
            self._output.put((self._channel, line))
        return len(data)

    def flush(self) -> None:
        if self._buffer:
            self._output.put((self._channel, self._buffer))
            self._buffer = ""


class SorterWindow:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("Music Genre Sorter")
        self.root.geometry("920x800")
        self.root.minsize(760, 640)
        self._busy = False
        self._messages: queue.Queue[tuple[str, str]] = queue.Queue()
        self._log_lines: list[str] = []
        self._worker: threading.Thread | None = None

        self.folder_var = tk.StringVar()
        self.threshold_var = tk.StringVar(value=str(DEFAULT_THRESHOLD))
        self.workers_var = tk.StringVar(value=str(DEFAULT_WORKERS))
        self.destination_var = tk.StringVar(value=destination_status_text())
        self.status_var = tk.StringVar(value="Choose a music folder, then preview the planned moves.")
        self.progress_var = tk.DoubleVar(value=0)

        self._build()
        self.folder_var.trace_add("write", lambda *_: self._refresh_destination())
        self.root.after(100, self._drain_messages)

    def _build(self) -> None:
        pad = {"padx": 10, "pady": 6}
        frame = ttk.Frame(self.root, padding=12)
        frame.pack(fill=tk.BOTH, expand=True)

        ttk.Label(frame, text="Music folder").grid(row=0, column=0, sticky="w")
        folder_row = ttk.Frame(frame)
        folder_row.grid(row=1, column=0, columnspan=3, sticky="ew", **pad)
        self.folder_entry = ttk.Entry(folder_row, textvariable=self.folder_var)
        self.folder_entry.pack(side=tk.LEFT, fill=tk.X, expand=True)
        ttk.Button(folder_row, text="Browse…", command=self.choose_folder).pack(side=tk.LEFT, padx=(8, 0))

        ttk.Label(frame, text="Destination").grid(row=2, column=0, sticky="w")
        ttk.Label(frame, textvariable=self.destination_var, wraplength=860).grid(
            row=3, column=0, columnspan=3, sticky="w", **pad
        )

        ttk.Label(frame, text="Threshold").grid(row=4, column=0, sticky="w")
        threshold_row = ttk.Frame(frame)
        threshold_row.grid(row=5, column=0, sticky="w", **pad)
        self.threshold_entry = ttk.Entry(threshold_row, textvariable=self.threshold_var, width=8)
        self.threshold_entry.pack(side=tk.LEFT)
        ttk.Label(threshold_row, text="Default 0.3. Lower scores go to Other/.").pack(side=tk.LEFT, padx=(8, 0))

        ttk.Label(frame, text="Workers").grid(row=6, column=0, sticky="w")
        workers_row = ttk.Frame(frame)
        workers_row.grid(row=7, column=0, sticky="w", **pad)
        self.workers_entry = ttk.Entry(workers_row, textvariable=self.workers_var, width=8)
        self.workers_entry.pack(side=tk.LEFT)
        ttk.Label(
            workers_row,
            text=f"Default {DEFAULT_WORKERS}. Maximum {MAX_WORKERS}. A higher number can use more memory.",
        ).pack(side=tk.LEFT, padx=(8, 0))

        button_row = ttk.Frame(frame)
        button_row.grid(row=8, column=0, sticky="w", **pad)
        self.preview_button = ttk.Button(button_row, text="Preview", command=self.preview)
        self.preview_button.pack(side=tk.LEFT)
        self.sort_button = ttk.Button(button_row, text="Sort", command=self.sort)
        self.sort_button.pack(side=tk.LEFT, padx=(8, 0))

        self.progress = ttk.Progressbar(frame, variable=self.progress_var, maximum=100)
        self.progress.grid(row=9, column=0, columnspan=3, sticky="ew", padx=10, pady=(4, 2))
        ttk.Label(frame, textvariable=self.status_var).grid(row=10, column=0, columnspan=3, sticky="w", padx=10)

        ttk.Label(frame, text="Planned moves and progress").grid(row=11, column=0, sticky="w", pady=(10, 0))
        log_frame = ttk.Frame(frame)
        log_frame.grid(row=12, column=0, columnspan=3, sticky="nsew", padx=10, pady=6)
        self.log = tk.Text(log_frame, height=16, wrap=tk.WORD, state=tk.DISABLED)
        scroll = ttk.Scrollbar(log_frame, command=self.log.yview)
        self.log.configure(yscrollcommand=scroll.set)
        self.log.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scroll.pack(side=tk.RIGHT, fill=tk.Y)

        ttk.Label(frame, text="Summary").grid(row=13, column=0, sticky="w")
        self.summary = tk.Text(frame, height=8, wrap=tk.WORD, state=tk.DISABLED)
        self.summary.grid(row=14, column=0, columnspan=3, sticky="ew", padx=10, pady=(4, 8))

        frame.columnconfigure(0, weight=1)
        frame.rowconfigure(12, weight=1)
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)

    def choose_folder(self) -> None:
        initial = self.folder_var.get().strip() or default_browse_dir()
        chosen = filedialog.askdirectory(
            title="Choose music folder",
            initialdir=initial if Path(initial).expanduser().exists() else default_browse_dir(),
            mustexist=True,
        )
        if chosen:
            self.folder_var.set(chosen)
            self._refresh_destination()

    def preview(self) -> None:
        self._start_run(dry_run=True)

    def sort(self) -> None:
        parsed = self._validated_inputs()
        if parsed is None:
            return
        root, threshold, workers = parsed
        destination = load_destination() or root
        confirmed = messagebox.askyesno(
            "Sort music",
            (
                f"Move files in {root} into subgenre folders under {destination}?\n\n"
                f"Threshold: {threshold}\n"
                f"Workers: {workers}\n"
                "Preview does not move files. Sort will move them.\n"
                "Existing files are never overwritten."
            ),
        )
        if confirmed:
            self._start_run(dry_run=False, parsed=parsed)

    def _validated_inputs(self) -> tuple[Path, float, int] | None:
        raw_folder = self.folder_var.get()
        if not raw_folder.strip():
            messagebox.showerror("Music folder", "Choose a music folder first.")
            return None
        root = normalize_library_path(raw_folder)
        if not root.is_dir():
            messagebox.showerror("Music folder", f"Folder does not exist: {root}")
            return None
        try:
            threshold = parse_threshold(self.threshold_var.get())
        except ValueError as exc:
            messagebox.showerror("Threshold", str(exc))
            return None
        try:
            workers = parse_workers(self.workers_var.get())
        except ValueError as exc:
            messagebox.showerror("Workers", str(exc))
            return None
        self.folder_var.set(str(root))
        self._refresh_destination(root)
        return root, threshold, workers

    def _start_run(
        self,
        *,
        dry_run: bool,
        parsed: tuple[Path, float, int] | None = None,
    ) -> None:
        if self._busy:
            return
        inputs = parsed if parsed is not None else self._validated_inputs()
        if inputs is None:
            return
        root, threshold, workers = inputs
        self._busy = True
        self._set_controls_enabled(False)
        self.progress_var.set(0)
        self._clear_text(self.log)
        self._clear_text(self.summary)
        self._log_lines = []
        mode = "Preview" if dry_run else "Sort"
        self.status_var.set(f"{mode} running on {root} with {workers} workers…")
        self._worker = threading.Thread(
            target=self._run_worker,
            args=(root, threshold, workers, dry_run),
            daemon=True,
        )
        self._worker.start()

    def _run_worker(self, root: Path, threshold: float, workers: int, dry_run: bool) -> None:
        argv = [
            sys.executable,
            "-u",
            "-m",
            "music_genre_sorter",
            str(root),
            "--threshold",
            str(threshold),
            "--workers",
            str(workers),
        ]
        if dry_run:
            argv.append("--dry-run")
        env = os.environ.copy()
        env["PYTHONUNBUFFERED"] = "1"
        try:
            process = subprocess.Popen(
                argv,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                bufsize=1,
                env=env,
            )
        except Exception as exc:
            self._messages.put(("err", f"FAILED: {exc}"))
            self._messages.put(("done", "1"))
            return

        def pump(stream: object, channel: str) -> None:
            if stream is None:
                return
            for line in stream:
                self._messages.put((channel, line.rstrip("\n")))

        readers = [
            threading.Thread(target=pump, args=(process.stdout, "out"), daemon=True),
            threading.Thread(target=pump, args=(process.stderr, "err"), daemon=True),
        ]
        for reader in readers:
            reader.start()
        code = process.wait()
        for reader in readers:
            reader.join()
        self._messages.put(("done", str(code)))

    def _drain_messages(self) -> None:
        try:
            while True:
                channel, payload = self._messages.get_nowait()
                if channel == "done":
                    self._finish_run(int(payload))
                    continue
                prefix = "" if channel == "out" else "error: "
                display = prefix + payload
                if channel == "err" and is_runtime_noise(payload):
                    continue
                if channel == "out" and is_runtime_noise(payload):
                    continue
                self._append_log(display)
                match = PROGRESS_LINE.match(payload)
                if match:
                    current, total = int(match.group(1)), int(match.group(2))
                    if total:
                        self.progress_var.set(current * 100 / total)
                        self.status_var.set(f"Processing {current} of {total}…")
        except queue.Empty:
            pass
        self.root.after(100, self._drain_messages)

    def _finish_run(self, code: int) -> None:
        log = "\n".join(self._log_lines)
        summary = summary_from_log(log)
        if summary:
            self._set_text(self.summary, summary)
        if code == 0:
            self.progress_var.set(100)
            self.status_var.set("Finished.")
        else:
            self.status_var.set("Finished with errors. See the log.")
        self._busy = False
        self._set_controls_enabled(True)
        self._refresh_destination()

    def _refresh_destination(self, scan_root: Path | None = None) -> None:
        if scan_root is None:
            raw = self.folder_var.get().strip()
            if raw:
                try:
                    scan_root = normalize_library_path(raw)
                except Exception:
                    scan_root = None
        self.destination_var.set(destination_status_text(scan_root))

    def _append_log(self, line: str) -> None:
        self._log_lines.append(line)
        self.log.configure(state=tk.NORMAL)
        self.log.insert(tk.END, line + "\n")
        self.log.see(tk.END)
        self.log.configure(state=tk.DISABLED)

    def _set_text(self, widget: tk.Text, value: str) -> None:
        widget.configure(state=tk.NORMAL)
        widget.delete("1.0", tk.END)
        widget.insert(tk.END, value)
        widget.configure(state=tk.DISABLED)

    def _clear_text(self, widget: tk.Text) -> None:
        self._set_text(widget, "")

    def _set_controls_enabled(self, enabled: bool) -> None:
        state = tk.NORMAL if enabled else tk.DISABLED
        self.preview_button.configure(state=state)
        self.sort_button.configure(state=state)
        self.folder_entry.configure(state=state)
        self.threshold_entry.configure(state=state)
        self.workers_entry.configure(state=state)


def main(argv: list[str] | None = None) -> int:
    del argv
    try:
        window = tk.Tk()
    except tk.TclError as exc:
        print(f"error: could not open the desktop window: {exc}", file=sys.stderr)
        print("On Ubuntu, install Tkinter with: sudo apt install python3-tk", file=sys.stderr)
        return 1
    SorterWindow(window)
    window.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
