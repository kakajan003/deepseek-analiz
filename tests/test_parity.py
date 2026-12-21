"""Parity test: Python features == JS features on the same candles (tolerance 1e-9).
Runs on every workflow — if it breaks, data collection stops.
"""
import json
import random
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from features import compute_features  # noqa: E402


def make_fixture():
    random.seed(42)
    t0 = 1700000000000
    c5, c1h = [], []
    base = 50000.0
    for i in range(400):
        o = base * (1 + random.uniform(-0.005, 0.005))
        c = o * (1 + random.uniform(-0.01, 0.01))
        h = max(o, c) * (1 + random.uniform(0, 0.005))
        l = min(o, c) * (1 - random.uniform(0, 0.005))
        c5.append({"ts": t0 + i * 300000,
                   "o": round(o, 2), "h": round(h, 2),
                   "l": round(l, 2), "c": round(c, 2),
                   "v": round(random.uniform(1, 100), 2)})
        base = c
    base = 50000.0
    for i in range(100):
        o = base * (1 + random.uniform(-0.01, 0.01))
        c = o * (1 + random.uniform(-0.02, 0.02))
        h = max(o, c) * (1 + random.uniform(0, 0.01))
        l = min(o, c) * (1 - random.uniform(0, 0.01))
        c1h.append({"ts": t0 + i * 3600000,
                    "o": round(o, 2), "h": round(h, 2),
                    "l": round(l, 2), "c": round(c, 2),
                    "v": round(random.uniform(1, 100), 2)})
        base = c
    return {"5m": c5, "1h": c1h}


def test_parity():
    fixture = make_fixture()
    py = compute_features(fixture["5m"], fixture["1h"])
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
        json.dump(fixture, f)
        fx_path = f.name
    js_script = f"""
const fs = require('fs');
const {{ computeFeatures }} = require('{ROOT}/js/features.js');
const c = JSON.parse(fs.readFileSync('{fx_path}', 'utf8'));
console.log(JSON.stringify(computeFeatures(c['5m'], c['1h'])));
"""
    out = subprocess.run(["node", "-e", js_script],
                         capture_output=True, text=True, check=True)
    js = json.loads(out.stdout)

    diffs = []
    for k, pv in py.items():
        jv = js.get(k)
        if jv is None:
            diffs.append((k, pv, None, "missing in JS"))
            continue
        if abs(pv - jv) > 1e-9:
            diffs.append((k, pv, jv, abs(pv - jv)))

    if diffs:
        print("PARITY FAIL:")
        for d in diffs[:20]:
            print(f"  {d}")
        sys.exit(1)
    print(f"OK parity: {len(py)} features match within 1e-9")


if __name__ == "__main__":
    test_parity()
