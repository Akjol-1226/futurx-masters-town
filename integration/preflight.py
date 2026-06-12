"""
Preflight check — run before launching the town to catch the common setup
pitfalls (wrong python/openai version, unfilled keys, missing personas,
unreachable master API). Prints a checklist; exits 0 only if nothing is broken.

Run:  python3 integration/preflight.py
"""
import os
import sys
import importlib.util

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
ENGINE = os.path.join(ROOT, "generative_agents")
BACKEND = os.path.join(ENGINE, "reverie", "backend_server")
STORAGE = os.path.join(ENGINE, "environment", "frontend_server", "storage")

OK, WARN, BAD = "✅", "⚠️ ", "❌"
problems = 0      # hard failures (block run)
warnings = 0


def line(sym, msg):
    print(f"  {sym} {msg}")


def fail(msg):
    global problems
    problems += 1
    line(BAD, msg)


def warn(msg):
    global warnings
    warnings += 1
    line(WARN, msg)


print("== 1. Python / deps ==")
if sys.version_info[:2] == (3, 9):
    line(OK, f"python {sys.version.split()[0]}")
else:
    warn(f"python {sys.version.split()[0]} — Stanford tested on 3.9.12; other versions may break")

spec = importlib.util.find_spec("openai")
if spec is None:
    fail("openai not installed — pip install 'openai==0.28.1'")
else:
    try:
        import openai
        ver = getattr(openai, "__version__", "?")
        if ver.startswith("0.28"):
            line(OK, f"openai {ver}")
        else:
            fail(f"openai {ver} — MUST be 0.28.x (new API is incompatible: ChatCompletion removed)")
    except Exception as e:
        warn(f"openai import issue: {e}")

print("== 2. Engine ==")
if os.path.isdir(BACKEND):
    line(OK, "engine present")
else:
    fail("engine missing — run integration/setup.sh")

print("== 3. Config (utils.py) ==")
utils_path = os.path.join(BACKEND, "utils.py")
cfg = {}
if not os.path.exists(utils_path):
    fail("utils.py missing — run integration/setup.sh, then fill keys")
else:
    sys.path.insert(0, BACKEND)
    try:
        import utils as _u  # noqa
        cfg = {k: getattr(_u, k, None) for k in
               ("openai_api_key", "openmind_enabled", "openmind_api_key",
                "openmind_base_url", "persona_host_map")}
        if not cfg["openai_api_key"] or "<" in str(cfg["openai_api_key"]):
            fail("openai_api_key not filled — engine cannot run (pathfinding/embeddings need it)")
        else:
            line(OK, "openai_api_key filled")
    except Exception as e:
        fail(f"utils.py import failed: {e}")

print("== 4. Adapter + economy importable ==")
for mod in ("openmind_adapter", "town_economy"):
    if importlib.util.find_spec(mod) is not None:
        line(OK, f"{mod} importable")
    else:
        fail(f"{mod} missing in backend — run integration/setup.sh")

print("== 5. Master personas ==")
sim = os.path.join(STORAGE, "base_the_ville_masters", "personas")
expected = ["Isabella Rodriguez", "Klaus Mueller", "Maria Lopez"]
if not os.path.isdir(sim):
    fail("base_the_ville_masters not installed — run integration/setup.sh")
else:
    for name in expected:
        sj = os.path.join(sim, name, "bootstrap_memory", "scratch.json")
        if os.path.exists(sj):
            line(OK, f"persona {name}")
        else:
            fail(f"persona {name} scratch.json missing")

print("== 6. OpenMind masters ==")
if not cfg.get("openmind_enabled"):
    warn("openmind_enabled=False — town will run on pure GPT (masters dormant). "
         "Fine for a first smoke test; flip True to see real masters.")
else:
    hmap = cfg.get("persona_host_map") or {}
    unfilled = [n for n, h in hmap.items() if not h or "<" in str(h)]
    if unfilled:
        fail(f"persona_host_map host ids not filled: {unfilled}")
    else:
        line(OK, f"{len(hmap)} host ids filled")
    if not cfg.get("openmind_api_key") or "<" in str(cfg.get("openmind_api_key")):
        fail("openmind_api_key not filled")
    else:
        # optional reachability ping
        try:
            import requests
            base = (cfg.get("openmind_base_url") or "").rstrip("/")
            r = requests.get(base, timeout=5)
            line(OK, f"master API host reachable ({base}, http {r.status_code})")
        except Exception as e:
            warn(f"master API host not reachable from here: {e}")

print()
if problems:
    print(f"{BAD} NOT READY — {problems} blocker(s), {warnings} warning(s). Fix blockers above.")
    sys.exit(1)
elif warnings:
    print(f"{WARN}READY with {warnings} warning(s). You can launch (see RUNBOOK.md).")
    sys.exit(0)
else:
    print(f"{OK} ALL GREEN — launch away (see RUNBOOK.md).")
    sys.exit(0)
