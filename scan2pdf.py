"""Headless ScanSnap iX500 → PDF for Paperless-ngx.

Waits for the Scan button on the scanner, scans every sheet in the feeder and drops one PDF per job
into the output folder (normally Paperless' consume folder). Built on ScanSnack (github.com/elte0/scansnack).

Configuration comes from environment variables, so it can be set in any NAS Docker UI:

    SCANNER_IP        IP address of the iX500 (required)
    SCANNER_PASSWORD  scanner Wi-Fi password (default: last four digits of the serial)
    OUTPUT_DIR        where the PDFs go (default /consume)
    SCAN_MODE         color | gray (default color)
    SCAN_DPI          150 | 200 | 300 | 600 (default 300; other values are rounded)
    SCAN_DUPLEX       true | false (default true)
    SKIP_BLANK        drop blank pages (default true)
    WHITEN            set the paper colour to white (default true)
    CROP              crop each page to the paper (default true)
    FLIP_PAGES        turn the pages the other way up (default false): ScanSnack rotates the iX500's
                      images by 180°; set this if your pages come out upside down
    PAGE_SIZE         auto, a4, letter, … (default auto)
    POLL_SECONDS      how often the paper sensor is asked (default 5; ScanSnack uses 0.25 for the app's
                      paper indicator, which a button-driven scanner does not need)
    FILENAME_PREFIX   start of the file name (default scan)
    IDENTITY_FILE     host identity (default $XDG_CONFIG_HOME/scansnap-bridge/ix500.json)
"""

from __future__ import annotations

import datetime as dt
import os
import queue
import signal
import sys
from collections.abc import Iterable
from pathlib import Path
from typing import Protocol

from scansnap.adapters.ix500 import device as ix500_device
from scansnap.adapters.ix500 import wire
from scansnap.adapters.ix500.control import RegistrationError
from scansnap.adapters.ix500.device import Device, nearest_dpi
from scansnap.adapters.ix500.identity import DEFAULT_PATH
from scansnap.adapters.ix500.scanner import PAGE_SIZES
from scansnap.core.errors import FeedError, NoPaper
from scansnap.core.images import is_blank
from scansnap.core.model import ScanSettings, Sheet
from scansnap.core.pdf import jpegs_to_pdf

RETRY_SECONDS = 30


class Scanner(Protocol):
    def scan(self, settings: ScanSettings, *, whiten: bool = False) -> Iterable[Sheet]: ...


def log(msg: str) -> None:
    print(f"{dt.datetime.now():%Y-%m-%d %H:%M:%S} {msg}", file=sys.stderr, flush=True)


def env_bool(name: str, default: bool) -> bool:
    value = os.environ.get(name)
    if value is None or value.strip() == "":
        return default
    return value.strip().lower() in ("1", "true", "yes", "on")


def collect_pages(sheets: Iterable[Sheet], skip_blank: bool) -> tuple[list[bytes], int]:
    """JPEG pages in feed order (front, back, front, …) and the number of blank pages dropped."""
    pages: list[bytes] = []
    skipped = 0
    for sheet in sheets:
        for side in (sheet.front, sheet.back):
            if side is None:
                continue
            if skip_blank and is_blank(side):
                skipped += 1
                continue
            pages.append(side)
    return pages, skipped


