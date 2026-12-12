# Troubleshooting and error reference

Start with the section matching the symptom. Do not disable antivirus or firewall protection globally as a diagnostic shortcut.

## Collect diagnostics

1. Right-click the tray icon → **Open log file**.
2. Note the exact tray error and the time it occurred.
3. Validate the active configuration:

   ```powershell
   # Source installation
   .\.venv\Scripts\python.exe .\run.py --validate-config

   # Packaged installation
   & "$env:LOCALAPPDATA\Programs\STT Dictator\STT Dictator.exe" --validate-config
   ```

4. For source startup errors, run with a console:

   ```powershell
   .\.venv\Scripts\python.exe .\run.py
   ```

Log locations:

- Source: `<project>\logs\stt-dictator.log`
- Packaged: `%APPDATA%\STT Dictator\logs\stt-dictator.log`

Logs contain operational errors, not transcripts or API keys. Review any log before sharing it because paths and device names can still be personal.

## App exits immediately or no tray icon appears

### Another instance is already running

The app intentionally exits with code 0 when another source or installed instance owns its named mutex. Check for both `STT Dictator.exe` and `pythonw.exe` running `run.pyw`. Exit one before starting the other.

A system startup entry can launch a source copy before you manually open the installed copy. Inspect **Task Manager → Startup apps** and the tray's **Launch at Windows startup** setting.

### Configuration is invalid

Run `--validate-config`. Common errors include an unknown TOML key, a boolean where an integer is expected, an unsupported backend, or invalid hotkey syntax. Fix the reported line or restore from `config.example.toml` after backing up local changes.

### Startup hook or tray creation failed

Read the log/startup dialog. Endpoint-security software may block `WH_KEYBOARD_LL`. The Windows shell must also provide a system tray. Run the app in a normal interactive desktop session, not as a Windows service or on a secure desktop.

### Missing runtime files after an incomplete install

Reinstall using the current `STT-Dictator-Setup.exe`. Keep `STT Dictator.exe`, `_internal`, and all DLLs together; copying only the EXE out of its folder will not work.

## Hotkey does nothing

- Confirm **Dictation enabled** in the tray and **Enable global hotkeys** in Settings.
- Close the Settings dialog; global dictation input is deliberately suspended while it is open.
- Try `f9` temporarily. Another utility may intercept Right Ctrl or Caps Lock first.
- Check antivirus/endpoint-protection logs for keyboard-hook blocking.
- Match the target app's privilege level. Input to elevated apps may require the dictation app to run elevated too.
- Restart after editing `config.toml` manually. GUI hotkey changes apply immediately.
- Test in a normal local desktop session. UAC/secure desktops and some remote-desktop sessions restrict hooks.

If Caps Lock is selected, the hook remains passive and does not consume the key. Choose another key if Caps Lock toggling is undesirable.

## Ctrl+C/V/Z stopped working or cancels unexpectedly

The native hook always calls `CallNextHookEx` and ignores injected Ctrl+V. If normal shortcuts fail, check other keyboard utilities and security software first.

During an active recording/processing operation, a new physical Ctrl press is intentionally a cancel gesture. With a Ctrl-containing hotkey chord, a short window distinguishes the full chord from standalone Ctrl. Cancel does not block the key from reaching the focused app.

## Hands-free behavior is wrong

- Double-tap within `hotkey.double_tap_ms`: press, release, then press again.
- The first release starts a grace window; a second press during it converts the same recording to hands-free.
- Tap once more to stop and transcribe.
- The mode is visible in the pill: **Recording — hold** or **Recording — hands-free**.
- Check `hands_free_timeout_seconds`; timeout automatically transcribes rather than discarding.
- A new Ctrl press cancels. For a full Ctrl chord, allow the app to recognize the complete chord.

## Settings do not apply

- Use **Apply** to save without closing or **Save** to apply and close.
- **Cancel** discards unsaved edits.
- A validation error leaves the previous config active.
- Check file permissions if `ConfigError` says the TOML cannot be saved.
- Direct file edits are not watched; restart after manual edits.
- API key changes in `.env` require a restart even though provider/model GUI changes apply immediately.

## Microphone is missing or cannot record

1. Select an explicit device in **Settings → General → Input device** and click **Refresh** after reconnecting hardware.
2. Enable **Windows Settings → Privacy & security → Microphone → Let desktop apps access your microphone**.
3. Check Windows input levels and test the device in another app.
4. If a saved numeric index is stale, reselect the device. Indexes can change when hardware reconnects.
5. A partial device name matching multiple devices is rejected as ambiguous; select the exact device in the GUI.

Capture always requests mono, 16-bit, 16 kHz PCM. A driver that rejects this format produces an `AudioError`; update the driver or use another input path.

## Recording is empty or too short

- Speak for at least `app.min_recording_ms` (250 ms by default).
- Confirm the selected input is not a stereo mix, virtual output, or muted device.
- Move closer to the microphone and check its gain.
- An empty provider/Whisper response is treated as an error, not inserted as blank text.

