"""Run browser timing against a production build and isolated populated database."""

import os
import sys
from pathlib import Path

from phase05_browser import main

if __name__ == "__main__":
    os.environ["IMS_E2E_SPEC"] = "e2e/performance.spec.ts"
    os.environ["IMS_PERF_BUILD"] = "1"
    os.environ["IMS_PERF_RAW"] = str(Path(__file__).resolve().parents[2] /
                                      ".ims-dek/local-review/G12-browser-benchmark-raw.json")
    sys.exit(main())