def write_pdf(pdf: bytes, out_dir: Path, prefix: str, now: dt.datetime | None = None) -> Path:
    """Writes atomically: Paperless only ever sees the finished file.

    The temporary name starts with a dot and ends in .part, which Paperless does not consume.
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = (now or dt.datetime.now()).strftime("%Y-%m-%d_%H-%M-%S")
    target = out_dir / f"{prefix}_{stamp}.pdf"
    n = 2
    while target.exists():
        target = out_dir / f"{prefix}_{stamp}_{n}.pdf"
        n += 1
    tmp = out_dir / f".{target.name}.part"
    with open(tmp, "wb") as f:
        f.write(pdf)
        f.flush()
        os.fsync(f.fileno())
    os.chmod(tmp, 0o666)  # Paperless often runs as another user and deletes the file after consuming
    os.replace(tmp, target)
    return target


def scan_to_pdf(
    device: Scanner,
    settings: ScanSettings,
    out_dir: Path,
    *,
    skip_blank: bool = True,
    whiten: bool = True,
    prefix: str = "scan",
) -> Path | None:
    """One scan job: all sheets in the feeder → one PDF. None if every page was blank."""
    pages, skipped = collect_pages(device.scan(settings, whiten=whiten), skip_blank)
    if skipped:
        log(f"{skipped} blank page(s) dropped")
    if not pages:
        log("Only blank pages, no PDF written")
        return None
    path = write_pdf(jpegs_to_pdf(pages, nearest_dpi(settings.dpi)), out_dir, prefix)
    log(f"{len(pages)} page(s) → {path}")
    return path


class Connectable(Protocol):
    def connect(self) -> None: ...


STARTING = "starting"  # connection state before the first attempt


def keep_connected(device: Connectable, state: str | None) -> str | None:
    """Connects or re-registers if needed and returns the new state: None when connected, else the error.

    Logs only changes, so a scanner that sleeps for hours (auto power-off) does not fill the log with one
    failed attempt every RETRY_SECONDS.
    """
    try:
        device.connect()
    except (OSError, wire.ProtocolError, RegistrationError) as e:
        error = str(e) or type(e).__name__
        if error != state:
            log(f"Scanner not reachable: {error}. Retrying every {RETRY_SECONDS} s; next message when it is back.")
        return error
    if state is not None:
        if state != STARTING:
            log("Scanner reachable again.")
        log('Ready: press "Scan" on the scanner.')
    return None


def _sigterm(_signum: int, _frame: object) -> None:
    raise KeyboardInterrupt  # docker stop: leave the main loop and disconnect cleanly


def main() -> None:
    ip = os.environ.get("SCANNER_IP", "").strip()
    if not ip:
        sys.exit("SCANNER_IP is not set.")
    mode = os.environ.get("SCAN_MODE", "color").strip().lower()
    if mode not in ("color", "gray"):
        sys.exit(f"SCAN_MODE must be color or gray, not {mode!r}.")
    page = os.environ.get("PAGE_SIZE", "auto").strip().lower()
    if page not in PAGE_SIZES:
        sys.exit(f"PAGE_SIZE must be one of {', '.join(sorted(PAGE_SIZES))}, not {page!r}.")
    settings = ScanSettings(mode, nearest_dpi(int(os.environ.get("SCAN_DPI", "300"))), env_bool("SCAN_DUPLEX", True))
    out_dir = Path(os.environ.get("OUTPUT_DIR", "/consume"))
    prefix = os.environ.get("FILENAME_PREFIX", "scan").strip() or "scan"
    skip_blank, whiten = env_bool("SKIP_BLANK", True), env_bool("WHITEN", True)
    identity = Path(os.environ.get("IDENTITY_FILE") or DEFAULT_PATH)
    try:
        poll = float(os.environ.get("POLL_SECONDS") or 5)
    except ValueError:
        sys.exit("POLL_SECONDS must be a number of seconds.")
    if poll <= 0:
        sys.exit("POLL_SECONDS must be greater than 0.")
    # The poller reads this module constant on every round. It also notices a scanner that vanished
    # without a power-off notice (4 failed polls in a row), so it is slowed down, not switched off.
    ix500_device.PAPER_POLL = poll

    signal.signal(signal.SIGTERM, _sigterm)
    presses: queue.Queue[None] = queue.Queue()
    device = Device(
        ip,
        identity,
        password=os.environ.get("SCANNER_PASSWORD") or None,
        page=page,
        crop=env_bool("CROP", True),
        rotate=not env_bool("FLIP_PAGES", False),
        on_button=lambda: presses.put(None),
    )
    log(
        f"Scanner {ip}: {settings.mode}, {settings.dpi} dpi, {'duplex' if settings.duplex else 'simplex'}, "
        f"skip blank {skip_blank}, whiten {whiten}, paper poll {poll:g} s → {out_dir}"
    )
    try:
        state: str | None = keep_connected(device, STARTING)
        while True:
            try:
                presses.get(timeout=RETRY_SECONDS)
            except queue.Empty:
                # also re-registers if a power-on notice was missed
                state = keep_connected(device, state)
                continue
            log("Scan button pressed")
            try:
                scan_to_pdf(device, settings, out_dir, skip_blank=skip_blank, whiten=whiten, prefix=prefix)
            except NoPaper:
                log("No paper in the feeder.")
            except FeedError as e:
                log(f"Feed error: {e}. Nothing was written; scan the sheets again.")
            except Exception as e:  # noqa: BLE001 – keep waiting for the next button press
                log(f"Scan failed: {e!r}")
    except KeyboardInterrupt:
        log("Stopping")
    finally:
        device.disconnect()


if __name__ == "__main__":
    main()
