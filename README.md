# STT Dictator

Private, system-wide AI dictation for Windows, inspired by Wispr Flow. Hold a hotkey to dictate, double-tap it for hands-free recording, and insert cleaned text into the app that already has focus.

- Native, passive Windows low-level keyboard hook (normal Ctrl shortcuts are never swallowed)
- Mono 16 kHz, 16-bit PCM recording from a selectable microphone
- Fully offline **whisper.cpp**, or Groq/OpenAI Whisper APIs
- Optional cleanup with OpenAI, Anthropic, Groq, or a local OpenAI-compatible LLM
- Clipboard + native `SendInput` Ctrl+V insertion; no app-specific UI automation
- Non-activating, multi-monitor-aware floating status pill and system-tray menu
- No accounts, analytics, tracking, telemetry, or update requests

## Windows setup wizard

Run **`dist\STT-Dictator-Setup.exe`** for a standard Next/Back installer:

1. Welcome and license pages.
2. Choose an install location.
3. Choose optional desktop and Windows-startup shortcuts.
4. Select Install, then Finish. Optionally launch STT Dictator immediately.

The installer is per-user and does not request administrator rights. It adds Start Menu shortcuts and an entry under Windows installed apps. Uninstall from **Settings → Apps → Installed apps** or the Start Menu. Uninstall preserves `%APPDATA%\STT Dictator` so your settings, keys, models, and logs are not deleted.

The setup is not code-signed. Windows SmartScreen may warn; only use **More info → Run anyway** for a build you created or obtained from a trusted source.

To rebuild the wizard after building the app:

```powershell
.\scripts\build-installer.ps1
```

This uses a project-local NSIS compiler in `.tools`; it does not install NSIS system-wide. The installer definition is `packaging\installer.nsi`.

## Quick start from source

### 1. Install

1. Install 64-bit **Python 3.11 or newer**. Enable “Add Python to PATH.”
2. Open PowerShell in this folder and run:

   ```powershell
   .\scripts\install.ps1
   ```

   This creates a project-local `.venv`; it does not install packages globally. It also copies `config.example.toml` to `config.toml` and `.env.example` to `.env`.

