"""Run retained G12 browser, accessibility, performance and visual checks."""

import os
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

from phase05_browser import main

if __name__ == "__main__":
    root = Path(__file__).resolve().parents[2]
    output = os.environ.get("IMS_JUNIT_PATH")
    reports: list[Path] = []
    failed = False
    with tempfile.TemporaryDirectory(prefix="ims-g12-browser-") as directory:
        for index, (spec, extra) in enumerate((
            ("e2e/insights.spec.ts", {}),
            ("e2e/accessibility.spec.ts", {"IMS_A11Y_RAW": str(root / ".ims-dek/local-review/G12-accessibility-raw.json")}),
            ("e2e/performance.spec.ts", {"IMS_PERF_BUILD": "1", "IMS_PERF_RAW": str(root / ".ims-dek/local-review/G12-browser-benchmark-raw.json")}),
            ("e2e/final-visual.spec.ts", {"VITE_IMS_DEMO_MODE": "1", "IMS_VISUAL_DIR": str(root / ".ims-dek/local-review/G12-final-visual")}),
        )):
            os.environ["IMS_E2E_SPEC"] = spec
            os.environ.pop("IMS_PERF_BUILD", None)
            os.environ.pop("VITE_IMS_DEMO_MODE", None)
            os.environ.update(extra)
            if output:
                report = Path(directory) / f"{index}.xml"
                os.environ["IMS_JUNIT_PATH"] = str(report)
                reports.append(report)
            failed = main() != 0 or failed
        if output:
            suites = ET.Element("testsuites")
            for report in reports:
                if not report.exists():
                    failed = True
                    continue
                parsed = ET.parse(report).getroot()
                for suite in parsed.iter("testsuite"):
                    suites.append(suite)
            if not list(suites):
                failed = True
            Path(output).parent.mkdir(parents=True, exist_ok=True)
            ET.ElementTree(suites).write(output, encoding="utf-8", xml_declaration=True)
    sys.exit(1 if failed else 0)
