import json
import subprocess
import shutil

import pytest

from better_ffmpeg_progress import FfmpegProcess

pytestmark = pytest.mark.skipif(
    not shutil.which("ffmpeg") or not shutil.which("ffprobe"),
    reason="FFmpeg and FFprobe required",
)


@pytest.mark.parametrize("duration", ["+1", "+1s", "+1000ms", "1"])
def test_positive_signed_trim_duration(tmp_path, duration):
    source = tmp_path / "source.mkv"
    output = tmp_path / "trimmed.mkv"
    subprocess.run([
        "ffmpeg", "-v", "error", "-f", "lavfi", "-i",
        "color=blue:size=32x32:rate=10:d=2", "-c:v", "ffv1", str(source)
    ], check=True, timeout=30)
    process = FfmpegProcess([
        "ffmpeg", "-i", str(source), "-t", duration, "-c:v", "ffv1", str(output)
    ], ffmpeg_log_file=tmp_path / "ffmpeg.log", quiet=True)
    process.run(timeout=30)
    actual = json.loads(subprocess.check_output([
        "ffprobe", "-v", "error", "-show_format", "-of", "json", str(output)
    ], timeout=30))["format"]["duration"]
    assert float(actual) == pytest.approx(1, abs=0.1)
    assert process.duration_secs == pytest.approx(1, abs=0.1)
