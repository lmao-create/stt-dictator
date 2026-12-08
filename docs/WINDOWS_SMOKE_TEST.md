# Windows release smoke test

Run these checks on each supported Windows release before distribution. Do not use real API keys on shared test machines.

1. **Startup/tray:** launch with `run.pyw`; one tray icon appears, no console or focus theft occurs, and a second launch exits without a second icon.
2. **Hold mode:** hold Right Ctrl in Notepad, dictate two sentences, release. The pill shows hold → Transcribing → Inserted; text lands at the caret and remains on the clipboard.
3. **Hands-free:** press/release/press the hotkey within the configured interval. Recording continues with no key held. Tap once to stop and insert.
4. **Timeout:** temporarily set `hands_free_timeout_seconds = 5`, restart, start hands-free, and verify automatic transcription after five seconds. Restore 300 afterward.
5. **Cancel recording:** start recording, press a new Ctrl key, and verify immediate discard/no insertion. Check recorded temporary WAVs are removed.
6. **Cancel processing:** start processing a longer utterance and press Ctrl. Verify no delayed insertion and that a subsequent dictation is accepted.
7. **Normal shortcuts:** with the app idle and active, verify Ctrl+C, Ctrl+V, Ctrl+Z, Ctrl+A, and Alt+Ctrl combinations in multiple targets.
8. **Targets:** test Notepad, a browser text field, VS Code, a chat app, and an Office app if available. Confirm focus remains in the target.
9. **Monitors:** move the cursor to monitors with different DPI/scaling and verify the pill remains visible and does not activate.
10. **Microphones:** test Windows default and an explicit USB input. Disconnect during idle, reselect, and confirm useful errors for unavailable devices.
11. **Local offline:** disable network access, use local Whisper with LLM disabled, and transcribe successfully. Repeat with a working local LLM if supported.
12. **Cloud errors:** with test credentials, verify invalid key, disconnected network, and timeout errors do not crash or insert old text.
13. **LLM fallback:** use an unreachable cleanup endpoint and confirm raw Whisper text is inserted with a warning.
14. **Clipboard:** test leave-transcript mode and restore-previous mode with copied text. Confirm blocked paste leaves final text available for manual Ctrl+V.
15. **Startup:** toggle Launch at Windows startup, sign out/in, and verify one tray instance. Disable it and verify the Run value is removed.
16. **Packaged app:** build and repeat hold, hands-free, cancellation, local transcription, insertion, settings creation, and startup from `dist`.