3. Install either [local whisper.cpp](#local-whispercpp-offline) or configure a [cloud backend](#cloud-transcription). The default is local/offline.
4. Start the app:

   ```powershell
   .\run.ps1
   ```

   For a diagnostic console during development:

   ```powershell
   .\.venv\Scripts\python.exe .\run.py
   ```

Look for the microphone icon in the Windows system tray. The app has no main window.

### 2. Dictate

The default hotkey is **Right Ctrl**:

| Action | Result |
| --- | --- |
| Hold Right Ctrl and speak | Shows **Recording — hold** |
| Release Right Ctrl | Stops and transcribes after a short double-tap grace period |
| Press, release, then press Right Ctrl again quickly | Continues the same recording in **Recording — hands-free** mode |
| Tap Right Ctrl during hands-free recording | Stops and transcribes |
| Leave hands-free recording active for 5 minutes | Automatically stops and transcribes |
| Press a new Ctrl key while recording/processing | Cancels without inserting text |

The pill also shows **Transcribing**, **Inserted**, **Cancelled**, or an error. It does not accept mouse input or steal keyboard focus.

> With the default Right Ctrl hotkey, press **Left Ctrl** to cancel an active hold-to-talk recording. Either Ctrl cancels while transcription/cleanup is running. In hands-free mode, the Right Ctrl tap used to stop is treated as a stop command, not cancellation. A different/new Ctrl press still cancels.

## Local whisper.cpp (offline)

The application itself never falls back to a cloud service. With `backend = "local"`, transcription runs entirely on your PC.

### Install the executable

Download a current Windows release of [whisper.cpp](https://github.com/ggml-org/whisper.cpp), or build it with CMake. Put `whisper-cli.exe` and any DLLs shipped beside it in:

```text
bin\whisper-cli.exe
```

Older whisper.cpp versions called the program `main.exe`. Either rename it to `whisper-cli.exe`, or set `transcription.executable` to its actual path. The configured CLI must support `-m`, `-f`, `-t`, `-l`, `-nt`, `-otxt`, and `-of`.

### Install a model

Download a `small` or `medium` GGML model into `models`:

```powershell
# Explicit, user-initiated download; approximately 466 MB for small.
.\scripts\download-whisper-model.ps1 -Model small

# Or, higher accuracy but a much larger download and slower inference:
.\scripts\download-whisper-model.ps1 -Model medium
```

The expected default paths are:

```text
models\ggml-small.bin
models\ggml-medium.bin
```

Set `transcription.model_size = "medium"` to use the latter. You can instead set `transcription.model_path` to any absolute or config-relative GGML model path. Keep `llm.enabled = false` for a fresh, fully offline installation. To clean text offline too, use a local LLM as described below.

The microphone WAV is temporary and is deleted after transcription, failure, or cancellation. Logs contain operational errors, not transcripts or API keys.

## Cloud transcription

Copy `.env.example` to `.env` beside `config.toml` and fill in only the required keys:

```dotenv
GROQ_API_KEY=your_groq_key
OPENAI_API_KEY=your_openai_key
ANTHROPIC_API_KEY=your_anthropic_key
# Optional; most local servers do not need one:
LOCAL_LLM_API_KEY=
```

Never commit or share `.env`. Keys are read from the process environment at startup; `.env` is loaded without overriding existing environment variables. Restart after changing keys.

Select **Groq Whisper API** or **OpenAI Whisper API** from the tray menu, or set:

```toml
[transcription]
backend = "groq" # or "openai"
groq_model = "whisper-large-v3-turbo"
openai_model = "whisper-1"
```

Cloud mode sends the recorded audio to the selected provider. Invalid keys, rate limits, timeouts, unavailable networks, empty responses, and malformed responses produce tray errors without inserting stale text.

## Optional LLM cleanup

The fixed cleanup instruction removes fillers/repeated false starts, repairs punctuation/capitalization and obvious recognition errors, and returns only cleaned text. No chat history is sent. If cleanup fails, STT Dictator inserts the raw Whisper transcript and displays a warning rather than losing the dictation.

### OpenAI-compatible local LLM (offline cleanup)

Run an OpenAI-compatible server such as Ollama or LM Studio, then configure:

```toml
[llm]
enabled = true
provider = "local"
model = "llama3.2:3b"
endpoint = "http://127.0.0.1:11434/v1/chat/completions"
api_key_env = "" # LOCAL_LLM_API_KEY is optional
```

Adjust the model and endpoint to your server. A loopback request to your local server is the only connection made by this cleanup configuration.

### OpenAI, Groq, or Anthropic cleanup

Examples:

```toml
[llm]
enabled = true
provider = "openai"
model = "gpt-4.1-mini"
endpoint = "" # provider default
api_key_env = "" # OPENAI_API_KEY
```

```toml
[llm]
enabled = true
provider = "groq"
model = "llama-3.3-70b-versatile"
endpoint = "" # provider default
api_key_env = "" # GROQ_API_KEY
```

```toml
[llm]
enabled = true
provider = "anthropic"
model = "claude-sonnet-4-5"
endpoint = "" # provider default
api_key_env = "" # ANTHROPIC_API_KEY
```

Provider model availability changes over time; use a model enabled for your account. Cloud cleanup sends the **transcript**, not the audio, to that provider. To paste raw Whisper output, set `llm.enabled = false`.

## Hotkey and microphone settings

Edit `config.toml` directly or use **Open settings file** in the tray:

```toml
[hotkey]
key = "right_ctrl"
double_tap_ms = 280

[audio]
device = "" # Windows default input
```

Other hotkey examples:

```toml
key = "caps_lock"
key = "f9"
key = "ctrl+alt+space"
key = "right_ctrl" # default
```

Supported keys include letters, digits, F1–F24, common navigation/punctuation keys, Caps Lock, and left/right/generic Ctrl, Alt, Shift, and Windows modifiers. For a chord, put the non-modifier trigger last. Changes to `hotkey.key` require an app restart. Microphone and backend selections in the tray are saved immediately and apply to subsequent recordings.

`audio.device` accepts a numeric sounddevice index, an exact device name, or a unique substring. Prefer the tray **Microphone** menu because device indexes can change after reconnecting hardware.

All keyboard events are observed with `WH_KEYBOARD_LL` and passed onward with `CallNextHookEx`. Injected Ctrl+V events are ignored by the hook. The app never suppresses Ctrl+C, Ctrl+V, Ctrl+Z, or other normal shortcuts.

## Clipboard behavior

By default, the final transcript stays on the clipboard after insertion so you can paste it again:

```toml
[clipboard]
restore_previous = false
restore_delay_ms = 1000
paste_delay_ms = 80
```

Set `restore_previous = true` to snapshot the prior clipboard and restore it after a delay. Text and formats exposed through the Windows clipboard API are restored on a best-effort basis; private owner-delayed formats from some applications may not be restorable. If simulated paste is blocked, the final text remains available on the clipboard for manual Ctrl+V.

Insertion uses the currently focused window; the pill is explicitly non-activating. Windows secure desktops, UAC prompts, and apps running at a higher integrity level can block input to those windows.

## Launch at Windows startup

Right-click the tray icon and enable **Launch at Windows startup**. This writes only the current user's value:

```text
HKCU\Software\Microsoft\Windows\CurrentVersion\Run\STTDictator
```

No administrator rights or system service are required. Disable the same menu item to remove it. In a source installation, startup uses the project-local `.venv` and `run.pyw`, so keep the project in a stable location. In a packaged build, it starts the packaged executable.

For an all-user/service installation, use your organization's normal deployment tooling instead; this app intentionally uses a per-user setting.

## Build a standalone executable

```powershell
.\scripts\build.ps1
```

The script installs development dependencies into `.venv`, runs tests, and invokes PyInstaller. Output:

```text
dist\STT Dictator\STT Dictator.exe
```

Keep the entire generated folder together. Packaged settings, `.env`, logs, and default relative `bin`/`models` paths live under:

```text
%APPDATA%\STT Dictator\
```

Copy `config.example.toml` to that location as `config.toml`, or launch once to generate it. A missing packaged config is created automatically. Code signing is not included; signing the executable and installer is recommended for distribution.

## Privacy and network behavior

- There is no account system, analytics, telemetry, crash reporting, advertising identifier, or automatic updater.
- Fresh defaults use local Whisper and disable LLM cleanup. After you install the local executable/model, this configuration performs no network requests.
- Local Whisper sends neither audio nor transcripts to a Whisper cloud API.
- Groq/OpenAI transcription sends audio to the selected provider.
- Cloud LLM cleanup sends the raw transcript to the selected LLM provider.
- A local LLM uses the configured loopback/local endpoint; an offline cleanup setup requires both local Whisper and a local LLM or disabled cleanup.
- API keys exist only in `.env`/environment variables. They are not written to config or logs.
- Temporary WAV files and local logs can contain sensitive operational metadata; protect your Windows user profile as usual. Provider retention and privacy policies apply whenever you opt into a cloud provider.

## Windows permissions and security software

Depending on your Windows policy, you may need to:

1. Enable **Settings → Privacy & security → Microphone → Let desktop apps access your microphone**.
2. Allow the app through endpoint-security software that restricts low-level keyboard hooks, clipboard access, or `SendInput`.
3. Run STT Dictator at the same privilege level as the target app. To dictate into an elevated app, Windows may require STT Dictator to run elevated too. Running elevated continuously is not recommended unless needed.
4. Permit Python/PyInstaller executables in controlled-folder-access or antivirus rules. Only add exceptions for files you built or obtained from a trusted source.

Corporate application-control policies can still block hooks, executables, audio devices, or input simulation. Contact your administrator rather than disabling security protections globally.

## Troubleshooting

### Hotkey does not register

- Confirm the app is running and **Dictation enabled** is checked.
- Check `logs\stt-dictator.log` via **Open log file**.
- Try `f9` or `ctrl+alt+space`; another utility may intercept Right Ctrl/Caps Lock first.
- Check antivirus/endpoint-protection hook restrictions.
- Match the target app's elevation/integrity level. Global hooks cannot operate on the Windows secure desktop/UAC screen.
- Restart after editing the hotkey. Some remote-desktop, gaming, and accessibility tools change hook behavior.

### No microphone or silent transcription

- Select an explicit device in the tray **Microphone** menu and verify Windows input levels.
- Enable desktop microphone privacy access; reconnect USB devices and reselect them.
- The requested stream is mono, 16-bit, 16 kHz. A rare driver that rejects it will produce a detailed error; choose another input/driver or update the audio driver.
- Speak for at least `app.min_recording_ms` (250 ms by default). Empty/very short recordings are discarded.

### whisper.cpp does not load

- Verify `transcription.executable` and `transcription.model_path` in `config.toml`.
- Keep whisper.cpp DLLs beside `whisper-cli.exe` and use a model supported by that build.
- Run the executable manually with `-m <model> -f <wav>` to see native errors.
- Try `small` before `medium`; medium needs substantially more RAM and compute.

### Cloud/API errors

- Verify the selected provider's key in `.env`, restart, and check network/proxy/firewall access.
- HTTP 401/403 usually means an invalid/unauthorized key; HTTP 429 means rate/quota limits.
- LLM errors intentionally fall back to raw Whisper text. Disable cleanup or select a working local endpoint if you require offline use.

### Paste is blocked or goes to the wrong app

- Do not click the pill; leave the destination app focused throughout dictation.
- Check security software's input-simulation rules and elevation mismatch.
- If `SendInput` fails, manually press Ctrl+V; the final transcript is left on the clipboard.
- Increase `clipboard.paste_delay_ms` for slow applications. Clipboard restoration can be disabled if a target app pastes asynchronously after the restoration delay.

### Clipboard restoration is incomplete

Increase `clipboard.restore_delay_ms`, or keep `restore_previous = false`. Some apps expose proprietary delayed-render clipboard formats that Windows cannot snapshot faithfully. Normal Unicode text is supported; restoration of every private format cannot be guaranteed.

### Validate configuration

```powershell
.\.venv\Scripts\python.exe .\run.py --validate-config
.\.venv\Scripts\python.exe .\run.py --config "D:\Dictation\config.toml" --validate-config
```

## Development and tests

```powershell
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe -m ruff check src tests
```

Project layout:

```text
src/stt_dictator/
  app.py             composition and single-instance lifetime
  controller.py      hold/hands-free/processing state machine
  hotkey.py          passive native keyboard hook and chord parser
  audio.py           microphone selection and WAV capture
  transcribers.py    whisper.cpp, Groq, and OpenAI transcription
  llm.py             fixed-prompt cleanup providers
  pipeline.py        cancellable worker operation
  clipboard.py       clipboard snapshots and text insertion
  input.py           native SendInput Ctrl+V
  startup.py         HKCU startup registration
  ui/                floating pill, tray, and icons
```

Real microphone, whisper.cpp inference, provider APIs, global input, and target-app paste behavior require a manual Windows smoke test; unit tests use fakes and do not send network requests or type into other apps.
