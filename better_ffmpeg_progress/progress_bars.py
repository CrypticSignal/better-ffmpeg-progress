from __future__ import annotations

from types import TracebackType
from typing import TYPE_CHECKING, Any, TextIO

from .exceptions import FfmpegCommandError
from .models import estimate_final_size_mb

if TYPE_CHECKING:
    from rich.progress import Progress, TaskID
    from tqdm import tqdm


def _format_size(current_size_mb: float, estimated_size_mb: float | None) -> str:
    """
    Returns e.g. "(3.25 MB / ~14.33 MB)", "(3.25 MB)" while there is no estimate yet, or ""
    if FFmpeg has not reported a size (e.g. at the start, or when the output is "-f null").
    """
    # Also hide sizes that would display as "0.00 MB", such as a container header of a few bytes.
    if round(current_size_mb, 2) <= 0:
        return ""
    if estimated_size_mb is None:
        return f"({current_size_mb:.2f} MB)"
    return f"({current_size_mb:.2f} MB / ~{estimated_size_mb:.2f} MB)"


def _done_mark(stream: TextIO) -> str:
    """
    Returns "✓", or "OK" if the stream cannot encode it, e.g. when standard output is redirected
    on Windows, where its encoding is usually cp1252.
    """
    try:
        "✓".encode(getattr(stream, "encoding", None) or "utf-8")
    except (UnicodeEncodeError, LookupError):
        return "OK"
    return "✓"


def _with_size(text: str, current_size_mb: float, estimated_size_mb: float | None) -> str:
    size = _format_size(current_size_mb, estimated_size_mb)
    return f"{text} {size}" if size else text


def _make_labels(filename: str, done_mark: str, description: str | None) -> tuple[str, str]:
    if description is not None:
        return description, f"{done_mark} {description}"
    return f"Processing '{filename}'", f"{done_mark} Processed '{filename}'"


class ProgressDisplay:
    """
    Shows the progress of FFmpeg. Used as a context manager: update() is called each time FFmpeg
    reports its progress, and complete() is called if FFmpeg succeeds.
    This base class shows nothing.
    """

    def __enter__(self) -> ProgressDisplay:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        pass

    def update(self, secs: float, size_mb: float) -> None:
        pass

    def complete(self, size_mb: float) -> None:
        pass


class TextDisplay(ProgressDisplay):
    """Used when the duration is unknown, so percentage progress cannot be shown."""

    def __init__(self, filename: str, stream: TextIO, description: str | None = None) -> None:
        self._stream = stream
        done = _done_mark(stream)
        self._active_label, self._completed_label = _make_labels(filename, done, description)

    def __enter__(self) -> TextDisplay:
        print(f"{self._active_label}...", file=self._stream, flush=True)
        return self

    def complete(self, size_mb: float) -> None:
        print(_with_size(self._completed_label, size_mb, None), file=self._stream, flush=True)


class RichDisplay(ProgressDisplay):
    def __init__(
        self,
        filename: str,
        duration_secs: float,
        stream: TextIO,
        description: str | None = None,
    ) -> None:
        from rich.console import Console
        from rich.markup import escape
        from rich.progress import (
            BarColumn,
            Progress,
            TaskProgressColumn,
            TextColumn,
            TimeElapsedColumn,
            TimeRemainingColumn,
        )

        self._duration_secs = duration_secs
        done = _done_mark(stream)
        active_label, completed_label = _make_labels(filename, done, description)
        # Escape brackets in filenames/descriptions so Rich does not parse them as markup tags.
        self._description = escape(active_label)
        self._completed_description = escape(completed_label)
        self._progress_bar: Progress = Progress(
            TextColumn("[progress.description]{task.description}"),
            BarColumn(),
            TaskProgressColumn(),
            TimeElapsedColumn(),
            TimeRemainingColumn(compact=True),
            refresh_per_second=2,
            console=Console(file=stream),
        )
        self._task_id: TaskID | None = None

    def __enter__(self) -> RichDisplay:
        self._progress_bar.start()
        self._task_id = self._progress_bar.add_task(self._description, total=self._duration_secs)
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        self._progress_bar.stop()

    def update(self, secs: float, size_mb: float) -> None:
        assert self._task_id is not None
        estimated_size_mb = estimate_final_size_mb(size_mb, secs, self._duration_secs)
        self._progress_bar.update(
            self._task_id,
            completed=secs,
            description=_with_size(self._description, size_mb, estimated_size_mb),
        )

    def complete(self, size_mb: float) -> None:
        assert self._task_id is not None
        # Remove the time columns, which are no longer useful.
        self._progress_bar.columns = self._progress_bar.columns[:3]
        self._progress_bar.update(
            self._task_id,
            completed=self._duration_secs,
            description=_with_size(self._completed_description, size_mb, None),
        )


class TqdmDisplay(ProgressDisplay):
    def __init__(
        self,
        filename: str,
        duration_secs: float,
        stream: TextIO,
        description: str | None = None,
    ) -> None:
        try:
            from tqdm import tqdm as tqdm_cls
        except ImportError:
            raise FfmpegCommandError(
                "use_tqdm=True requires tqdm. Install it with: "
                "pip install better-ffmpeg-progress[tqdm]"
            ) from None

        self._tqdm_cls = tqdm_cls
        self._duration_secs = duration_secs
        self._stream = stream
        done = _done_mark(stream)
        self._active_label, self._completed_label = _make_labels(filename, done, description)
        self._progress_bar: tqdm[Any] | None = None

    def __enter__(self) -> TqdmDisplay:
        self._progress_bar = self._tqdm_cls(
            mininterval=0.5,
            total=self._duration_secs,
            desc=self._active_label,
            dynamic_ncols=True,
            bar_format="{desc} {bar} {percentage:.1f}% [{elapsed}<{remaining}, {rate_fmt}{postfix}]",
            file=self._stream,
        )
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        if self._progress_bar is not None:
            self._progress_bar.close()

    def update(self, secs: float, size_mb: float) -> None:
        assert self._progress_bar is not None
        self._progress_bar.set_postfix_str(
            _format_size(size_mb, estimate_final_size_mb(size_mb, secs, self._duration_secs)),
            refresh=False,
        )
        self._progress_bar.update(max(secs - self._progress_bar.n, 0.0))

    def complete(self, size_mb: float) -> None:
        assert self._progress_bar is not None
        self._progress_bar.set_description(self._completed_label, refresh=False)
        self._progress_bar.set_postfix_str(_format_size(size_mb, None), refresh=False)
        self._progress_bar.update(max(self._duration_secs - self._progress_bar.n, 0.0))
        self._progress_bar.refresh()


def make_display(
    filename: str,
    duration_secs: float | None,
    stream: TextIO,
    quiet: bool,
    use_tqdm: bool,
    description: str | None = None,
) -> ProgressDisplay:
    if quiet:
        return ProgressDisplay()
    if not duration_secs:
        return TextDisplay(filename, stream, description=description)
    if use_tqdm:
        return TqdmDisplay(filename, duration_secs, stream, description=description)
    return RichDisplay(filename, duration_secs, stream, description=description)
