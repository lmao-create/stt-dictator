# Architecture

## Design goals

STT Dictator is a per-user Windows tray application with four primary constraints:

1. Dictation must work in the currently focused app without app-specific automation.
2. Global input must not break normal keyboard shortcuts.
3. Local transcription must work entirely offline.
4. Cancellation, failure, and shutdown must not insert stale text or leave normal temporary resources behind.

The implementation uses Python, PySide6 Essentials, native Win32 APIs through `ctypes`/pywin32, sounddevice/PortAudio, and HTTPX.

## Component flow

```text
WH_KEYBOARD_LL (native hook thread)
             │ KeyEvent
             ▼
KeyEventBridge (queued Qt signal)
             │
             ▼
DictationController (GUI thread)
   ├── StatusPill / TrayIcon
   ├── AudioRecorder ──► temporary 16 kHz mono WAV
   └── PipelineWorker (daemon worker thread)
             ├── whisper.cpp subprocess, or Groq/OpenAI audio API
             └── optional LLM cleanup
                       │ PipelineResult
                       ▼
             TextInserter (GUI thread)
             ├── clipboard snapshot/set text
             ├── SendInput Ctrl+V
             └── optional delayed clipboard restore
```

The floating pill never takes focus. Text insertion goes to whichever application already owns the caret.

## Controller state machine

`DictationController` has three states and two recording modes:

- States: `IDLE`, `RECORDING`, `PROCESSING`
- Modes: `NONE`, `HOLD`, `HANDS_FREE`

### Hold-to-talk

1. A hotkey-down event in `IDLE` opens the microphone and enters `RECORDING/HOLD`.
2. Hotkey release does not transcribe immediately. It starts the double-tap grace timer.
3. If the grace timer expires, recording stops and the worker starts.
4. If a second hotkey-down arrives during the grace window, the same recording becomes `HANDS_FREE`; the first utterance is not split or transcribed early.

### Hands-free

- Recording continues with no key held.
- A new completed hotkey press stops recording and starts processing.
- The tray can start/stop the same mode.
- The configured timeout stops and transcribes automatically. The default is 300 seconds.

### Processing

The pill displays **Transcribing** while transcription and optional cleanup run. A successful current result is inserted once. Errors produce a tray notification and return to idle.

### Settings suspension

Opening the settings dialog cancels active work and sets `_input_suspended`. Hook events are ignored until the dialog closes, preventing hotkeys from recording over settings edits. The native hook itself remains installed.

## Hotkey tracking and Ctrl cancellation

`hotkey.py` separates pure key tracking from native Windows calls:

- `HotkeySpec` stores a trigger and modifiers.
- `HotkeyTracker` tracks physical key state, auto-repeat, chord membership, and injected events.
- `WindowsKeyboardHook` owns `WH_KEYBOARD_LL` and its required message loop.

Every native callback calls `CallNextHookEx`; it never consumes Ctrl events. Events with `LLKHF_INJECTED` are ignored so the app's own Ctrl+V does not cancel itself.

A Ctrl-containing chord introduces an ambiguity: its first Ctrl down could be standalone cancellation or the start of the hotkey. The controller waits up to 150 ms for the remaining chord. Another non-chord key, such as C or V, cancels without blocking that shortcut. During processing, a completed Ctrl-containing hotkey also counts as cancellation.

Changing the hotkey replaces the tracker object. The hook thread never observes a partially reset tracker and does not need to be unregistered.

## Recording and WAV ownership

`AudioRecorder` captures signed 16-bit PCM, mono, 16 kHz using `RawInputStream`.

- The PortAudio callback only copies bytes into a bounded queue.
- A writer thread consumes the queue and writes the WAV.
- The stop sentinel is non-blocking; a dead writer or full queue cannot deadlock the GUI.
- Stream stop and close are both attempted.
- Writer joins are checked for timeout before a WAV is handed to the pipeline.
- Cancel/discard cleanup does not throw or unlink a WAV while its writer remains alive.

After a successful stop, `PipelineWorker` owns the audio path and deletes it in a nested `finally`. Antivirus or file-lock deletion failures are logged without suppressing worker completion.

## Worker and cancellation model

Each recording receives an increasing operation ID and a `threading.Event` cancellation token.

Cancellation:

1. Increases the operation ID, invalidating results already queued to Qt.
2. Sets the cancellation token.
3. Discards active recording resources.
4. Returns the UI to idle immediately.

A canceled worker may finish in the background, but its result is ignored. Local whisper.cpp polls the token and terminates the subprocess; its `finally` also prevents orphaning on read errors and shutdown. HTTP operations have configured timeouts, and their late results are ignored after cancellation.

Worker threads and cancellation tokens are retained. Shutdown signals all workers and briefly joins them so local inference can terminate and clean temporary files. Threads are daemonic as a final guard against an unresponsive remote provider blocking process exit.

## Transcription and cleanup

`create_transcriber(config)` selects exactly one backend:

- `WhisperCppTranscriber`: validates executable/model paths and invokes the CLI without a shell.
- `CloudWhisperTranscriber`: sends the WAV to Groq or OpenAI using an environment-provided key.

There is no automatic cloud fallback. If local transcription is selected, a missing executable/model is an error rather than a reason to send audio elsewhere.

`SpeechPipeline` then optionally invokes `LLMCleaner`. Expected LLM failures return a `PipelineResult` containing the raw transcript and a warning; the raw text is inserted instead of losing the dictation. Cancellation is not converted into an LLM fallback.

## Clipboard and insertion

`TextInserter` runs on the GUI thread:

1. Optionally snapshot the previous clipboard.
2. Set Unicode transcript text.
3. Wait the configured paste delay.
4. Call Win32 `SendInput` with Ctrl+V.
5. Optionally schedule delayed clipboard restoration.

A new insertion completes any older pending restore before taking a new snapshot. Failed input simulation leaves the final text on the clipboard for manual paste. Clipboard formats are restored best-effort; private delayed-render formats are not guaranteed.

## Settings application

`SettingsDialog` edits a deep copy. On Apply/Save:

1. Collect and validate a candidate `Config`.
2. Atomically save TOML through `ConfigStore`.
3. Copy validated sections into the shared runtime config.
4. Replace the hotkey tracker.
5. Update controller, pill, inserter, logging level, and tray state.

Cancel never changes the original config. Direct manual TOML edits still require a restart; GUI edits apply immediately.

## Startup and shutdown

`app.py` owns composition and lifetime:

- Load config and `.env`.
- Acquire the named single-instance mutex.
- Create Qt components and native hook.
- Show the tray icon.
- On quit: stop hook, cancel/join workers, hide tray, release mutex.

The startup option is a per-user HKCU Run value, not a service. Packaged settings and default relative paths live under `%APPDATA%\STT Dictator`.
