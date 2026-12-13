"""Run Phase 09 predictive browser checks with isolated reader and writer identities."""

import os
import sys

from phase05_browser import main

if __name__ == "__main__":
    os.environ["IMS_E2E_SPEC"] = "e2e/predictive.spec.ts"
    sys.exit(main())
