#!/usr/bin/env python3
"""Report package-signing provisioning WITHOUT printing secret values.

Checks presence/format only: PACKAGE_ED25519_PRIVATE_KEY_PKCS8_B64
(present/absent), PACKAGE_ED25519_PUBLIC_KEY_HEX (64 hex chars =
32-byte Ed25519 public key), optional pinned-keys file (one 64-hex
key per line). Exit 0 if fully provisioned, 2 if not (fail-closed
state is expected until the owner provisions keys), 1 if malformed.
"""
import os, pathlib, re, sys
HEX64 = re.compile(r"^[0-9a-fA-F]{64}$")
def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    errors, missing = [], []
    if not os.environ.get("PACKAGE_ED25519_PRIVATE_KEY_PKCS8_B64"):
        missing.append("PACKAGE_ED25519_PRIVATE_KEY_PKCS8_B64 not set")
    pub = os.environ.get("PACKAGE_ED25519_PUBLIC_KEY_HEX", "")
    if not pub: missing.append("PACKAGE_ED25519_PUBLIC_KEY_HEX not set")
    elif not HEX64.match(pub): errors.append("PACKAGE_ED25519_PUBLIC_KEY_HEX is not 64 hex chars")
    if argv:
        for i, line in enumerate(pathlib.Path(argv[0]).read_text().splitlines(), 1):
            line = line.strip()
            if line and not line.startswith("#") and not HEX64.match(line):
                errors.append(f"{argv[0]}:{i}: pinned key is not 64 hex chars")
    for e in errors: print("ERROR:", e)
    for m in missing: print("MISSING:", m)
    if errors: return 1
    if missing:
        print("signing NOT provisioned (fail-closed until owner provisions keys)")
        return 2
    print("signing config present and well-formed (values not shown)")
    return 0
if __name__ == "__main__": sys.exit(main())
