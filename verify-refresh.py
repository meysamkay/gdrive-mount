"""Read-only check using a deliberately expired in-memory test token."""

import json
import runpy

g = runpy.run_path("gdrive")
if (g["drives"] / "primary").is_mount() or not (g["drives"] / "test").is_mount():
    raise SystemExit("Check account isolation first")
cfg = g["credentials"]("test")
token = json.loads(cfg["token"])
token["expiry"] = "2000-01-01T00:00:00Z"
token["access_token"] = "expired-for-test"
cfg["token"] = json.dumps(token)
result = g["backend"](
    cfg, ["about", "cloud:", "--json"], capture_output=True, timeout=45
)
if result.returncode or not json.loads(result.stdout):
    raise SystemExit("Refresh failed. Check network and test authorization.")
print("Test profile renewed an expired access token and read Drive quota.")
