"""Smoke test the native dashboard headlessly.

Uses the session display like a normal launch; the window only lives
for the smoke delay. Set GDK_BACKEND yourself to override.
"""

import runpy
import sys

g = runpy.run_path("gdrive")
mode = sys.argv[1] if len(sys.argv) > 1 else "settings"
runpy.run_path("dashboard.py")["dashboard"](g, smoke=mode)
print("Dashboard smoke test passed:", mode)