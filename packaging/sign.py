"""Sign local builds with a dedicated Secret Service key. Never export it."""

import base64, resource, subprocess as sp, sys
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
attrs = ["application", "gdrive-release", "purpose", "development-signing-v1"]
pub = Path("release.pub")


def lookup():
    return sp.run(["secret-tool", "lookup", *attrs], stdout=sp.PIPE)


if sys.argv[1:] == ["init"]:
    if pub.exists() or lookup().returncode == 0:
        raise SystemExit("Existing signing identity. Refusing to replace.")
    key = Ed25519PrivateKey.generate()
    encoded = base64.b64encode(key.private_bytes_raw())
    sp.run(
        ["secret-tool", "store", "--label=Drive local release signing", *attrs],
        input=encoded,
        check=True,
    )
    if lookup().stdout.strip() != encoded:
        raise SystemExit("Signing key readback failed")
    pub.write_text(key.public_key().public_bytes_raw().hex() + "\n")
else:
    secret = lookup()
    secret.check_returncode()
    key = Ed25519PrivateKey.from_private_bytes(
        base64.b64decode(secret.stdout.strip(), validate=True)
    )
    if key.public_key().public_bytes_raw().hex() != pub.read_text().strip():
        raise SystemExit("Signing identity mismatch")
    data = Path("SHA256SUMS").read_bytes()
    sig = key.sign(data)
    key.public_key().verify(sig, data)
    Path("SHA256SUMS.sig").write_bytes(sig)
