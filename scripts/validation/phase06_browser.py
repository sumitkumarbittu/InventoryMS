"""Run the real dataset workspace browser check with isolated user identities."""

import os
import sys

from phase05_browser import main

if __name__ == "__main__":
    os.environ["IMS_E2E_SPEC"] = "e2e/datasets.spec.ts"
    sys.exit(main())
