from __future__ import annotations

import contextlib
import errno
import math
import os
import re
import shlex
import subprocess
import sys
import threading
import time
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import IO, Any, TextIO
from urllib.parse import urlsplit

from .enums import FfmpegLogLevel
from .exceptions import (
    FfmpegCommandError,
    FfmpegProcessError,
    FfmpegProcessInterruptedError,
    FfmpegProcessTimeoutError,
    FfmpegProcessUserCancelledError,
)
from .models import FfmpegProgress, FfmpegResult
from .progress_bars import make_display
from .terminate_process import parent_death_signal_setter, terminate_ffmpeg_process
from .utils import (
    build_failure_message,
    find_ffprobe,
    get_expected_output_duration,
    get_inputs,
    is_lavfi_input,
    is_local_file_input,
    is_null_device,
    is_pipe_input,
    is_protocol_input,
    is_stdin_input,
    logger,
    normalize_command,
    probe_media,
    read_progress,
    truncate_filename,
    validate_ffmpeg_command,
    writes_to_stdout,
)

_MAX_FILENAME_LENGTH = 60

ProgressCallback = Callable[[float, float | None, float], None]
ProgressHandler = Callable[[FfmpegProgress], None]


def _safe_filename(name: str) -> str:
    """Replaces characters that are not valid in filenames on every OS."""
    return re.sub(r"[^\w.,-]", "_", name)


def _require_tqdm() -> None:
    try:
        import tqdm  # noqa: F401
    except ImportError:
        raise FfmpegCommandError(
            "use_tqdm=True requires tqdm. Install it with: pip install better-ffmpeg-progress[tqdm]"
        ) from None


def _parse_log_level(ffmpeg_log_level: FfmpegLogLevel | str | None) -> FfmpegLogLevel:
    if ffmpeg_log_level is None:
        return FfmpegLogLevel.VERBOSE
    if isinstance(ffmpeg_log_level, FfmpegLogLevel):
        return ffmpeg_log_level
    if not isinstance(ffmpeg_log_level, str):
        raise TypeError(
            "ffmpeg_log_level must be an FfmpegLogLevel, a string or None, not "
            f"{type(ffmpeg_log_level).__name__}"
        )
    try:
        return FfmpegLogLevel(ffmpeg_log_level.lower())
    except ValueError:
        valid_levels = [level.value for level in FfmpegLogLevel]
        raise FfmpegCommandError(
            f"Invalid ffmpeg_log_level string: '{ffmpeg_log_level}'. "
            f"Must be one of {valid_levels} (case-insensitive)."
        ) from None


def _parse_positive_float(value: Any, name: str) -> float:
    if isinstance(value, bool):
        raise TypeError(f"{name} must be a number of seconds, not bool")
    try:
        parsed = float(value)
    except (TypeError, ValueError) as e:
        raise TypeError(f"{name} must be a number of seconds or None") from e
    if not math.isfinite(parsed) or parsed <= 0:
        raise ValueError(f"{name} must be a finite number greater than 0")
    return parsed


def _is_eexist_returncode(returncode: int) -> bool:
    """Returns True if returncode matches FFmpeg's AVERROR(EEXIST) exit code."""
    eexist = errno.EEXIST
    return returncode in (-eexist, (-eexist) & 0xFF, (-eexist) & 0xFFFFFFFF)


def _refused_to_overwrite(
    returncode: int,
    reported_progress: bool,
    ffmpeg_command: Sequence[str],
    log_file: object,
) -> bool:
    """
    Returns True if FFmpeg refused to overwrite an existing output file because of "-n".
    Older FFmpeg versions exit with 0 without reporting progress; newer versions (e.g. FFmpeg 9+)
    exit with AVERROR(EEXIST) (-17 / 239) and log "File exists".
    """
    if reported_progress or "-n" not in ffmpeg_command:
        return False
    if returncode == 0 or _is_eexist_returncode(returncode):
        return True
    failure_msg = build_failure_message(log_file)
    return "File exists" in failure_msg or "already exists" in failure_msg


