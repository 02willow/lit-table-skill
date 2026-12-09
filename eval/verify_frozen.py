"""Recompute skill tree hashes (same algorithm as harness/run_condition.py:tree_hash) and compare with skill/FROZEN.md.
python eval/verify_frozen.py            -> exit 1 on any mismatch
python eval/verify_frozen.py --print    -> print current hashes"""
import hashlib, pathlib, re, sys
R = pathlib.Path(__file__).resolve().parents[1]
DIRS = {"v1": R / "skill/lit-table", "v2": R / "skill/v2/lit-table"}
def tree_hash(d):
    return hashlib.sha256(b"".join(f.relative_to(d).as_posix().encode() + f.read_bytes() for f in sorted(d.rglob("*"), key=lambda p: p.relative_to(d).as_posix())
                                   if f.is_file() and "__pycache__" not in str(f))).hexdigest()[:16]
if "--print" in sys.argv:
    for k, d in DIRS.items():
        if d.exists(): print(k, tree_hash(d), d.relative_to(R))
    sys.exit(0)
frozen = dict(re.findall(r"^(v\d)\s*\|\s*`?([0-9a-f]{16})`?", (R / "skill/FROZEN.md").read_text(encoding="utf-8"), re.M))
bad = 0
for k, h in frozen.items():
    cur = tree_hash(DIRS[k]); ok = cur == h; bad += not ok
    print(k, "frozen", h, "current", cur, "OK" if ok else "MISMATCH")
sys.exit(1 if bad or not frozen else 0)
