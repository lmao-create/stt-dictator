"""Per-user Windows startup registration (no administrator rights required)."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from .constants import STARTUP_REGISTRY_NAME
from .errors import DictationError


def startup_command() -> str:
    if getattr(sys, "frozen", False):
        return subprocess.list2cmdline([str(Path(sys.executable).resolve()), "--minimized"])
    executable = Path(sys.executable)
    pythonw = executable.with_name("pythonw.exe")
    launcher = Path(__file__).resolve().parents[2] / "run.pyw"
    return subprocess.list2cmdline([str(pythonw if pythonw.exists() else executable), str(launcher), "--minimized"])


class StartupManager:
    KEY_PATH = r"Software\Microsoft\Windows\CurrentVersion\Run"

    @staticmethod
    def _winreg():
        try:
            import winreg
        except ImportError as exc:
            raise DictationError("Launch at startup is only supported on Windows.") from exc
        return winreg

    def is_enabled(self) -> bool:
        winreg = self._winreg()
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, self.KEY_PATH) as key:
                value, _ = winreg.QueryValueEx(key, STARTUP_REGISTRY_NAME)
                return value == startup_command()
        except FileNotFoundError:
            return False
        except OSError as exc:
            raise DictationError(f"Cannot read Windows startup settings: {exc}") from exc

    def set_enabled(self, enabled: bool) -> None:
        winreg = self._winreg()
        try:
            with winreg.CreateKey(winreg.HKEY_CURRENT_USER, self.KEY_PATH) as key:
                if enabled:
                    winreg.SetValueEx(key, STARTUP_REGISTRY_NAME, 0, winreg.REG_SZ, startup_command())
                else:
                    try:
                        winreg.DeleteValue(key, STARTUP_REGISTRY_NAME)
                    except FileNotFoundError:
                        pass
        except OSError as exc:
            raise DictationError(f"Cannot update Windows startup settings: {exc}") from exc
