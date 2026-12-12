# STT Dictator documentation

Use this index to find the right guide. The [project README](../README.md) remains the fastest installation and daily-use guide.

## Using the app

- [Configuration reference](CONFIGURATION.md) — every setting, provider examples, paths, hotkey syntax, and clipboard behavior.
- [Troubleshooting and error reference](TROUBLESHOOTING.md) — startup, hotkeys, microphones, Whisper, APIs, insertion, and installer failures.
- [Privacy and security](PRIVACY_SECURITY.md) — data flows, local/offline behavior, secrets, permissions, and security limitations.

## Developing the app

- [Development guide](DEVELOPMENT.md) — environment setup, workflow, conventions, and common development tasks.
- [Architecture](ARCHITECTURE.md) — components, state machine, threading, native Windows integration, and cleanup lifecycle.
- [Adding backends and providers](EXTENDING_BACKENDS.md) — new Whisper services, LLM providers, settings, and tests.
- [Testing](TESTING.md) — automated tests, Qt tests, native API tests, and release smoke testing.
- [Windows smoke test](WINDOWS_SMOKE_TEST.md) — manual end-to-end release checklist.

## Building and distributing

- [Release guide](RELEASING.md) — versioning, standalone builds, NSIS installer, hashes, signing, and release checklist.

## Documentation rules

Keep documentation close to the behavior it describes:

1. Update the relevant guide in the same change as the code.
2. Document defaults and whether a change applies immediately or needs a restart.
3. Never include real API keys, personal audio, transcripts, or user-specific paths in examples.
4. Mark features that require manual Windows testing; mocks cannot prove global hooks, microphone capture, or insertion work in every target app.
5. Keep cloud privacy claims precise: local Whisper is offline, but a cloud LLM still sends the transcript unless cleanup is disabled or local.