def _input_display_name(input_file: str) -> str:
    """Returns a display name for an input, stripping URL query parameters and fragments."""
    if is_protocol_input(input_file) and "://" in input_file:
        parts = urlsplit(input_file)
        name = Path(parts.path).name
        if name:
            return name
        return parts.netloc or input_file.split("?", 1)[0]
    return Path(input_file).name or input_file


def _default_log_file(command: list[str], input_flag_pos: int) -> Path:
    """Returns the default log file path, which is named after the input."""
    input_file = command[input_flag_pos + 1]

    if is_lavfi_input(command, input_flag_pos):
        # A filtergraph such as "testsrc2=size=1920x1080" can contain characters that are not
        # valid in filenames (e.g. ":" on Windows), so name the log after the source instead.
        source_name = _safe_filename(input_file.split("=", 1)[0])
        return Path(f"lavfi_{source_name}_ffmpeg_log.txt")
    if input_file == "-":
        return Path("stdin_ffmpeg_log.txt")
    if is_local_file_input(command, input_flag_pos):
        return Path(f"{Path(input_file).name}_ffmpeg_log.txt")
    # URLs and other protocols (e.g. "pipe:0") can contain characters that are not valid in
    # filenames, such as ":" or "?", and query parameters may contain sensitive tokens.
    name = _input_display_name(input_file)
    return Path(f"{_safe_filename(name)}_ffmpeg_log.txt")


