# STT Dictator

Private, system-wide AI dictation for Windows. Hold a hotkey to speak, release to transcribe, and insert the result directly into the focused application.

STT Dictator supports fully offline transcription with whisper.cpp, optional Groq/OpenAI transcription, and optional LLM cleanup. It runs from the system tray with a floating status pill and a native settings GUI.

## Features

- **Hold-to-talk:** record while a global hotkey is held
- **Hands-free mode:** double-tap the hotkey to keep recording; tap again to stop
- **Passive cancellation:** press Ctrl to cancel without blocking Ctrl+C/V/Z
- **Offline speech recognition:** local whisper.cpp with small or medium GGML models
- **Cloud options:** Groq Whisper API or OpenAI Whisper API
- **Optional transcript cleanup:** OpenAI, Anthropic, Groq, or a local OpenAI-compatible LLM
- **Native settings GUI:** edit hotkeys, microphone, providers, clipboard, and overlay options
- **System-wide insertion:** Windows clipboard plus native `SendInput` Ctrl+V
- **Tray integration:** microphone/backend selection, hands-free control, startup, and settings
- **Windows installer:** standard Next/Back wizard with optional shortcuts
- **Privacy-first:** no accounts, analytics, telemetry, advertising, or automatic update requests

## Installation

### Windows setup wizard

Use **`STT-Dictator-Setup.exe`** from a release artifact, or build it locally as described below.

The wizard provides:

1. Welcome and license pages
2. Install-location selection
3. Optional desktop and Windows-startup shortcuts
4. Install and Finish pages, with an option to launch immediately

Installation is per-user and does not require administrator rights. The default location is:

```text
%LOCALAPPDATA%\Programs\STT Dictator
```

Uninstall through **Settings → Apps → Installed apps** or the Start Menu. Uninstall preserves `%APPDATA%\STT Dictator`, including settings, keys, models, and logs.

> **Important:** the installer does not bundle whisper.cpp or a Whisper model. For offline transcription, install those files using the next section, or configure a cloud provider.

### Offline whisper.cpp setup

