#!/usr/bin/env python3
"""Wrapper for the monorepo scene->.gvpkg converter (NOT standalone).

The converter logic lives in Gameverse/packages/game-package/src/
native.ts and is driven by Gameverse/scripts/convert-gvpkg.mjs; it is
deliberately not vendored here (single source of truth). Set
GAMEVERSE_REPO to a Gameverse checkout; args pass through, e.g.:
  GAMEVERSE_REPO=~/workspace/Gameverse python3 tools/convert_gvpkg.py --all --out-dir /tmp/gvpkg
Offline/read-only w.r.t. game folders; publishing stays owner-approved.
"""
import os, pathlib, subprocess, sys
def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    repo = os.environ.get("GAMEVERSE_REPO")
    if not repo:
        print("GAMEVERSE_REPO not set: point it at a Gameverse checkout"); return 2
    script = pathlib.Path(repo).expanduser() / "scripts/convert-gvpkg.mjs"
    if not script.exists():
        print(f"converter not found: {script}"); return 2
    return subprocess.call(["node", str(script), *argv], cwd=str(script.parent.parent))
if __name__ == "__main__": sys.exit(main())
