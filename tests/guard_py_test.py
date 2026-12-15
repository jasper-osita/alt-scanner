"""The Mac guard's rule math (guard_rules.py) against the same cases as core (tests/guard_cases.json, also run by tests/guard_test.mjs).
Run: python3 tests/guard_py_test.py   Prints "ok <name>" / "FAIL <name>: why"; exits 1 on any FAIL."""
import json, math, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE))
NOT_PORTED = {"guardBestDay", "guardShort"}          # the Mac doesn't gate orders: best day and short trades stay in The Finder
fails = 0
def ok(n): print("ok " + n)
def bad(n, why):
    global fails; fails += 1; print("FAIL %s: %s" % (n, why))

MISSING = object()
def near(x, y, p=""):
    """The Node runner's rule: numbers within 1e-6, objects compared only on the keys the case names, everything else exact."""
    if isinstance(y, (int, float)) and not isinstance(y, bool):
        if not (isinstance(x, (int, float)) and not isinstance(x, bool)) or math.isnan(x) or abs(x - y) > 1e-6: raise AssertionError("%s %r != %r" % (p, x, y))
        return
    if y is None or not isinstance(y, (dict, list)):
        if x is MISSING or x != y or type(x) is not type(y) and not (y is None and x is None): raise AssertionError("%s %r != %r" % (p, x, y))
        return
    if isinstance(y, list):
        if not isinstance(x, list) or len(x) != len(y): raise AssertionError("%s %r != %r" % (p, x, y))
        for i, v in enumerate(y): near(x[i], v, "%s[%d]" % (p, i))
        return
    if not isinstance(x, dict): raise AssertionError("%s %r != %r" % (p, x, y))
    for k, v in y.items(): near(x.get(k, MISSING), v, "%s.%s" % (p, k))

cases = json.load(open(os.path.join(HERE, "guard_cases.json")))
try:
    import guard_rules as R
except Exception as e:
    bad("import guard_rules", e); sys.exit(1)

missing = sorted({c["fn"] for c in cases if c["fn"] not in NOT_PORTED and not callable(getattr(R, c["fn"], None))})
if missing: bad("PY_COVERS_ALL", "not ported: " + ", ".join(missing))
else: ok("PY_COVERS_ALL")

for c in cases:
    if c["fn"] in NOT_PORTED: continue
    f = getattr(R, c["fn"], None)
    if not callable(f): continue
    try: near(f(*json.loads(json.dumps(c["args"]))), c["want"], c["fn"]); ok(c["name"])
    except Exception as e: bad(c["name"], e)

sys.exit(1 if fails else 0)
