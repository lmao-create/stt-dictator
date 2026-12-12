# Testing

STT Dictator uses fast mocked tests for logic plus a manual Windows checklist for behavior that cannot be proven with mocks. Both are required for releases that touch native input, audio, transcription, or insertion.

## Automated suite

From the project root:

```powershell
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe -m ruff check src tests
```

Run one file or test:

```powershell
.\.venv\Scripts\python.exe -m pytest tests\test_hotkey.py
.\.venv\Scripts\python.exe -m pytest tests\test_controller.py::test_full_ctrl_chord_double_tap_stop_and_processing_cancel
```

The suite does not require API keys, a Whisper model, a microphone, or real provider requests. Do not add tests that insert text into the developer's active app or alter their real clipboard without an explicit isolated opt-in.

## Test map

| File | Coverage |
| --- | --- |
| `test_config.py` | Defaults, offline fresh config, TOML round-trip, unknown/wrong types, model paths |
| `test_hotkey.py` | Parser, hold/release, auto-repeat, chords, Ctrl cancellation, injected input filtering |
| `test_controller.py` | Hold/hands-free transitions, full-chord behavior, timeout/cancel state, settings suspension/apply |
| `test_audio.py` | WAV format, dead writer/full queue, stream stop/close/finalization |
| `test_transcribers.py` | Missing files/keys, whisper.cpp command/output, subprocess cancellation |
| `test_llm.py` | Fixed prompt, OpenAI-compatible and Anthropic parsing, key requirements |
| `test_pipeline.py` | Raw mode and LLM fallback preserving dictation |
| `test_worker.py` | Worker completion despite WAV deletion failure |
| `test_input.py` | Win32 `SendInput` structure layout and key flags |
| `test_settings.py` | GUI collect/apply/save/cancel and validation |
| `test_windows_native.py` | Short native keyboard hook startup/shutdown on Windows |

The native test briefly installs a passive hook. It does not simulate keystrokes.

## Qt tests

`tests/conftest.py` defaults to the offscreen Qt platform, preventing test dialogs from disrupting the desktop. Some offscreen Windows environments cannot render system fonts correctly; boxes in an offscreen screenshot are a renderer limitation, not necessarily an app bug.

For a native visual dialog smoke check, run the app and open **tray → Settings…**. Verify:

- All four tabs are readable at the minimum size and at 200% display scaling.
- Long microphone names do not hide Refresh.
- Apply keeps the dialog open; Save closes it; Cancel makes no changes.
- An invalid hotkey shows an error and preserves the previous runtime config.
- Hotkeys do not record while the dialog is open.

## Required regression tests by change

### Hotkeys/controller

Test complete sequences, not only individual events:

- Down/up for hold
- Down/up/down for hands-free
- Auto-repeat
- Full release/repress of Ctrl chords
- Standalone Ctrl and Ctrl+C during active work
- Injected Ctrl+V
- Cancel before and after a queued worker result
- Timeout and settings suspension

### Audio/native lifetime

- Writer dies with a full queue
- Stream stop raises but close and writer finalization still occur
- Join timeout does not return a partial WAV
- Cancel/discard never throws due to a locked file
- Local process exits on success, error, cancellation, and shutdown

### Providers

Mock HTTP/subprocess boundaries. Cover success, missing credentials, 401/403, 429, timeout, invalid JSON, empty text, and cancellation. Never commit recorded provider responses containing private text.

### Settings/config

- Round-trip every new field
- Reject invalid values and unknown keys
- Verify Apply updates runtime consumers
- Verify Cancel does not mutate the original
- Document whether direct edits require restart

## Manual Windows testing

Use [Windows smoke test](WINDOWS_SMOKE_TEST.md) before a release. At minimum, test:

1. Hold and hands-free insertion into Notepad.
2. Cancellation during recording and processing.
3. Ctrl+C/V/Z in another application.
4. Default and explicit microphones.
5. Local Whisper with the network disabled.
6. LLM failure falling back to raw text.
7. Clipboard leave/restore modes.
8. Multiple monitors and DPI scaling.
9. Startup, single-instance behavior, and packaged installation.

## Provider smoke tests

Use a dedicated test key with limited quota when available. Never put credentials in test source or CI logs. Test one short, non-sensitive utterance and verify provider dashboards/network policies as needed.

For local inference, the whisper.cpp `samples/jfk.wav` sample can verify executable/model compatibility independently of the microphone. Do not treat a successful CLI test as proof that microphone capture and GUI insertion also work; test those separately.

## Release evidence

Record in the release checklist:

- Automated test/lint result
- Python and Windows versions used
- Packaged `--validate-config` result
- Manual smoke-test result
- Provider(s) actually tested
- Installer/uninstaller result
- Any untested target apps or known limitations
