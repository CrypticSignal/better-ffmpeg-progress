[19/09/2022]

- Add the ability to specify a `success_handler` argument, a function to run if the FFmpeg process completes successfully.
- Add 0.001 to tqdm's `total` parameter to prevent the chance of getting `TqdmWarning: clamping frac to range [0, 1]`

[21/12/2022]

- [v2.0.7] Fix `'estimated_size' referenced before assignment` error.
- [v2.0.7] The progress bar now uses 1 decimal place for seconds processed and total duration.

[22/12/2022]

- [v2.0.8] Add the ability to specify an `error_handler` argument, a function to run if the FFmpeg process encounters an error.
- [v2.0.9] Fix a typo (commit [da45a84](https://github.com/CrypticSignal/better-ffmpeg-progress/commit/da45a8416856ab7d3c7b748db5703fa3dbc65f60))

[07/02/2022]

- [v2.1.0] [Update function name](https://github.com/CrypticSignal/better-ffmpeg-progress/commit/572fe8a0d71957d00b833134a4d35170630203fa) to fix `'process_complete_handler' is not defined` error.

[05/11/2023]

- [v2.1.2] [Do not exit the Python interpreter after the FFmpeg process is complete](https://github.com/CrypticSignal/better-ffmpeg-progress/commit/0a358810773835297faae688689c6e0d8a5859ae)

[22/04/2024]

- [v2.1.3] Fix issue [#20](https://github.com/CrypticSignal/better-ffmpeg-progress/issues/20)

[28/04/2024]

- [v2.1.4] Fix issue [#21](https://github.com/CrypticSignal/better-ffmpeg-progress/issues/21)

[02/05/2024]

- [v2.1.5] Fix issue [#23](https://github.com/CrypticSignal/better-ffmpeg-progress/issues/23) and make an error message more specific. [Here](https://github.com/CrypticSignal/better-ffmpeg-progress/commit/a6ef7f26d080b684144021301f3b2aa5e0834dae) is the relevant commit.

[18/10/2024]

- [v2.1.6] Notify the user if the input filepath or filename is incorrect.
- [v2.1.7] Refactor to use threads and queues.

[19/10/2024]

- [v2.1.8] Use [Rich](https://github.com/Textualize/rich) instead of [tqdm](https://github.com/tqdm/tqdm) and format code with [Ruff](https://github.com/astral-sh/ruff).

[20/10/2024]

- [v2.1.9] Do not clear the terminal before showing the progress bar.
- [v2.2.0] Add the ability to set a custom description for the progress bar.

[22/10/2024]

- [v2.2.1] Only create a log file if the `log_file` parameter is specified and always create a log file if the FFmpeg process fails.

[28/10/2024]

- [v2.2.2] Make printing the detected duration of the input file optional.

[29/10/2024]

- [v2.3.0] Set `shell=True` to support piping.
- [v2.3.1] Kill FFmpeg process(es) on KeyboardInterrupt

[31/10/2024]

- [v2.4.0] Print FFmpeg stderr if better progress information cannot be shown.
- [v2.4.0] Flush the stream when printing FFmpeg stderr to ensure that it is printed immediately.
- [v2.5.0] Add an option to print FFmpeg stderr on a new line if better progress information cannot be shown.

[11/11/2024]

- [v2.5.1] Print the correct log file.

[12/11/2024]

- [v2.5.2] Drain any remaining FFmpeg stderr after the process ends.
- [v2.5.3] Write FFmpeg stderr to the log file in real time.
- [v2.5.4] Include progress info in stderr if the duration of the input file cannot be detected.
- [v2.5.5] Print detected errors in the terminal and only set `shell=True` if shell operators are detected.

[13/11/2024]

- [v2.5.6] Detect a wider range of errors.

[18/11/2024]

- [v2.5.7] Fix syntax. Should fix issue #26

[19/11/2024]

- [v2.5.8] Remove `\n` from replacement fields in f-strings. Should fix issue #26

[25/12/2024]

- [v2.6.0] Make printing the FFmpeg command being executed optional, remove progress bar on successful process completion and instead show `✓ Processed 100% of <input filename>`
- [v2.6.1] Disable duration printing by default and fix overwrite functionality.

[27/12/2024]

- [v3.0.0] [Refactor] Handle process success/failure through a return code instead of supplying success/error handler functions. Remove the ability to provide a custom progress handler.
- [v3.1.0] Inform the user that they can check out the log file if the FFmpeg process did not complete successfully.

[18/02/2025]

- [v3.2.0]
  - Support using [tqdm](https://github.com/tqdm/tqdm) instead of [Rich](https://github.com/Textualize/rich).
  - Rich is used by default.
  - Keep the progress bar and percentage progress upon completion.

[23/02/2025]

- [v3.2.1]
  - Leave FFmpeg encoding progress/statistics update frequency as the default of 2 times per second, instead of 10 times per second.
  - Add a 0.5 seconds sleep at the start of the `while process.poll() is None` loop to eliminate unnecessary iterations of this loop.
  - Use `Queue.get()` instead of `Queue.get_nowait()`. Non-blocking queue item retrieval is not needed due to the `not stdout_queue.empty()` and `not stderr_queue.empty()` checks. Because of these checks, `get()` will never block as we only run this code if the queue is not empty. Refer to issue #29 for context.

[26/02/2025]

- [v3.2.2] No longer create threads to read FFmpeg stdout and stderr.

[27/02/2025]

- [v3.2.3]
  - No longer require ffmpeg-python, use ffprobe directly.
  - Performance optimisations.
- [v3.2.4]
  - Fix AttributeError.
- [v3.2.5]
  - Fix issue #30
- [v3.2.6]
  - Simplify the `_should_overwrite` method.
  - Refactor the `_terminate` method.

[08/06/2025]

- [v4.0.0]
  - Make `return_code` a property of `FfmpegProcess`
  - Make `use_tqdm` a property of `FfmpegProcess`
  - Create new files to separate some methods for easier maintainability.
  - Add a file (test.py) for testing.

[10/06/2025]

- [v4.0.1] Add `"requests"` to `install_requires`

[19/04/2026]

- [v4.1.0] Allow `self._ffmpeg_log_file` to be a file-like object.

[04/05/2026]

- [v5.0.0] 
  - Removed the `return_code` property from `FfmpegProcess`
  - `process.run()` no longer returns the return code.
  - If the FFmpeg process fails, raise `FfmpegProcessError`
  - Do not raise `FfmpegProcessError` on `KeyboardInterrupt`

- [v5.1.0]
  - Raise `ProgressBarError` in `progress_bars.py` instead of simply printing an error message.

- [v5.1.1]
  - Removed redundant return code check from `better_ffmpeg_progress.py` as it's already handled in `progress_bars.py`

-[v5.2.0]
  - Added an optional `duration_override` parameter to the `FfmpegProcess` class.
  - Added a `ruff.toml` configuration file to define code formatting rules for [Ruff](https://github.com/astral-sh/ruff).

[29/10/2026]

- [v5.2.1]
  - Account for `-ss`, `-sseof`, `-t` and `-to` when calculating progress, so the progress bar no longer cuts off early when trimming ([#33](https://github.com/CrypticSignal/better-ffmpeg-progress/issues/33)).

[30/10/2026]

- [v5.3.0]
  - The progress bar now shows the current output size and an estimated final output size.
  - Filenames longer than 60 characters are truncated in the progress bar, preserving the file extension.
  - The final "Processed" line now includes the final output size.

- [v5.4.0]
  - Support inputs generated by FFmpeg's lavfi device (e.g. `-f lavfi -i testsrc2=duration=30`). The input is no longer required to be an existing file or URL when it is preceded by `-f lavfi`, and the default log file is named after the source (e.g. `lavfi_testsrc2_ffmpeg_log.txt`).
  - `test.py` now uses a lavfi test pattern as its input and writes to the null device, so it does not need to download or create any media files.

- [v5.4.1]
  - FFmpeg is now always run directly instead of through a shell. Previously, a command was run through a shell if any argument contained a character such as `|`, `<` or `>`. The arguments were then joined with spaces without quoting, so the command broke if, for example, a filtergraph contained `;` (e.g. libvmaf's `feature=name=psnr|name=float_ssim` option) or a path contained a space.
  - `print_command=True` now prints the command with shell quoting, so it can be copied and run in a terminal.

- [v5.4.2]
  - The output size is only shown once FFmpeg reports one, instead of showing `(0.00 MB / ~? MB)`. Until there is enough progress for an estimate, only the current size is shown, e.g. `(3.25 MB)`. When the output size is never reported (e.g. with `-f null`), no size is shown at all.

[31/10/2026]

- [v6.0.0]
  - **Breaking:** `run()` now raises `FfmpegProcessInterruptedError` when the FFmpeg process is cancelled with Ctrl+C, instead of returning normally. The package also no longer calls `sys.exit()`; `FfmpegProcessError` is raised if FFmpeg cannot be terminated.
  - **Breaking:** Python 3.9 or newer is now required. (The package already required Python 3.8 despite declaring 3.7, and both versions are end-of-life.)
  - Fixed FFmpeg never finishing when the input duration could not be detected. FFmpeg's progress output was not read in this case, so FFmpeg blocked once the pipe's buffer was full.
  - Fixed Ctrl+C terminating the Python process itself on Linux and macOS. FFmpeg now runs in its own process group.
  - Inputs that are not local files are no longer rejected with "Input file not found": standard input (`-i -`, `pipe:`), protocols such as `rtsp://` and `srt://`, inputs with an explicit format (e.g. `-f v4l2`, `-f concat`) and image sequence patterns (e.g. `img%03d.png`). FFprobe is no longer run on standard input, and the default log filename no longer contains invalid characters for these inputs.
  - URL inputs are no longer checked with an HTTP HEAD request, which many servers reject for media that FFmpeg can read. The `requests` dependency has been removed.
  - Added an `overwrite` parameter: `True` overwrites an existing output file without prompting and `False` raises `FfmpegCommandError`. The prompt is also skipped when the command contains `-n`, or when the input is standard input.
  - Added a `use_tqdm` parameter. Setting the `use_tqdm` attribute still works.
  - When FFmpeg fails, the error message now includes the last lines of the FFmpeg log.
  - Termination diagnostics are now logged with the `logging` module instead of printed.
  - Replaced `setup.py` with `pyproject.toml`, added a `py.typed` marker and `better_ffmpeg_progress.__version__`.
  - Added pytest tests and a GitHub Actions workflow, replacing `tox.ini`.

[08/11/2026]

- [v6.0.1]
  - Removed the `psutil` dependency. Ctrl+C handling is simpler: FFmpeg already runs in its own process group, so on Linux and macOS the group is sent `SIGTERM`, then `SIGKILL` if it has not exited within 2 seconds. On Windows, the process is terminated directly. Termination is no longer logged with the `logging` module.
  - When the duration is unknown, `✓ Processed '<filename>'` is now printed when using Rich too, not only tqdm. Rich's description now quotes the filename, like tqdm's.
  - Simplified the internals: the Rich and tqdm progress bars share the code that reads FFmpeg's progress output, and `FfmpegProcess` is split into smaller functions. The public API is unchanged.

[08/11/2026]

- [v7.0.0]
  - **Breaking:** Python 3.11 or newer is now required. Python 3.9 and 3.10 are end-of-life. Python 3.14 is now tested.
  - **Breaking:** tqdm is now an optional dependency. Install it with `pip install better-ffmpeg-progress[tqdm]` to use `use_tqdm=True`; otherwise `FfmpegCommandError` is raised.
  - **Breaking:** Creating an `FfmpegProcess` no longer runs FFprobe or asks whether to overwrite the output file. Both now happen in `run()`, so the existing-output checks (including `overwrite=False` and `-n`) raise from `run()`.
  - **Breaking:** Warnings such as "Could not determine the duration" are now logged with the `better_ffmpeg_progress` logger instead of printed.
  - Fixed FFmpeg reading the Python program's standard input, which consumed data piped into the program and could change the terminal's settings. FFmpeg now gets its own standard input pipe, unless its input is standard input.
  - Ctrl+C now stops FFmpeg the way pressing `q` does, so it finishes writing the output file (e.g. MP4 files stay playable), on Windows too. FFmpeg is only terminated if it has not stopped within 5 seconds.
  - Fixed writing the output to standard output (e.g. `-f mpegts -`) on Linux and macOS: FFmpeg's progress is now read from a separate pipe, and the progress bar is shown on standard error. This raises `FfmpegCommandError` on Windows.
  - Fixed a `UnicodeEncodeError` after FFmpeg succeeded when standard output cannot encode `✓` (e.g. when it is redirected on Windows). `OK` is shown instead.
  - FFprobe is now looked for next to the FFmpeg executable before `PATH`, and is given 30 seconds to finish.
  - Added the `quiet`, `progress_callback` and `delete_log_on_success` parameters.
  - `FfmpegProcessError` now has `returncode` and `log_file` attributes.
  - Added mypy (strict) and more ruff rules to CI.

[09/11/2026]

- [v7.1.0]
  - Fixed `run()` hanging forever when an output file other than the last argument already exists (e.g. `ffmpeg -i in.mkv a.mkv b.mkv` with an existing `a.mkv`). FFmpeg asked whether to overwrite it and waited for an answer on its standard input pipe. `-n` is now added to the command unless it contains `-y` or `-n`, or the file is to be overwritten (in which case `-y` is added, and `overwrite=True` now applies to every output). If FFmpeg refuses to overwrite a file, `FfmpegCommandError` is raised instead of FFmpeg exiting without doing anything.
  - Better duration detection, so more commands get a percentage and ETA:
    - The concat demuxer (`-f concat -i list.txt`) is supported: the durations of the files in the list are added up.
    - Input options such as `-f` and `-framerate` are passed to FFprobe, e.g. for image sequences.
    - `-stream_loop`, `-loop 1`, `-shortest` and `-frames:v`/`-vframes` are taken into account.
  - Added the `on_progress` parameter, called with an `FfmpegProgress` that also has the speed, frames per second, frame number, bitrate and percentage.
  - `run()` now returns an `FfmpegResult` with how long FFmpeg ran for and the size of the output.
  - On Linux, FFmpeg is now stopped if the Python program is killed (e.g. with `SIGKILL`), instead of running on its own.
  - Writing to the null device (e.g. `/dev/null`) no longer asks whether to overwrite it.
  - Tests time out after 120 seconds with `pytest-timeout`, so a hang fails quickly in CI.

[21/12/2026]

- [v7.2.0]
  - Fixed Rich markup parsing/crashes when filenames or descriptions contain square brackets (e.g. `[1080p]`, `[red]`, `[/tag]`).
  - Fixed `stdin` input detection for multi-input commands (e.g. `-i cover.jpg -i -`), added support for `pipe` and `/dev/stdin`, and kept graceful `q` shutdown working for non-stdin pipe file descriptors such as `pipe:3`.
  - Fixed `FfmpegCommandError` detection when FFmpeg 9+ refuses to overwrite an existing output file under `-n` (which now exits with `AVERROR(EEXIST)` instead of `0`).
  - Fixed `TqdmDisplay` bypassing `mininterval=0.5` throttling and EMA rate/ETA calculation, removed the hardcoded 80-column width cap in favour of `dynamic_ncols=True`, and deferred creating the tqdm bar until entering the context manager.
  - Improved duration detection:
    - Explicit output limits (`-t`, `-to`, and `-frames:v`/`-vframes` with `-r`) now produce an expected duration even when the input duration is unknown (e.g. `lavfi`, capture devices, streams or standard input).
    - Positive `-sseof` values are no longer treated as negative offsets.
    - FFprobe now falls back to stream-level `duration` / `DURATION` tags and `r_frame_rate` when container-level metadata is missing.
    - Concat list probing now caches duplicate entries, enforces a shared timeout across all entries, and no longer mistakes the first entry's stream duration tag for the total duration.
    - Suppressed spurious "Could not determine the duration" warnings when `-t` or `-shortest` resolves the duration.
  - Improved input/output same-file validation to compare resolved paths (catching e.g. `./video.mp4` vs `video.mp4`), and stripped URL query parameters/fragments from display names and default log filenames.
  - Hardened process and resource handling: log files are opened inside `ExitStack` within `run()`'s `try` block (wrapping open errors in `FfmpegProcessError`), `use_tqdm` validates `tqdm` availability on attribute assignment, and Linux `prctl` calls are cached with explicit argument types.
  - `command` now accepts any sequence of `str` or `os.PathLike` arguments (such as `pathlib.Path` objects and tuples).
  - Added `run(timeout=...)` (raising `FfmpegProcessTimeoutError`) and thread-safe `process.cancel()` (raising `FfmpegProcessInterruptedError`).
  - Added `estimated_size_mb` and `eta_secs` properties to `FfmpegProgress`, and `TextDisplay` now prints the final output size on completion.
  - Added an optional `description` parameter and read-only `duration_secs` and `log_file` properties to `FfmpegProcess`.
  - `duration_override` now only prints a duration message when `print_detected_duration=True` (and `quiet=False`).
  - Changed `FfmpegLogLevel` to a `StrEnum` and exported `FfmpegProcessTimeoutError`, `ProgressCallback` and `ProgressHandler` from the package root.
