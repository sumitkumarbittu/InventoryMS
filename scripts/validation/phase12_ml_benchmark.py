"""Measure checksum-verified single-series forecast inference and process resources."""

import hashlib
import json
import math
import platform
import resource
import shutil
import subprocess
import sys
import time

import numpy as np

from scripts.ml.phase07 import (
    HORIZON,
    LOCAL,
    ROOT,
    SOURCE,
    load_series,
    origin_index,
    recursive,
)
from scripts.ml.registry import load_selected_model


def summary(samples: list[float]) -> dict[str, float | int]:
    values = sorted(samples)
    return {"n": len(values), "p50_ms": round(values[math.ceil(.5 * len(values)) - 1], 3),
            "p95_ms": round(values[math.ceil(.95 * len(values)) - 1], 3),
            "max_ms": round(values[-1], 3)}


def main() -> None:
    free_before = shutil.disk_usage(ROOT).free
    started = time.perf_counter_ns()
    manifest, model = load_selected_model()
    model_load_ms = (time.perf_counter_ns() - started) / 1e6
    if manifest["selected_method"] != "xgboost":
        raise RuntimeError("Benchmark input must be reviewed for the new selected model")
    series = load_series()
    series_id = min(series)
    item = series[series_id]
    origin = "2015-08-04"
    stop = origin_index(item, origin)
    history = item["values"][:stop]
    start = item["dates"][stop]
    timings = []
    baseline = None
    for index in range(105):
        began = time.perf_counter_ns()
        prediction = recursive(model, history, start, 0, HORIZON)
        elapsed = (time.perf_counter_ns() - began) / 1e6
        if prediction.shape != (HORIZON,) or not np.all(np.isfinite(prediction)) or np.any(prediction < 0):
            raise RuntimeError("Invalid forecast output")
        if baseline is None:
            baseline = prediction
        elif not np.array_equal(baseline, prediction):
            raise RuntimeError("Inference was not reproducible")
        timings.append(elapsed)
    raw = (json.dumps({"inference_ms": timings}, separators=(",", ":")) + "\n").encode()
    output = ROOT / ".ims-dek/local-review/G12-ml-benchmark-raw.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(raw)
    files = [SOURCE, LOCAL / "selected-model.joblib"]
    print(json.dumps({"environment": "local_m2", "host": platform.platform(),
                      "commit": subprocess.check_output(["git", "rev-parse", "HEAD"],
                                                        cwd=ROOT, text=True).strip(),
                      "python": sys.version.split()[0], "series_id": series_id,
                      "origin": origin, "horizon_days": HORIZON,
                      "selected_method": manifest["selected_method"],
                      "model_sha256": manifest["model_sha256"],
                      "model_load_cold_ms": round(model_load_ms, 3),
                      "inference_cold_ms": round(timings[0], 3),
                      "inference_warm": summary(timings[5:]),
                      "peak_process_rss_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                      "artifact_bytes": {str(path.relative_to(ROOT)): path.stat().st_size for path in files},
                      "free_disk_before_bytes": free_before,
                      "free_disk_after_bytes": shutil.disk_usage(ROOT).free,
                      "raw_samples_sha256": hashlib.sha256(raw).hexdigest()}, indent=2))


if __name__ == "__main__":
    main()
