"""Source-tree launcher for a console-free tray process."""

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from stt_dictator.app import main

raise SystemExit(main())
