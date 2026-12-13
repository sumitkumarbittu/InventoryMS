"""Capture every implemented workspace from a labelled local demo fixture."""

import os
import sys
from pathlib import Path

from phase05_browser import main

if __name__ == "__main__":
    os.environ["IMS_E2E_SPEC"] = "e2e/final-visual.spec.ts"
    os.environ["VITE_IMS_DEMO_MODE"] = "1"
    os.environ.setdefault("IMS_VISUAL_DIR", str(Path(__file__).resolve().parents[2] /
                                                 ".ims-dek/local-review/G12-final-visual"))
    sys.exit(main())
