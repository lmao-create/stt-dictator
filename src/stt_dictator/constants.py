"""Shared constants."""

APP_NAME = "STT Dictator"
APP_ID = "STTDictator"
STARTUP_REGISTRY_NAME = "STTDictator"
SAMPLE_RATE = 16_000
CHANNELS = 1
SAMPLE_WIDTH = 2  # signed 16-bit PCM
CLEANUP_PROMPT = """Clean the following dictated transcript. Remove filler words such as um, uh, like, and repeated false starts. Fix punctuation, capitalization, and obvious transcription errors. Preserve the intended meaning and dictation style. Do not add commentary, explanations, quotation marks, or extra text. Return only the cleaned text."""