## Local whisper.cpp fails

### `whisper.cpp executable not found`

Set `transcription.executable` in Settings → Transcription. Packaged default:

```text
%APPDATA%\STT Dictator\bin\whisper-cli.exe
```

### `Whisper model not found`

Set `transcription.model_path`, or place the selected size at:

```text
%APPDATA%\STT Dictator\models\ggml-small.bin
%APPDATA%\STT Dictator\models\ggml-medium.bin
```

### DLL or model-load failure

Keep whisper.cpp DLLs beside `whisper-cli.exe`. Use a GGML model supported by that build. Run the CLI manually to see its native error:

```powershell
$Data = "$env:APPDATA\STT Dictator"
& "$Data\bin\whisper-cli.exe" -m "$Data\models\ggml-small.bin" -f "C:\path\to\test.wav" -nt
```

Try the small model first. Medium needs significantly more memory and processing time. A partial `.download` file is not a valid model; resume or restart the download and rename only after it completes.

### Slow transcription

The first run includes model loading. Use `small`, fewer background workloads, and an appropriate thread count. More threads are not always faster. Check CPU/RAM limits before switching to medium.

## Groq/OpenAI transcription fails

| Error/symptom | Action |
| --- | --- |
| `GROQ_API_KEY` or `OPENAI_API_KEY` missing | Add the selected provider's key to `.env`, then restart. |
| HTTP 401/403 or key rejected | Verify key, provider, account access, and that no extra quotes/spaces were added. |
| HTTP 429 | Check quota/rate limits and retry later. |
| Timeout/network error | Check internet, DNS, proxy, VPN, and firewall access. Increase timeout only if needed. |
| Empty/malformed response | Retry and check provider status/model availability. Review logs without sharing credentials. |

Cloud transcription sends the WAV to the selected provider. The app does not silently fall back to another cloud service.

## LLM cleanup fails or raw text is inserted

This is an intentional fallback. The tray warning includes the cleanup error, and raw Whisper text is inserted so the dictation is not lost.

- Disable cleanup if raw text is preferred.
- For a local endpoint, verify the server/model is running and the full chat-completions URL is correct.
- For cloud cleanup, check the provider key, model name, quota, and network.
- `api_key_env` is a variable name such as `OPENAI_API_KEY`, not the secret itself.
- Check timeout and maximum output token settings.

## Text is not inserted

- Leave the target app focused; the pill does not take focus.
- Check whether the target accepts clipboard paste at the caret.
- Increase `clipboard.paste_delay_ms` for slow apps.
- Check antivirus rules for `SendInput` and privilege mismatches.
- If Windows blocks simulated paste, the final text remains on the clipboard. Press Ctrl+V manually.
- UAC prompts and secure desktops cannot receive this input.

## Clipboard restoration is wrong

Increase `clipboard.restore_delay_ms` if the target pastes asynchronously. If restoration causes problems, set `restore_previous = false` to leave the transcript available.

Windows private delayed-render formats may not be snapshot/restored faithfully. Unicode text is supported; restoration of every image/proprietary format is not guaranteed.

## Installer, startup, and uninstall

- **SmartScreen warning:** builds are unsigned by default. Only bypass for a trusted build; signing is preferred for distribution.
- **Files in use:** exit the tray app before reinstalling. The installer also detects the app mutex and offers to close it.
- **No administrator prompt:** installation is per-user under `%LOCALAPPDATA%\Programs\STT Dictator`.
- **Startup uses an old path:** disable/re-enable Launch at Windows startup after moving from source to packaged installation.
- **Uninstall retained files:** `%APPDATA%\STT Dictator` is deliberately preserved for config, keys, models, and logs. Remove it manually only after backing up anything needed.

## Error classes for developers

| Exception | Meaning | Normal controller behavior |
| --- | --- | --- |
| `ConfigError` | Missing/invalid/unwritable settings | Startup failure or settings validation message |
| `AudioError` | Device enumeration, capture, WAV write/finalize failure | Discard safely, return to idle, notify |
| `TranscriptionError` | Local/cloud speech recognition failure | Return to idle, notify, no stale insertion |
| `LLMError` | Cleanup request/response failure | Insert raw Whisper text with warning |
| `ClipboardError` | Clipboard or `SendInput` failure | Notify; final text remains on clipboard when possible |
| `OperationCancelled` | User cancellation token observed | Ignore result and perform no insertion |
| `DictationError` | Base class for expected failures | Safe, actionable error boundary |

Unexpected worker exceptions are logged and shown as a generic failure with a pointer to the log. Do not expose stack traces, secrets, or transcripts in tray notifications.

## Reporting a reproducible problem

Include:

- App version and source/packaged installation type
- Windows version and target application
- Exact steps and expected/actual behavior
- Relevant sanitized log lines
- Selected backend/provider, not its key
- Whether the issue reproduces with `f9`, default microphone, LLM cleanup disabled, and Notepad

Do not attach private audio, transcripts, `.env`, or unsanitized config files.