1. Download a Windows x64 release of [whisper.cpp](https://github.com/ggml-org/whisper.cpp).
2. Place `whisper-cli.exe` and its required DLLs in the packaged data directory:

   ```text
   %APPDATA%\STT Dictator\bin\
   ```

3. Download a small or medium GGML model into:

   ```text
   %APPDATA%\STT Dictator\models\ggml-small.bin
   %APPDATA%\STT Dictator\models\ggml-medium.bin
   ```

4. Select **Local whisper.cpp (offline)** in **Settings → Transcription**.

For a source checkout, the default paths are instead `bin\` and `models\` beside `config.toml`. The model helper downloads the small model for source development:

```powershell
.\scripts\download-whisper-model.ps1 -Model small
```

Use `-Model medium` for higher accuracy and substantially higher resource usage. See the [configuration guide](docs/CONFIGURATION.md) for custom executable/model paths.

### Cloud transcription

Copy `.env.example` to `.env` beside the active `config.toml` and fill in only the required keys:

```dotenv
GROQ_API_KEY=
OPENAI_API_KEY=
ANTHROPIC_API_KEY=
LOCAL_LLM_API_KEY=
```

Then select Groq or OpenAI in **Settings → Transcription**, or use the tray backend menu. Restart after changing `.env` values.

Never commit `.env`. Cloud transcription sends audio to the selected provider; cloud LLM cleanup sends the transcript to the selected LLM provider.

## Daily use

The default hotkey is **Right Ctrl**.

| Action | Result |
| --- | --- |
| Hold Right Ctrl and speak | Shows **Recording — hold** |
| Release Right Ctrl | Stops and starts transcription after the double-tap grace period |
| Press, release, then press Right Ctrl again quickly | Continues in **Recording — hands-free** mode |
| Tap Right Ctrl during hands-free mode | Stops and transcribes |
| Leave hands-free mode active for 5 minutes | Automatically stops and transcribes |
| Press a new Ctrl key while recording or processing | Cancels without inserting text |

The floating pill shows recording mode, transcription progress, insertion, cancellation, and errors. It does not steal focus or accept mouse input.

With the default Right Ctrl hotkey, use **Left Ctrl** to cancel an active hold recording. In hands-free mode, the Right Ctrl tap used to stop is treated as a stop command rather than cancellation.

## Settings GUI

Right-click the tray icon → **Settings…**.

| Tab | Options |
| --- | --- |
| **General** | Enable dictation, hotkey, double-tap interval, hands-free timeout, microphone, logging |
| **Transcription** | Backend, local/cloud models, language, executable/model paths, threads, timeouts |
| **LLM cleanup** | Enable cleanup, provider, model, endpoint, API-key variable, output limits |
| **Insertion & overlay** | Clipboard restoration, paste delays, pill position, opacity, font size, idle visibility |

- **Apply:** validate, save, and update the running app without closing
- **Save:** apply and close
- **Cancel:** discard unsaved edits

Global dictation input is suspended while the dialog is open. API key values remain in `.env`; the GUI stores only the environment-variable name.

You can also edit `config.toml` directly or choose **Open settings file**. Direct file edits require an app restart; GUI changes apply immediately.

## Configuration files

Source installation:

```text
<project>\config.toml
<project>\.env
<project>\logs\stt-dictator.log
```

Packaged installation:

```text
%APPDATA%\STT Dictator\config.toml
%APPDATA%\STT Dictator\.env
%APPDATA%\STT Dictator\logs\stt-dictator.log
```

The complete setting reference, provider examples, hotkey syntax, and clipboard behavior are in **[Configuration reference](docs/CONFIGURATION.md)**.

## Privacy

- Local Whisper processes audio on your PC.
- Fresh defaults use local Whisper and disable LLM cleanup.
- No local/cloud fallback occurs automatically.
- A local LLM endpoint can provide offline cleanup; otherwise disable cleanup for fully offline use.
- Groq/OpenAI transcription sends audio to that provider.
- Cloud LLM cleanup sends the raw transcript to that provider.
- API keys are read from environment variables or `.env`, never stored in the GUI or TOML.
- Temporary WAV deletion is attempted after success, failure, and cancellation.
- Logs contain operational errors, not transcripts or API keys.

See **[Privacy and security](docs/PRIVACY_SECURITY.md)** for clipboard, temporary-file, permissions, and provider-retention considerations.

## Run from source

Requirements: 64-bit Windows and Python 3.11 or newer.

```powershell
git clone https://github.com/lmao-create/stt-dictator.git
Set-Location stt-dictator
.\scripts\install.ps1
.\run.ps1
```

For a diagnostic console:

```powershell
.\.venv\Scripts\python.exe .\run.py
```

Validate configuration without starting global hooks:

```powershell
.\.venv\Scripts\python.exe .\run.py --validate-config
```

Only one source or packaged instance can run at a time. Exit the existing tray instance before launching another.

## Build and test

Install development dependencies and run checks:

```powershell
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe -m ruff check src tests
```

Build the standalone app and installer:

```powershell
.\scripts\build.ps1
.\scripts\build-installer.ps1
```

Outputs:

```text
dist\STT Dictator\STT Dictator.exe
dist\STT-Dictator-Setup.exe
```

Keep the entire standalone `STT Dictator` folder together. The installer is self-contained. Builds are unsigned by default; sign final artifacts before public distribution.

See the **[release guide](docs/RELEASING.md)** for versioning, hashes, signing, and release checklists.

## Documentation

The full documentation hub is at **[docs/README.md](docs/README.md)**.

| Guide | Purpose |
| --- | --- |
| [Development](docs/DEVELOPMENT.md) | Environment, conventions, and common feature tasks |
| [Architecture](docs/ARCHITECTURE.md) | State machine, threading, native APIs, and ownership |
| [Configuration](docs/CONFIGURATION.md) | Complete settings and provider reference |
| [Adding backends](docs/EXTENDING_BACKENDS.md) | New transcription engines and LLM providers |
| [Troubleshooting](docs/TROUBLESHOOTING.md) | Error reference and step-by-step fixes |
| [Testing](docs/TESTING.md) | Automated, native Windows, GUI, and provider testing |
| [Windows smoke test](docs/WINDOWS_SMOKE_TEST.md) | Manual end-to-end release checklist |
| [Releasing](docs/RELEASING.md) | Standalone builds, installer, signing, and artifacts |
| [Privacy and security](docs/PRIVACY_SECURITY.md) | Data flows, local files, secrets, and permissions |

## Troubleshooting

- **App exits immediately:** another source or packaged instance may already be running.
- **Hotkey does nothing:** check Dictation enabled, close Settings, and try `f9` temporarily.
- **Local backend fails:** verify `whisper-cli.exe`, DLLs, and the selected GGML model exist.
- **Microphone fails:** enable desktop microphone privacy access and select an explicit input.
- **Cloud request fails:** check `.env`, provider key, model, network, quota, and restart after key changes.
- **Raw text is inserted:** LLM cleanup failed and the app intentionally preserved the Whisper result.
- **Paste is blocked:** manually press Ctrl+V; the final transcript remains on the clipboard.

Use **[Troubleshooting and error reference](docs/TROUBLESHOOTING.md)** for detailed diagnostics and log locations.

## License

[MIT](LICENSE)
