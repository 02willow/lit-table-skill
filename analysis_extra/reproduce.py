"""Recompute supplementary analyses from committed scores; never calls a model API."""
import importlib.metadata
import json
from pathlib import Path
import platform
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
OUT = HERE / "results"
OUT.mkdir(exist_ok=True)
LOGS = OUT / "reproduction_logs"
LOGS.mkdir(exist_ok=True)
scripts = [
    "g1_abstention.py", "g2_j2_length.py", "g2b_j2_weighting.py",
    "g2c_length_sensitivity.py", "g2d_length_coef_ci.py",
    "g3_prompt_overhead.py", "g4_selfcheck.py", "g4b_run_consistency.py",
    "g5_c1_ceiling.py", "verify_headline.py",
]
record = {"python": platform.python_version(), "packages": {}, "steps": [],
          "scope": "aggregate and supplementary recomputation; no original-output re-scoring"}
for name in ["numpy", "scipy", "pandas"]:
    try:
        record["packages"][name] = importlib.metadata.version(name)
    except importlib.metadata.PackageNotFoundError:
        record["packages"][name] = "missing"
for name in scripts:
    start = time.monotonic()
    result = subprocess.run([sys.executable, str(HERE / name)], cwd=ROOT,
                            text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    (LOGS / (name + ".log")).write_text(result.stdout, encoding="utf-8")
    record["steps"].append({"script": name, "exit_code": result.returncode,
                            "seconds": round(time.monotonic() - start, 2)})
    (OUT / "reproduction.json").write_text(json.dumps(record, indent=2), encoding="utf-8")
    print(f"{'PASS' if result.returncode == 0 else 'FAIL'} {name}", flush=True)
    if result.returncode:
        print(result.stdout[-5000:])
        raise SystemExit(result.returncode)
print("All supplementary analyses and checks completed.")
