# Adding backends and providers

Use this guide when adding a speech-to-text engine, cloud transcription service, or LLM cleanup provider. Keep the existing offline guarantee and cancellation semantics.

## Add a transcription backend

### 1. Implement `Transcriber`

In `transcribers.py`, subclass the abstract interface:

```python
class Transcriber(ABC):
    @abstractmethod
    def transcribe(self, audio_path: Path, cancel_event: threading.Event) -> str:
        ...
```

The implementation receives a mono 16 kHz, signed 16-bit PCM WAV. Return only transcript text.

Rules:

- Accept the path and cancellation event; do not read global controller state.
- Raise `TranscriptionError` for expected user-facing failures.
- Raise `OperationCancelled` when the token is set.
- Never print or log the API key, raw audio, or transcript.
- Check required executable/model/key inputs before starting work.
- Use explicit HTTP timeouts and subprocess argument lists without `shell=True`.
- Clean temporary outputs and child processes in `finally`.
- Return an actionable error for empty text rather than inserting an empty string.

### 2. Register configuration

Add the backend name to `Config.validate` in `config.py`. Add any model/endpoint/timeout settings to `TranscriptionConfig`, `config.example.toml`, and [Configuration reference](CONFIGURATION.md).

Do not store API keys in TOML. Add a variable name to `.env.example` and read it with `os.environ` at operation creation time.

### 3. Register the factory and UI

Update:

- `create_transcriber(config)` in `transcribers.py`
- Backend choices in `ui/tray.py`
- Backend choices in `ui/settings.py`
- User documentation and privacy behavior

Tray selection saves immediately and subsequent workers read the new config. Do not cache a transcriber across recordings unless its lifetime and reconfiguration are explicitly handled.

### 4. Test without real network calls

Add tests for:

- Factory selection
- Missing credentials and files
- Request parameters and endpoint
- Successful response parsing
- Empty/malformed responses
- HTTP 401/403, 429, timeout, and network failure
- Cancellation before and during work
- Child-process cleanup if applicable

Mock `httpx.Client` or `subprocess.Popen`. Do not require provider credentials in the test suite.

## Add an LLM cleanup provider

`LLMCleaner` currently supports two protocol shapes:

- OpenAI-compatible chat completions: local, OpenAI, Groq
- Anthropic messages

A compatible provider usually needs only default endpoint/key entries in `_DEFAULT_ENDPOINTS` and `_DEFAULT_KEY_ENV`, plus validation and UI registration. A different response protocol gets a dedicated method like `_clean_anthropic`.

Preserve the existing contract:

- Use `CLEANUP_PROMPT` as the fixed system instruction.
- Send only the current raw transcript; no conversation history.
- Use deterministic output (`temperature = 0`) where supported.
- Return only cleaned text.
- Reject empty or malformed content with `LLMError`.
- Do not add Markdown fences, quotation marks, explanations, or metadata.
- Honor cancellation before and after the request.

`SpeechPipeline` intentionally catches `LLMError` and inserts raw Whisper text with a warning. Do not catch `OperationCancelled` as an LLM failure.

## Local model endpoints

A local OpenAI-compatible endpoint is appropriate for offline cleanup. The default is loopback Ollama-compatible routing, but the user can override the full chat-completions URL for LM Studio or another server.

A loopback endpoint still uses HTTP. Document that accurately: “no external network traffic” is preferable to claiming that no socket is used.

## Adding a non-HTTP engine

Keep network and subprocess lifetimes inside the worker. If an SDK uses background threads or asynchronous callbacks, adapt them into a blocking `transcribe`/`clean` call that checks cancellation and has bounded shutdown. Do not call SDKs directly from the GUI thread.

Fully offline claims require auditing transitive behavior: disable SDK analytics, auto-update checks, crash reporting, and remote model downloads. A local inference engine does not automatically make the whole configuration offline if cleanup remains cloud-based.

## Provider checklist

Before release:

- [ ] Config default and validation documented
- [ ] Tray and Settings GUI choices added
- [ ] `.env.example` updated without a real key
- [ ] Success and failure parsing tested
- [ ] Timeout and cancellation tested
- [ ] No secret/transcript logging
- [ ] Temporary resources cleaned
- [ ] Privacy guide updated with exactly what is sent
- [ ] Manual real-provider smoke test completed when credentials are available
