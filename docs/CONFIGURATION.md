# Configuration reference

The recommended editor is **tray icon → Settings…**. Apply/Save validates and writes TOML, then updates the running app. Direct file edits require a restart.

## Files and paths

Source checkout:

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

Relative executable/model paths are resolved from the config file's directory. An alternate config can be supplied with `--config` or `STT_DICTATOR_CONFIG`.

`ConfigStore` rejects unknown keys and incorrect TOML types. This catches misspellings instead of silently using defaults.

## Complete example

```toml
[app]
enabled = true
hands_free_timeout_seconds = 300
min_recording_ms = 250
log_level = "INFO"

[hotkey]
key = "right_ctrl"
double_tap_ms = 280

[audio]
device = ""
block_ms = 100

[transcription]
backend = "local"
model_size = "small"
language = "en"
executable = "bin/whisper-cli.exe"
model_path = ""
threads = 4
request_timeout_seconds = 90
groq_model = "whisper-large-v3-turbo"
openai_model = "whisper-1"

[llm]
enabled = false
provider = "local"
model = "llama3.2:3b"
endpoint = ""
api_key_env = ""
request_timeout_seconds = 45
max_tokens = 1024

[clipboard]
restore_previous = false
restore_delay_ms = 1000
paste_delay_ms = 80

[ui]
position = "cursor"
opacity = 0.96
font_size = 10
show_idle = false
```

## `[app]`

| Key | Default | Meaning |
| --- | --- | --- |
| `enabled` | `true` | Accept global dictation input. Also available in the tray. |
| `hands_free_timeout_seconds` | `300` | Automatically stop/transcribe hands-free mode. Valid range: 1–3600 in TOML; GUI minimum is 5. |
| `min_recording_ms` | `250` | Discard shorter recordings. Range: 0–10000. |
| `log_level` | `INFO` | `DEBUG`, `INFO`, `WARNING`, or `ERROR`. GUI changes apply immediately. |

## `[hotkey]`

| Key | Default | Meaning |
| --- | --- | --- |
| `key` | `right_ctrl` | Single key or `modifier+trigger` chord. |
| `double_tap_ms` | `280` | Release/second-press window for hands-free mode. Must be positive. |

Examples:

```toml
key = "right_ctrl"
key = "caps_lock"
key = "f9"
key = "ctrl+alt+space"
```

Supported keys include letters, digits, F1–F24, navigation keys, common punctuation, Caps Lock, and left/right/generic Ctrl, Alt, Shift, and Windows modifiers. Put a non-modifier trigger last in a chord.

Ctrl remains passive and reaches the focused app. A Ctrl-containing chord has a short disambiguation window so it can be distinguished from Ctrl cancellation.

## `[audio]`

| Key | Default | Meaning |
| --- | --- | --- |
| `device` | `""` | Empty uses Windows default. Otherwise a sounddevice index, exact name, or unique substring. |
| `block_ms` | `100` | Capture block size in milliseconds. Normally leave unchanged. |

Use the GUI/tray selector where possible because hardware indexes can change. Capture is always mono, signed 16-bit PCM, 16 kHz.

## `[transcription]`

| Key | Default | Meaning |
| --- | --- | --- |
| `backend` | `local` | `local`, `groq`, or `openai`. |
| `model_size` | `small` | `small` or `medium`; chooses default local model filename. |
| `language` | `en` | Whisper language code. Empty enables auto-detection. |
| `executable` | `bin/whisper-cli.exe` | Local whisper.cpp CLI path. |
| `model_path` | `""` | Optional GGML path. Empty uses `models/ggml-<model_size>.bin`. |
| `threads` | `4` | Local whisper.cpp CPU threads. |
| `request_timeout_seconds` | `90` | Cloud transcription timeout. |
| `groq_model` | `whisper-large-v3-turbo` | Model sent to Groq. |
| `openai_model` | `whisper-1` | Model sent to OpenAI. |

The local CLI must support `-m`, `-f`, `-t`, `-l`, `-nt`, `-otxt`, and `-of`. Local mode never automatically falls back to a cloud provider.

## `[llm]`

| Key | Default | Meaning |
| --- | --- | --- |
| `enabled` | `false` | Disabled preserves raw Whisper output and avoids cleanup requests. |
| `provider` | `local` | `local`, `openai`, `anthropic`, or `groq`. |
| `model` | `llama3.2:3b` | Model name sent to the provider. |
| `endpoint` | `""` | Empty selects the provider default. |
| `api_key_env` | `""` | Environment-variable **name**, not the key value. Empty selects provider default. |
| `request_timeout_seconds` | `45` | Cleanup timeout. |
| `max_tokens` | `1024` | Maximum cleanup output tokens. |

Default endpoints:

| Provider | Endpoint | Default key variable |
| --- | --- | --- |
| `local` | `http://127.0.0.1:11434/v1/chat/completions` | `LOCAL_LLM_API_KEY` (optional) |
| `openai` | `https://api.openai.com/v1/chat/completions` | `OPENAI_API_KEY` |
| `anthropic` | `https://api.anthropic.com/v1/messages` | `ANTHROPIC_API_KEY` |
| `groq` | `https://api.groq.com/openai/v1/chat/completions` | `GROQ_API_KEY` |

Cloud cleanup sends the transcript, not the audio. If cleanup fails, raw Whisper text is inserted with a warning.

## `[clipboard]`

| Key | Default | Meaning |
| --- | --- | --- |
| `restore_previous` | `false` | False leaves final text on clipboard; true schedules prior clipboard restoration. |
| `restore_delay_ms` | `1000` | Delay before restoring the snapshot. |
| `paste_delay_ms` | `80` | Delay between setting text and native Ctrl+V. Range: 0–5000. |

Clipboard restoration is best-effort for formats exposed by Windows. Proprietary delayed-render formats may not survive a snapshot.

## `[ui]`

| Key | Default | Meaning |
| --- | --- | --- |
| `position` | `cursor` | `cursor`, `top_center`, or `bottom_center`. |
| `opacity` | `0.96` | Range: 0.25–1.0. |
| `font_size` | `10` | Pill font size in points. |
| `show_idle` | `false` | Keep the pill visible when idle. |

The pill is transparent to mouse input, non-activating, topmost, and repositioned within the available area of the active monitor.

## `.env` reference

```dotenv
GROQ_API_KEY=
OPENAI_API_KEY=
ANTHROPIC_API_KEY=
LOCAL_LLM_API_KEY=
```

Only selected providers need values. Existing process environment variables take precedence over `.env`. Restart after changing secrets. Never put secret values in `config.toml`, the settings GUI, screenshots, logs, or Git.
