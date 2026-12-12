# Privacy and security

## Data-flow summary

STT Dictator has no account system, telemetry, analytics, advertising identifier, crash reporter, automatic updater, or remote logging. Network requests occur only for the transcription/LLM providers selected by the user, or for explicit user/developer download actions outside normal dictation.

| Configuration | Audio destination | Transcript destination |
| --- | --- | --- |
| Local Whisper + cleanup disabled | Local whisper.cpp only | Clipboard and focused app only |
| Local Whisper + local LLM | Local whisper.cpp only | Configured local/loopback LLM endpoint |
| Local Whisper + cloud LLM | Local whisper.cpp only | Selected cloud LLM |
| Groq/OpenAI Whisper + cleanup disabled | Selected Whisper provider | Clipboard and focused app after provider response |
| Groq/OpenAI Whisper + cloud LLM | Selected Whisper provider | Selected LLM provider, which may be a second provider |

Local transcription never silently falls back to a cloud Whisper service. A cloud cleanup error falls back to the already-created raw transcript; it does not resend audio.

## Fully offline use

For a fresh offline configuration:

1. Install `whisper-cli.exe`, its DLLs, and a GGML model locally.
2. Select `transcription.backend = "local"`.
3. Keep `llm.enabled = false`, or configure a trusted local LLM endpoint.
4. Install all dependencies/models before disconnecting.

A local LLM normally uses HTTP over loopback. That is still a local socket, but no external provider receives the transcript. Review the local server's own logging, telemetry, model downloads, and retention settings separately.

## Audio and temporary files

Recording produces a temporary mono 16 kHz WAV in the Windows temporary directory. Ownership passes from `AudioRecorder` to `PipelineWorker` after capture stops.

The app attempts deletion after success, transcription failure, cancellation, and startup failure. Antivirus locks, abrupt process termination, power loss, or OS errors can leave a temporary WAV behind. Check the Windows temp directory if sensitive audio may remain after a crash.

Hands-free recording can last up to `hands_free_timeout_seconds` (300 seconds by default). The timeout automatically transcribes; it does not discard the audio. Cancel with Ctrl when a session was started accidentally.

## Transcripts and clipboard

Final text is intentionally inserted into the focused app and placed on the Windows clipboard. By default it remains there for repeated pasting. Other apps with clipboard access may be able to read it.

With `restore_previous = true`, the app schedules restoration of a prior clipboard snapshot. This reduces how long the transcript remains but cannot guarantee complete restoration of every proprietary format. Clear the clipboard manually when handling highly sensitive text.

Do not dictate secrets into cloud-backed configurations without accepting that provider's data terms.

## API keys and local configuration

Keys are read from process environment variables or `.env`; they are never written to TOML by the settings GUI.

- `.env` is plain text protected only by the Windows user profile's filesystem permissions.
- Existing environment variables override `.env` values.
- `.env` and `config.toml` are Git-ignored.
- HTTPX authorization errors are translated into safe messages; keys are not logged.
- Use separate limited-quota keys for testing and rotate exposed keys immediately.

Protect the Windows user account and consider OS disk encryption for sensitive local data. The app does not provide its own secret vault.

## Keyboard hook and simulated input

The app installs a passive `WH_KEYBOARD_LL` hook to recognize hotkeys and Ctrl cancellation. Hook callbacks receive key events needed for that behavior, but the app does not store a keystroke log or transmit typing.

Every event is passed to `CallNextHookEx`. Injected Ctrl+V is ignored by the hook so insertion does not cancel itself. The app does not suppress normal Ctrl shortcuts.

`SendInput` emits only Ctrl+V for insertion. It does not use app-specific UI automation and cannot type into Windows secure desktops/UAC prompts. Privilege mismatches and endpoint-security policies can block hooks or simulated input.

## Local logs

Rotating logs live under the config directory and have bounded size/count. They can contain:

- Timestamps and error messages
- Executable/model/config paths
- Microphone names and device errors
- Provider/network failure categories

They are not intended to contain audio, transcripts, or API keys. Review logs before sharing because device names and paths may still identify a user or machine.

## Windows permissions and elevation

The normal installation and startup registration are per-user:

- Install: `%LOCALAPPDATA%\Programs\STT Dictator`
- Data: `%APPDATA%\STT Dictator`
- Startup: HKCU Run registry key

No service or administrator rights are required for ordinary use. Running elevated only to reach an elevated target app increases the app's access and should be avoided unless necessary.

Microphone desktop-app privacy access must be enabled. Antivirus/endpoint-protection exceptions should be narrow and limited to a trusted build; never disable security software globally for this app.

## Distribution trust

PyInstaller and NSIS builds are unsigned by default. SmartScreen warnings are expected for unsigned/new files. For public distribution, sign final artifacts and publish SHA-256 hashes after signing.

Only install builds from a trusted source. A hash verifies which bytes were published; it does not prove the publisher is trustworthy without a trusted signature or independently verified hash.

## Security limitations

- The single-instance mutex prevents duplicate operation; it is not a security boundary.
- Clipboard and focused-app insertion are not confidential channels.
- Local files inherit Windows profile security; there is no application-level encryption.
- Provider retention, training, regional processing, and account policies are controlled by the selected provider.
- A local model can be malicious or incompatible. Download executables/models only from trusted sources and verify provenance where possible.
- Enterprise policy can restrict global hooks, clipboard, microphone, subprocesses, network access, and simulated input. Follow organizational policy rather than bypassing it.
