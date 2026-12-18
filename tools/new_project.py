#!/usr/bin/env python3
"""Scaffold a new GameVerse game project from templates/.

  new_project.py <dest-dir> [--template cpp-game|minimal] [--id my-game]
                             [--title "My Game"] [--max-players 20]

Copies the template, then stamps id/title/maxPlayers into manifest.json.
Refuses to write into a non-empty directory.

Canonical copy: GameVerse-Tools/tools/new_project.py; the
GameVerse-SDK copy (and templates/) is kept byte-identical so the
SDK is self-contained. Edit here and re-sync.
"""
import argparse
import json
import pathlib
import shutil
import sys

root = pathlib.Path(__file__).resolve().parent.parent


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="new_project", description=__doc__)
    ap.add_argument("dest")
    ap.add_argument("--template", default="cpp-game",
                    choices=["cpp-game", "minimal"])
    ap.add_argument("--id", dest="game_id")
    ap.add_argument("--title")
    ap.add_argument("--max-players", type=int)
    args = ap.parse_args(argv)

    dest = pathlib.Path(args.dest)
    if dest.exists() and any(dest.iterdir()):
        print(f"error: {dest} exists and is not empty", file=sys.stderr)
        return 1
    if args.max_players is not None and not 1 <= args.max_players <= 50:
        print("error: --max-players must be 1-50 (developer-chosen)",
              file=sys.stderr)
        return 1
    shutil.copytree(root / "templates" / args.template, dest,
                    dirs_exist_ok=True)
    manifest_path = dest / "manifest.json"
    manifest = json.loads(manifest_path.read_text())
    manifest["id"] = args.game_id or dest.name
    if args.title:
        manifest["title"] = args.title
    if args.max_players is not None:
        manifest["maxPlayers"] = args.max_players
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")
    print(f"created {dest} from templates/{args.template} "
          f"(id={manifest['id']}, maxPlayers={manifest['maxPlayers']})")
    print(f"next: python3 tools/gvpack.py build {dest}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
