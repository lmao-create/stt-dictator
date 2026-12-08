"""Source-tree launcher with a diagnostic console."""

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from stt_dictator.__main__ import main

if __name__ == "__main__":
    raise SystemExit(main())
