"""Run G11 provider-disabled browser checks with isolated individual identities."""

import os
import sys

from phase05_browser import main

if __name__ == "__main__":
    os.environ["IMS_E2E_SPEC"] = "e2e/ai-disabled.spec.ts"
    sys.exit(main())
