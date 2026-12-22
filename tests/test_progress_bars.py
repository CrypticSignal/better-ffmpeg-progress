import io
import sys

import pytest

from better_ffmpeg_progress import FfmpegCommandError, FfmpegLogLevel, FfmpegProgress
from better_ffmpeg_progress.progress_bars import RichDisplay, TextDisplay, TqdmDisplay


def test_rich_display_escapes_markup_in_filename():
    stream = io.StringIO()
    filename = "[1080p] movie [/bad] [red].mkv"
    with RichDisplay(filename, 10.0, stream) as display:
        display.update(5.0, 2.5)
        display.complete(5.0)
    output = stream.getvalue()
    assert "[1080p] movie [/bad] [red].mkv" in output
    assert "(5.00 MB)" in output


def test_rich_display_custom_description_escapes_markup():
    stream = io.StringIO()
    with RichDisplay("in.mkv", 10.0, stream, description="Encoding [1/2] [/tag]") as display:
        display.update(5.0, 2.0)
        display.complete(4.0)
    output = stream.getvalue()
    assert "Encoding [1/2] [/tag]" in output
    assert "Processing" not in output


def test_text_display_shows_size_and_custom_description():
    stream = io.StringIO()
    with TextDisplay("video.mkv", stream) as display:
        display.complete(3.25)
    assert stream.getvalue() == "Processing 'video.mkv'...\n✓ Processed 'video.mkv' (3.25 MB)\n"

    stream = io.StringIO()
    with TextDisplay("video.mkv", stream, description="Remuxing clip") as display:
        display.complete(0.0)
    assert stream.getvalue() == "Remuxing clip...\n✓ Remuxing clip\n"


def test_tqdm_display_defers_output_until_enter_and_updates():
    stream = io.StringIO()
    display = TqdmDisplay("clip.mkv", 10.0, stream, description="Converting clip")
    assert stream.getvalue() == ""
    with display:
        display.update(5.0, 2.5)
        display.complete(5.0)
    output = stream.getvalue()
    assert "Converting clip" in output
    assert "100.0%" in output
    assert "(5.00 MB)" in output


def test_tqdm_display_missing_tqdm(monkeypatch):
    monkeypatch.setitem(sys.modules, "tqdm", None)
    with pytest.raises(FfmpegCommandError, match=r"better-ffmpeg-progress\[tqdm\]"):
        TqdmDisplay("clip.mkv", 10.0, io.StringIO())


def test_ffmpeg_progress_properties():
    p = FfmpegProgress(secs=25.0, duration_secs=100.0, size_mb=10.0, speed=2.5)
    assert p.percentage == pytest.approx(25.0)
    assert p.estimated_size_mb == pytest.approx(40.0)
    assert p.eta_secs == pytest.approx(30.0)

    unknown = FfmpegProgress(secs=10.0, duration_secs=None, size_mb=5.0, speed=2.0)
    assert unknown.percentage is None
    assert unknown.estimated_size_mb is None
    assert unknown.eta_secs is None

    no_speed = FfmpegProgress(secs=10.0, duration_secs=100.0, size_mb=5.0, speed=0.0)
    assert no_speed.eta_secs is None

    early = FfmpegProgress(secs=0.5, duration_secs=100.0, size_mb=1.0, speed=1.0)
    assert early.estimated_size_mb is None


def test_ffmpeg_log_level_is_str_enum():
    assert FfmpegLogLevel.ERROR == "error"
    assert str(FfmpegLogLevel.WARNING) == "warning"
    assert FfmpegLogLevel.INFO.value == "info"
