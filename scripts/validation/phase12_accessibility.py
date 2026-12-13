"""Run WCAG and keyboard checks against a populated isolated real application."""

import os
import sys
from pathlib import Path

from phase05_browser import main

if __name__ == "__main__":
    os.environ["IMS_E2E_SPEC"] = "e2e/accessibility.spec.ts"
    os.environ["IMS_A11Y_RAW"] = str(Path(__file__).resolve().parents[2] /
                                      ".ims-dek/local-review/G12-accessibility-raw.json")
    sys.exit(main())
