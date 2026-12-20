"""Check that the committed models still match what the scripts build.

Run after `python tools/build_all.py --no-preview`: every models/*/*.bbmodel and lite/models/*/*.bbmodel
in the working tree
is compared with the version committed at HEAD (or the git revision given as the argument).
Numbers may differ by up to 0.002 units and texture pixels by 1 step, so different numpy /
Pillow / zlib versions don't cause false alarms; anything bigger is reported.
"""
import base64
import glob
import io
import json
import os
import subprocess
import sys

import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def pixels(src):
    return np.asarray(Image.open(io.BytesIO(base64.b64decode(src.split(",", 1)[1]))).convert("RGBA"), int)


def diff(a, b, path, out):
    if len(out) >= 10:
        return
    if isinstance(a, dict) and isinstance(b, dict):
        if set(a) != set(b):
            out.append(f"{path}: keys differ {sorted(set(a) ^ set(b))}")
            return
        for k in a:
            if k == "source" and isinstance(a[k], str) and a[k].startswith("data:image"):
                pa, pb = pixels(a[k]), pixels(b[k])
                if pa.shape != pb.shape or np.abs(pa - pb).max() > 1:
                    out.append(f"{path}.source: texture pixels differ")
            else:
                diff(a[k], b[k], f"{path}.{k}", out)
    elif isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            out.append(f"{path}: length {len(a)} != {len(b)}")
            return
        for i, (x, y) in enumerate(zip(a, b)):
            diff(x, y, f"{path}[{i}]", out)
    elif isinstance(a, (int, float)) and isinstance(b, (int, float)) and not isinstance(a, bool):
        if abs(a - b) > 0.002:
            out.append(f"{path}: {a} != {b}")
    elif a != b:
        out.append(f"{path}: {a!r} != {b!r}")


def main(rev="HEAD"):
    bad = 0
    files = (sorted(glob.glob(os.path.join(ROOT, "models", "*", "*.bbmodel")))
             + sorted(glob.glob(os.path.join(ROOT, "lite", "models", "*", "*.bbmodel"))))
    for f in files:
        rel = os.path.relpath(f, ROOT)
        try:
            old = subprocess.run(["git", "show", f"{rev}:{rel}"], cwd=ROOT, check=True,
                                 capture_output=True).stdout
        except subprocess.CalledProcessError:
            print(f"NEW  {rel} (not in {rev})")
            continue
        out = []
        diff(json.loads(old), json.load(open(f)), rel, out)
        print(("ok   " if not out else "DIFF ") + rel)
        for line in out:
            print("   !! " + line)
        bad += bool(out)
    print(f"\n{len(files)} files, {bad} differ from {rev}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:2]))