class FfmpegProcess:
    def __init__(
        self,
        command: Sequence[str | os.PathLike[str]],
        ffmpeg_log_level: FfmpegLogLevel | str | None = None,
        ffmpeg_log_file: str | os.PathLike[str] | IO[Any] | None = None,
        print_detected_duration: bool = False,
        duration_override: float | None = None,
        overwrite: bool | None = None,
        use_tqdm: bool = False,
        quiet: bool = False,
        progress_callback: ProgressCallback | None = None,
        delete_log_on_success: bool = False,
        on_progress: ProgressHandler | None = None,
        description: str | None = None,
    ):
        """
        Create an FFmpeg process with progress reporting. Nothing is run until run() is called.

        Args:
            command:
                FFmpeg command as a sequence of string or PathLike arguments.
            ffmpeg_log_level:
                FFmpeg log level enum or case-insensitive string.
            ffmpeg_log_file:
                File path or file object (with a file descriptor, e.g. one returned by open())
                to which FFmpeg's stderr is written.
            print_detected_duration:
                Print the duration used for progress calculation.
            duration_override:
                Specify input file duration in seconds to use for progress calculation, instead
                of trying to detect this automatically with FFprobe. This is useful for partial,
                damaged, streamed, or synthetic inputs whose duration cannot be detected
                correctly.
            overwrite:
                What to do if the output file already exists. True overwrites it, False raises
                FfmpegCommandError, and None (the default) asks the user. Ignored if the command
                contains -y or -n.
            use_tqdm:
                Use tqdm instead of Rich for the progress bar. Requires tqdm, which can be
                installed with `pip install better-ffmpeg-progress[tqdm]`.
            quiet:
                Do not show a progress bar or status messages.
            progress_callback:
                A function called each time FFmpeg reports its progress, with the number of
                seconds processed, the expected output duration in seconds (or None if it is
                unknown) and the current output size in MB. If it raises an exception, FFmpeg
                is stopped and the exception is propagated.
            delete_log_on_success:
                Delete the log file if FFmpeg succeeds. Only applies when the log is written to
                a regular file given by path (or the default log file).
            on_progress:
                Like progress_callback, but called with an FfmpegProgress, which also has the
                processing speed, frames per second, frame number, bitrate, percentage, ETA and
                estimated final size.
            description:
                Optional custom label for the progress bar instead of "Processing '<filename>'".
        """
        normalized_command = normalize_command(command)
        validate_ffmpeg_command(normalized_command)
        self._log_level = _parse_log_level(ffmpeg_log_level)
        if overwrite is not None and not isinstance(overwrite, bool):
            raise TypeError("overwrite must be True, False or None")
        if progress_callback is not None and not callable(progress_callback):
            raise TypeError("progress_callback must be callable or None")
        if on_progress is not None and not callable(on_progress):
            raise TypeError("on_progress must be callable or None")
        if description is not None and not isinstance(description, str):
            raise TypeError("description must be a string or None")

        self._writes_to_stdout = writes_to_stdout(normalized_command)
        if self._writes_to_stdout and os.name == "nt":
            raise FfmpegCommandError(
                "Writing the output to standard output is not supported on Windows."
            )

        self._command = normalized_command
        input_flag_pos = self._command.index("-i")
        self._input_file = self._command[input_flag_pos + 1]
        self._input_filepath = Path(self._input_file)
        # Assumes the last argument is the output.
        self._output_filepath = Path(self._command[-1])

        self._ffmpeg_log_file: Path | IO[Any]
        if ffmpeg_log_file is None:
            self._ffmpeg_log_file = _default_log_file(self._command, input_flag_pos)
        elif isinstance(ffmpeg_log_file, (str, os.PathLike)):
            self._ffmpeg_log_file = Path(ffmpeg_log_file)
        else:
            self._ffmpeg_log_file = ffmpeg_log_file

        self._duration_override = (
            _parse_positive_float(duration_override, "duration_override")
            if duration_override is not None
            else None
        )
        self._print_detected_duration = print_detected_duration
        self._overwrite = overwrite
        self._quiet = quiet
        self._progress_callback = progress_callback
        self._on_progress = on_progress
        self._delete_log_on_success = delete_log_on_success
        self._description = description
        self._duration_secs: float | None = None
        self._process: subprocess.Popen[bytes] | None = None
        self._lock = threading.Lock()
        self._terminate_lock = threading.Lock()
        self._cancelled = threading.Event()
        self._use_tqdm: bool = False
        self.use_tqdm = use_tqdm

    @property
    def use_tqdm(self) -> bool:
        """Whether to use tqdm instead of Rich for the progress bar."""
        return self._use_tqdm

    @use_tqdm.setter
    def use_tqdm(self, value: bool) -> None:
        if not isinstance(value, bool):
            raise TypeError("use_tqdm must be a bool")
        if value:
            _require_tqdm()
        self._use_tqdm = value

    @property
    def duration_secs(self) -> float | None:
        """The expected output duration in seconds detected during run(), or None if unknown."""
        return self._duration_secs

    @property
    def log_file(self) -> Path | IO[Any]:
        """The path or file object to which FFmpeg's stderr log is written."""
        return self._ffmpeg_log_file

    def _terminate(self, process: subprocess.Popen[bytes]) -> None:
        with self._terminate_lock:
            terminate_ffmpeg_process(process)

    def cancel(self) -> None:
        """
        Requests cancellation of a running (or about-to-run) FFmpeg process from another thread.
        FFmpeg is stopped gracefully if possible, and run() raises FfmpegProcessInterruptedError.
        """
        self._cancelled.set()
        with self._lock:
            process = self._process
        if process is not None:
            self._terminate(process)

    @property
    def _message_stream(self) -> TextIO:
        """
        Where the progress bar and messages are written. If FFmpeg writes the output to standard
        output, they are written to standard error, so they do not get mixed with the output.
        """
        return sys.stderr if self._writes_to_stdout else sys.stdout

    def _uses_stdin_input(self) -> bool:
        return any(is_stdin_input(path) for _, path in get_inputs(self._command))

    def _get_output_duration(self) -> float | None:
        """Returns the expected duration of the output in seconds, or None if it is unknown."""
        inputs = get_inputs(self._command)
        first_options, first_input = inputs[0]
        ffprobe = find_ffprobe(self._command[0])
        frame_rate: float | None = None
        if self._duration_override is not None:
            input_duration_secs: float | None = self._duration_override
        elif is_pipe_input(first_input):
            # Running FFprobe on standard input or a pipe would consume data meant for FFmpeg.
            input_duration_secs = None
        else:
            info = probe_media(first_input, first_options, ffprobe=ffprobe, warn_if_unknown=False)
            input_duration_secs, frame_rate = info.duration, info.frame_rate

        # With -shortest, the output ends with the shortest input.
        other_durations: list[float | None] = []
        if "-shortest" in self._command:
            other_durations = [
                None
                if is_pipe_input(path)
                else probe_media(path, options, ffprobe=ffprobe, warn_if_unknown=False).duration
                for options, path in inputs[1:]
            ]

        # Account for options such as -ss, -t, -stream_loop, -shortest and -frames:v, so the
        # progress bar reflects the duration of the output rather than the whole input.
        duration_secs = get_expected_output_duration(
            self._command, input_duration_secs, other_durations, frame_rate
        )

        if (
            duration_secs is None
            and self._duration_override is None
            and not is_pipe_input(first_input)
        ):
            logger.warning("Could not determine the duration of '%s'.", first_input)

        if self._print_detected_duration and not self._quiet:
            stream = self._message_stream
            if input_duration_secs is not None:
                label = (
                    "Using duration override"
                    if self._duration_override is not None
                    else "Detected duration"
                )
                print(f"{label}: {input_duration_secs:.2f} seconds", file=stream)
            if duration_secs is None:
                print(
                    "Could not detect the output duration. Progress bar may not show time "
                    "remaining.",
                    file=stream,
                )
            elif duration_secs != input_duration_secs:
                print(f"Expected output duration: {duration_secs:.2f} seconds", file=stream)

        return duration_secs

    def _overwrite_args(self) -> list[str]:
        """
        Returns "-y" or "-n" to add to the command, or nothing if the command already contains one
        of them. Raises an FfmpegCommandError if the output file exists and must not be overwritten.

        FFmpeg must never ask whether to overwrite a file itself: it would wait for an answer on
        standard input, which is a pipe that nothing is written to (or FFmpeg's input), so it
        would never exit. This can happen for outputs other than the last argument.
        """
        user_args = self._command[1:]
        if "-y" in user_args or "-n" in user_args:
            if "-n" in user_args and "-y" not in user_args and self._last_output_exists():
                raise FfmpegCommandError(
                    f"Output file {self._output_filepath} already exists and overwriting is "
                    "disabled."
                )
            return []
        if self._overwrite is True:
            return ["-y"]
        if is_null_device(str(self._output_filepath)) and self._overwrite is None:
            # Writing to the null device (e.g. /dev/null) does not overwrite anything.
            return ["-y"]
        if not self._last_output_exists():
            # Any other output that already exists makes FFmpeg fail instead of asking.
            return ["-n"]
        if self._overwrite is False:
            raise FfmpegCommandError(
                f"Output file {self._output_filepath} already exists and overwriting is disabled."
            )
        if self._uses_stdin_input():
            # Prompting would read from standard input, which carries FFmpeg's input.
            raise FfmpegCommandError(
                f"Output file {self._output_filepath} already exists. Pass "
                "overwrite=True or add -y to the command to overwrite it."
            )
        self._ask_to_overwrite()
        return ["-y"]

    def _last_output_exists(self) -> bool:
        return not self._writes_to_stdout and self._output_filepath.exists()

    def _ask_to_overwrite(self) -> None:
        """Raises an FfmpegProcessError unless the user agrees to overwrite the output file."""
        try:
            answer = input(
                f"Output file {self._output_filepath} already exists. Overwrite? [y/N]: "
            )
        except KeyboardInterrupt as e:
            raise FfmpegProcessInterruptedError(
                "[KeyboardInterrupt] FFmpeg process cancelled during overwrite prompt."
            ) from e
        except EOFError as e:
            raise FfmpegProcessInterruptedError(
                "Input error (EOF) during overwrite prompt. FFmpeg process cancelled."
            ) from e

        if answer.strip().lower() != "y":
            raise FfmpegProcessUserCancelledError(
                "FFmpeg process cancelled. Output file exists and overwrite declined."
            )

    def _build_command(self, progress_url: str, overwrite_args: list[str]) -> list[str]:
        return [
            self._command[0],
            *overwrite_args,
            "-hide_banner",
            "-loglevel",
            self._log_level.value,
            "-progress",
            progress_url,
            "-nostats",
            *self._command[1:],
        ]

    def run(self, print_command: bool = False, timeout: float | None = None) -> FfmpegResult:
        """
        Runs FFmpeg and shows its progress until it exits.

        Args:
            print_command:
                Print the FFmpeg command being executed.
            timeout:
                Maximum number of seconds to allow FFmpeg to run before stopping it and raising
                FfmpegProcessTimeoutError. None (the default) means no timeout.

        Returns:
            An FfmpegResult with how long FFmpeg ran for and the size of the output.

        Raises:
            FfmpegProcessError: If FFmpeg fails, or cannot be started. Its returncode and
                log_file attributes are set when available.
            FfmpegProcessInterruptedError: If Ctrl+C is pressed or cancel() is called. FFmpeg is
                stopped first.
            FfmpegProcessTimeoutError: If FFmpeg does not finish within timeout seconds.
        """
        parsed_timeout = _parse_positive_float(timeout, "timeout") if timeout is not None else None

        if self._cancelled.is_set():
            self._cancelled.clear()
            raise FfmpegProcessInterruptedError(
                "FFmpeg process cancelled.", log_file=self._ffmpeg_log_file
            )

        overwrite_args = self._overwrite_args()
        self._duration_secs = self._get_output_duration()

        # FFmpeg's progress is read from a pipe. On POSIX, a separate pipe is used, so FFmpeg's
        # standard output stays free for the output (e.g. "-f mpegts -"). On Windows, where
        # passing extra file descriptors is not supported, standard output is used.
        read_fd: int | None = None
        write_fd: int | None = None
        popen_kwargs: dict[str, Any]
        if os.name == "nt":
            progress_url = "pipe:1"
            # Run FFmpeg in its own process group, so that pressing Ctrl+C does not send the
            # signal to FFmpeg directly.
            popen_kwargs = {
                "stdout": subprocess.PIPE,
                "creationflags": getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0),
            }
        else:
            read_fd, write_fd = os.pipe()
            progress_url = f"pipe:{write_fd}"
            # Run FFmpeg in its own session, so that pressing Ctrl+C does not send the signal to
            # FFmpeg directly, and terminating its process group does not terminate Python.
            popen_kwargs = {"pass_fds": (write_fd,), "start_new_session": True}
            # On Linux, stop FFmpeg if this program is killed, e.g. with SIGKILL, so it does not
            # keep running on its own.
            set_parent_death_signal = parent_death_signal_setter()
            if set_parent_death_signal is not None:
                popen_kwargs["preexec_fn"] = set_parent_death_signal

        # FFmpeg reads commands such as "q" from standard input. Unless standard input carries
        # FFmpeg's input, give it a pipe instead, so it does not consume data meant for this
        # program or change the terminal's settings. Writing "q" to the pipe stops FFmpeg
        # cleanly (see terminate_ffmpeg_process).
        stdin = None if self._uses_stdin_input() else subprocess.PIPE

        ffmpeg_command = self._build_command(progress_url, overwrite_args)
        if print_command:
            print(f"Executing: {shlex.join(ffmpeg_command)}", file=self._message_stream)

        start_time = time.monotonic()
        try:
            with contextlib.ExitStack() as stack:
                if isinstance(self._ffmpeg_log_file, Path):
                    stderr: Any = stack.enter_context(
                        open(self._ffmpeg_log_file, "w", encoding="utf-8")
                    )
                else:
                    stderr = self._ffmpeg_log_file

                with self._lock:
                    if self._cancelled.is_set():
                        self._cancelled.clear()
                        raise FfmpegProcessInterruptedError(
                            "FFmpeg process cancelled.", log_file=self._ffmpeg_log_file
                        )
                    self._process = subprocess.Popen(
                        ffmpeg_command, stdin=stdin, stderr=stderr, **popen_kwargs
                    )
        except FfmpegProcessInterruptedError:
            if read_fd is not None:
                os.close(read_fd)
            raise
        except Exception as e:
            if read_fd is not None:
                os.close(read_fd)
            raise FfmpegProcessError(
                f"Error starting FFmpeg process: {e}", log_file=self._ffmpeg_log_file
            ) from e
        finally:
            # FFmpeg has its own copy of the write end. Closing this one means reading the pipe
            # ends when FFmpeg exits.
            if write_fd is not None:
                os.close(write_fd)

        assert self._process is not None
        process = self._process
        if read_fd is not None:
            progress_stream: IO[bytes] = os.fdopen(read_fd, "rb")
        else:
            assert process.stdout is not None
            progress_stream = process.stdout

        filename = truncate_filename(_input_display_name(self._input_file), _MAX_FILENAME_LENGTH)
        display = make_display(
            filename,
            self._duration_secs,
            self._message_stream,
            self._quiet,
            self.use_tqdm,
            description=self._description,
        )

        timed_out = threading.Event()
        timer: threading.Timer | None = None
        if parsed_timeout is not None:

            def _on_timeout() -> None:
                timed_out.set()
                with contextlib.suppress(FfmpegProcessError):
                    self._terminate(process)

            timer = threading.Timer(parsed_timeout, _on_timeout)
            timer.daemon = True
            timer.start()

        try:
            # The progress output must always be read, even if it is not displayed: once the
            # pipe's buffer is full, FFmpeg blocks and never exits.
            with progress_stream, display:
                progress = FfmpegProgress(0.0, self._duration_secs, 0.0)
                reported_progress = False
                for progress in read_progress(progress_stream, self._duration_secs):
                    reported_progress = True
                    display.update(progress.secs, progress.size_mb)
                    if self._progress_callback is not None:
                        self._progress_callback(
                            progress.secs, self._duration_secs, progress.size_mb
                        )
                    if self._on_progress is not None:
                        self._on_progress(progress)
                returncode = process.wait()
                elapsed_secs = time.monotonic() - start_time
                refused_to_overwrite = _refused_to_overwrite(
                    returncode, reported_progress, ffmpeg_command, self._ffmpeg_log_file
                )
                if (
                    returncode == 0
                    and not refused_to_overwrite
                    and not timed_out.is_set()
                    and not self._cancelled.is_set()
                ):
                    display.complete(progress.size_mb)
        except KeyboardInterrupt as e:
            self._terminate(process)
            raise FfmpegProcessInterruptedError(
                "[KeyboardInterrupt] FFmpeg process cancelled.",
                returncode=process.returncode,
                log_file=self._ffmpeg_log_file,
            ) from e
        except BaseException:
            # e.g. an exception raised by progress_callback or on_progress.
            self._terminate(process)
            raise
        finally:
            if timer is not None:
                timer.cancel()
            was_cancelled = self._cancelled.is_set()
            self._cancelled.clear()
            if process.stdin is not None:
                with contextlib.suppress(OSError):
                    process.stdin.close()

        if timed_out.is_set():
            raise FfmpegProcessTimeoutError(
                f"FFmpeg process timed out after {parsed_timeout} seconds. "
                + build_failure_message(self._ffmpeg_log_file),
                returncode=process.returncode,
                log_file=self._ffmpeg_log_file,
            )

        if was_cancelled:
            raise FfmpegProcessInterruptedError(
                "FFmpeg process cancelled.",
                returncode=process.returncode,
                log_file=self._ffmpeg_log_file,
            )

        if refused_to_overwrite:
            raise FfmpegCommandError(
                "FFmpeg did not run because an output file already exists. Pass overwrite=True "
                "or add -y to the command to overwrite it. "
                + build_failure_message(self._ffmpeg_log_file),
                returncode=returncode,
                log_file=self._ffmpeg_log_file,
            )

        if returncode != 0:
            raise FfmpegProcessError(
                build_failure_message(self._ffmpeg_log_file),
                returncode=returncode,
                log_file=self._ffmpeg_log_file,
            )

        if (
            self._delete_log_on_success
            and isinstance(self._ffmpeg_log_file, Path)
            # Never delete e.g. os.devnull.
            and self._ffmpeg_log_file.is_file()
        ):
            with contextlib.suppress(OSError):
                self._ffmpeg_log_file.unlink()

        return FfmpegResult(
            elapsed_secs=elapsed_secs,
            processed_secs=progress.secs,
            duration_secs=self._duration_secs,
            output_size_mb=progress.size_mb,
            log_file=self._ffmpeg_log_file,
        )
