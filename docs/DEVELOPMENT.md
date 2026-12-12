# Development guide

## Prerequisites

- 64-bit Windows 10/11
- Python 3.11 or newer
- PowerShell
- Git
- Optional: a microphone and a local whisper.cpp installation for end-to-end testing

Keep Python environments and downloaded tools inside the project. Do not install development dependencies globally.

## Set up a source checkout

```powershell
git clone https://github.com/lmao-create/stt-dictator.git
Set-Location stt-dictator
.\scripts\install.ps1
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
```

`install.ps1` creates `.venv`, installs runtime dependencies, and copies these ignored local files:

- `config.example.toml` → `config.toml`
- `.env.example` → `.env`

Never commit real `.env`, `config.toml`, model files, logs, recorded WAVs, `.venv`, `.tools`, `.downloads`, `build`, or `dist`.

## Run from source

Console diagnostics:

```powershell
.\.venv\Scripts\python.exe .\run.py
```

Console-free tray mode:

```powershell
.\run.ps1
```

Validate a config without starting global hooks:

```powershell
.\.venv\Scripts\python.exe .\run.py --validate-config
.\.venv\Scripts\python.exe .\run.py --config ".\config.example.toml" --validate-config
```

Only one app instance may own the `Local\STTDictator-7F38B6C2` mutex. Exit an installed or source instance before starting another.

## Routine checks

Run these before submitting a change:

```powershell
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe -m ruff check src tests
```

Run a focused test while iterating:

```powershell
.\.venv\Scripts\python.exe -m pytest tests\test_hotkey.py
.\.venv\Scripts\python.exe -m pytest tests\test_settings.py -k invalid
```

Add regression tests for every bug fix. Prefer pure tests around state and parsing, then add a manual Windows check for native behavior.

## Project map

```text
src/stt_dictator/
  app.py             startup, single instance, settings application, shutdown
  controller.py      hold/hands-free/processing state machine and workers
  hotkey.py          passive WH_KEYBOARD_LL hook and hotkey parser/tracker
  audio.py           microphone discovery and 16 kHz mono WAV recording
  transcribers.py    whisper.cpp and cloud Whisper implementations
  llm.py             fixed-prompt transcript cleanup providers
  pipeline.py        sequential transcription and optional cleanup
  clipboard.py       Windows clipboard snapshots and delayed restoration
  input.py           native SendInput Ctrl+V structures and call
  config.py          typed TOML models, validation, and atomic saves
  startup.py         per-user Run registry integration
  ui/
    tray.py          tray actions and backend/microphone menus
    settings.py      native settings dialog
    pill.py          non-activating status overlay
    icon.py          generated tray/application icons
```

See [Architecture](ARCHITECTURE.md) for the event flow and ownership rules.

## Coding conventions

- Python 3.11-compatible syntax and standard library where practical.
- Ruff enforces imports and common correctness checks; lines are intended to stay near 100 characters.
- Use type hints for public functions and structured dataclasses for structured data.
- Raise a `DictationError` subclass for expected user-facing failures.
- Include actionable context in errors, but never include API keys, audio contents, or transcripts.
- Log operational failures with `logging`. Do not add telemetry or remote logging.
- Keep Qt widgets and timers on the GUI thread. Native hook callbacks only emit `KeyEvent` objects through `KeyEventBridge`.
- Keep keyboard hooks passive. Never return a suppressing result for Ctrl or normal application shortcuts.
- Keep external processes and network operations out of the GUI thread.
- Preserve cancellation behavior and temporary-file cleanup on every new code path.

## Common development tasks

### Change or add a setting

1. Add a typed field and default in `config.py`.
2. Validate ranges/allowed values in `Config.validate`.
3. Add it to `config.example.toml` and [Configuration reference](CONFIGURATION.md).
4. Add a control in `ui/settings.py` and copy it in `_collect`.
5. Ensure `app.py::apply_settings` updates any runtime component that caches the value.
6. Test TOML round-trip, invalid values, GUI apply, and runtime behavior.

Unknown TOML keys are rejected intentionally. Renaming a setting requires a documented migration; silently accepting misspellings hides configuration errors.

### Change hotkey behavior

1. Keep parsing/tracking pure in `HotkeyTracker` where possible.
2. Add sequence-level tests in `tests/test_hotkey.py`.
3. Update controller tests for hold, double-tap, cancellation, and settings suspension.
4. Verify full chords, auto-repeat, injected Ctrl+V filtering, and both physical Ctrl keys.
5. Run the native hook test and manual shortcut checks.

A Ctrl-containing chord needs a short disambiguation window. Do not remove it: without the window, the first Ctrl of a full chord looks like standalone Ctrl cancellation.

### Change UI behavior

- Use `SettingsDialog` for persistent user options.
- Keep `StatusPill` non-activating and transparent to mouse input.
- Test multi-monitor positioning and different DPI scaling manually.
- Suspend global dictation input while modal editing is active.
- Use `Apply` for live updates and preserve the original config on Cancel.

### Add an error path

Handle the expected exception at the component boundary and translate it into a safe, actionable `DictationError`. The worker already handles expected errors separately from unexpected exceptions. Do not insert old text after a failure, and do not suppress cancellation as a generic error.

## Dependency changes

Update both `pyproject.toml` and the corresponding requirements file. Explain why the dependency is necessary. Prefer lightweight libraries; the application does not need the full PySide6 Add-ons/WebEngine packages. Rebuild and inspect PyInstaller warnings after dependency changes.

## Documentation and release changes

Update the affected document in `docs/` and the main README when user-visible behavior changes. For release mechanics, use [Release guide](RELEASING.md). Do not commit generated executables or models to the source repository; distribute them as release artifacts.
