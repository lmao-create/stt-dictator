"""Application-specific exceptions with messages safe to show to users."""


class DictationError(Exception):
    """Base class for expected, user-facing failures."""


class ConfigError(DictationError):
    """The settings file is missing or invalid."""


class AudioError(DictationError):
    """Microphone enumeration or capture failed."""


class TranscriptionError(DictationError):
    """Speech recognition failed."""


class LLMError(DictationError):
    """Transcript cleanup failed."""


class ClipboardError(DictationError):
    """Clipboard or keyboard input insertion failed."""


class OperationCancelled(DictationError):
    """The user cancelled the current dictation operation."""
