"""Phase 1: confirm Python, packages and required settings. Prints a verdict per check."""
import _boot  # noqa: F401
import importlib, sys

ok = True
def line(label, good, note=""):
    global ok
    ok &= good
    print(f"{'PASS' if good else 'FAIL'}  {label}  {note}")

line("Python 3.11+", sys.version_info >= (3, 11), sys.version.split()[0])
for mod in ("streamlit", "psycopg", "pypdf", "google.cloud.aiplatform", "dotenv", "pandas"):
    try:
        importlib.import_module(mod); line(f"import {mod}", True)
    except Exception as e:
        line(f"import {mod}", False, f"-> pip install -r requirements.txt ({e})")

from nexora_rag import config
try:
    s = config.load(); s.require_cloud(); line("cloud settings present", True, f"project={s.project} region={s.region}")
except config.ConfigError as e:
    line("cloud settings present", False, str(e))
print("\nEMBED_DIM is set in Phase 2." if not config.load().embed_dim else f"\nEMBED_DIM = {config.load().embed_dim}")
sys.exit(0 if ok else 1)
