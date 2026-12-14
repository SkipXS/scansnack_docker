"""Tests for scan2pdf without a scanner: a fake device yields synthetic sheets."""

from __future__ import annotations

import datetime as dt
import io
import sys
from collections.abc import Iterator
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import scan2pdf  # noqa: E402
from scansnap.core.model import ScanSettings, Sheet  # noqa: E402


def page(text: bool) -> bytes:
    im = Image.new("RGB", (850, 1100), "white")
    if text:
        d = ImageDraw.Draw(im)
        for y in range(150, 950, 40):
            d.rectangle((100, y, 750, y + 15), fill="black")
    buf = io.BytesIO()
    im.save(buf, "JPEG", dpi=(100, 100))
    return buf.getvalue()


class FakeDevice:
    def __init__(self, sheets: list[Sheet]):
        self.sheets = sheets
        self.whiten: bool | None = None

    def scan(self, settings: ScanSettings, *, whiten: bool = False) -> Iterator[Sheet]:
        self.whiten = whiten
        yield from self.sheets


def pdf_pages(path: Path) -> int:
    return path.read_bytes().count(b"/Type /Page ")


def test_duplex_with_blank_back_sides(tmp_path: Path) -> None:
    dev = FakeDevice([Sheet(page(True), page(False), None), Sheet(page(True), page(True), None)])
    out = scan2pdf.scan_to_pdf(dev, ScanSettings("color", 300, True), tmp_path)
    assert out is not None and out.suffix == ".pdf"
    assert pdf_pages(out) == 3
    assert dev.whiten is True
    assert [p.name for p in tmp_path.iterdir()] == [out.name]  # no .part left behind


def test_keep_blank_pages(tmp_path: Path) -> None:
    dev = FakeDevice([Sheet(page(True), page(False), None)])
    out = scan2pdf.scan_to_pdf(dev, ScanSettings("color", 300, True), tmp_path, skip_blank=False)
    assert out is not None and pdf_pages(out) == 2


def test_only_blank_pages_writes_nothing(tmp_path: Path) -> None:
    dev = FakeDevice([Sheet(page(False), None, None)])
    assert scan2pdf.scan_to_pdf(dev, ScanSettings("gray", 300, False), tmp_path) is None
    assert list(tmp_path.iterdir()) == []


def test_name_collision_gets_suffix(tmp_path: Path) -> None:
    now = dt.datetime(2026, 12, 14, 10, 0, 0)
    a = scan2pdf.write_pdf(b"%PDF-1", tmp_path, "scan", now)
    b = scan2pdf.write_pdf(b"%PDF-2", tmp_path, "scan", now)
    assert a.name == "scan_2026-12-14_10-00-00.pdf"
    assert b.name == "scan_2026-12-14_10-00-00_2.pdf"


def device_kwargs(monkeypatch, **env: str) -> dict[str, object]:  # type: ignore[no-untyped-def]
    """Runs main() up to the first connect and returns what it passed to Device."""
    captured: dict[str, object] = {}

    class StubDevice:
        def __init__(self, *args: object, **kwargs: object):
            captured.update(kwargs)

        def connect(self) -> None:
            raise KeyboardInterrupt  # leave main() right away

        def disconnect(self) -> None:
            pass

    monkeypatch.setattr(scan2pdf, "Device", StubDevice)
    monkeypatch.setattr(scan2pdf.signal, "signal", lambda *a: None)
    monkeypatch.setenv("SCANNER_IP", "192.0.2.1")
    for key, value in env.items():
        monkeypatch.setenv(key, value)
    scan2pdf.main()
    return captured


def test_flip_pages(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    assert device_kwargs(monkeypatch)["rotate"] is True  # ScanSnack's default: 180°
    assert device_kwargs(monkeypatch, FLIP_PAGES="true")["rotate"] is False


def test_poll_interval(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    from scansnap.adapters.ix500 import device

    monkeypatch.setattr(device, "PAPER_POLL", device.PAPER_POLL)  # restored after the test
    device_kwargs(monkeypatch)
    assert device.PAPER_POLL == 5.0
    device_kwargs(monkeypatch, POLL_SECONDS="2.5")
    assert device.PAPER_POLL == 2.5


class FlakyDevice:
    """connect() fails while ``outcomes`` says False."""

    def __init__(self, outcomes: list[bool]):
        self.outcomes = outcomes

    def connect(self) -> None:
        if not self.outcomes.pop(0):
            raise ConnectionError("no iX500 answers at 192.0.2.1")


def run_attempts(outcomes: list[bool]) -> None:
    device = FlakyDevice(outcomes)
    state: str | None = scan2pdf.STARTING
    while device.outcomes:
        state = scan2pdf.keep_connected(device, state)


def log_lines(capsys) -> list[str]:  # type: ignore[no-untyped-def]
    return [line.split(" ", 2)[2] for line in capsys.readouterr().err.splitlines()]  # strip the timestamp


def test_sleeping_scanner_is_logged_once(capsys) -> None:  # type: ignore[no-untyped-def]
    # connected, then the scanner sleeps for 100 attempts (~50 min), then wakes up
    run_attempts([True] + [False] * 100 + [True, True])
    lines = log_lines(capsys)
    assert len(lines) == 4
    assert lines[0] == 'Ready: press "Scan" on the scanner.'
    assert lines[1].startswith("Scanner not reachable: no iX500 answers at 192.0.2.1.")
    assert lines[2:] == ["Scanner reachable again.", 'Ready: press "Scan" on the scanner.']


def test_scanner_off_at_start(capsys) -> None:  # type: ignore[no-untyped-def]
    run_attempts([False, False, False, True])
    lines = log_lines(capsys)
    assert len(lines) == 3
    assert lines[0].startswith("Scanner not reachable")
    assert lines[1:] == ["Scanner reachable again.", 'Ready: press "Scan" on the scanner.']


def test_new_error_is_logged(capsys) -> None:  # type: ignore[no-untyped-def]
    class TwoErrors:
        errors = [ConnectionError("no iX500 answers"), ConnectionError("no iX500 answers"), OSError("wrong password")]

        def connect(self) -> None:
            raise self.errors.pop(0)

    dev, state = TwoErrors(), scan2pdf.STARTING
    for _ in range(3):
        state = scan2pdf.keep_connected(dev, state)
    lines = log_lines(capsys)
    assert len(lines) == 2 and "wrong password" in lines[1]


def test_env_bool(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    for value, expected in [("true", True), ("0", False), ("NO", False), ("", True)]:
        monkeypatch.setenv("X", value)
        assert scan2pdf.env_bool("X", True) is expected
