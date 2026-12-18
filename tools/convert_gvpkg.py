#!/usr/bin/env python3
"""Standalone scene-package -> .gvpkg (format v2) converter.

No monorepo/Gameverse checkout needed: conversion uses the local
`gvpack.py` builder in this directory (canonical copy; GameVerse-SDK
keeps a byte-identical copy). Python 3 stdlib only.

  convert_gvpkg.py --game <dir> [--out file.gvpkg]
  convert_gvpkg.py --all <dir> [<dir> ...] [--out-dir dir]
  convert_gvpkg.py --all --games-root <dir> [--out-dir dir]
      (converts every immediate subdir of <dir> that has manifest.json)
  convert_gvpkg.py --verify <file.gvpkg>
  convert_gvpkg.py --inspect <file.gvpkg>

A game dir contains manifest.json + entry scene (+ assets); all package
files in the dir are included (logic sources declared, never embedded).
Every converted package is round-trip verified before success is
reported. Offline/read-only w.r.t. game folders; publishing stays a
separate, owner-approved step. Exit 2 = usage, 1 = conversion/verify
failure.
"""
import argparse
import hashlib
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import gvpack  # noqa: E402  (local canonical builder)


def convert(game_dir: pathlib.Path, out: pathlib.Path) -> int:
    try:
        data, manifest, warnings = gvpack.build_package(game_dir)
    except gvpack.PackageError as e:
        print(f"{game_dir}: FAILED: {e}", file=sys.stderr)
        return 1
    # Round-trip: a converter that cannot read its own output must fail
    # here, not on a player's phone.
    report = gvpack.parse_package(data)
    if not report["ok"]:
        print(f"{game_dir}: round-trip FAILED: {report['errors']}",
              file=sys.stderr)
        return 1
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(data)
    assets = ",".join(f"{a['path']}:{a['size']}" for a in report["assets"])
    print(f"{out}: {manifest['gameId']} v{manifest['version']} "
          f"{len(data)} bytes sha256={hashlib.sha256(data).hexdigest()} "
          f"assets=[{assets}]")
    for w in warnings:
        print(f"  warning: {w}")
    return 0


def verify(path: pathlib.Path, inspect: bool) -> int:
    if not path.is_file():
        print(f"{path}: not found", file=sys.stderr)
        return 1
    data = path.read_bytes()
    if not data.startswith(gvpack.MAGIC):
        print(f"{path}: not a native v2 .gvpkg (v1 JSON container or other)",
              file=sys.stderr)
        return 1
    report = gvpack.parse_package(data)
    manifest = report.get("manifest") or {}
    print(f"{path}: ok={report['ok']} game={manifest.get('gameId')} "
          f"version={manifest.get('version')} "
          f"assets={len(report.get('assets') or [])}")
    for e in report.get("errors") or []:
        print(f"  error {e}", file=sys.stderr)
    for w in report.get("warnings") or []:
        print(f"  warning {w}")
    if inspect and manifest:
        shown = {k: ("<omitted>" if k == "legacy" else v)
                 for k, v in manifest.items()}
        print(json.dumps({"manifest": shown,
                          "declarations": report.get("declarations"),
                          "assets": report.get("assets")},
                         indent=2, sort_keys=True))
    return 0 if report["ok"] else 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="convert_gvpkg", description=__doc__)
    ap.add_argument("--game", metavar="DIR", help="convert one game dir")
    ap.add_argument("--out", metavar="FILE", help="output file (--game)")
    ap.add_argument("--all", action="store_true",
                    help="convert several game dirs (positional or "
                         "--games-root)")
    ap.add_argument("--games-root", metavar="DIR",
                    help="convert every subdir of DIR with manifest.json")
    ap.add_argument("--out-dir", metavar="DIR", default="/tmp/gvpkg")
    ap.add_argument("--verify", metavar="FILE")
    ap.add_argument("--inspect", metavar="FILE")
    ap.add_argument("dirs", nargs="*", help="game dirs for --all")
    args = ap.parse_args(argv)

    if args.verify:
        return verify(pathlib.Path(args.verify), inspect=False)
    if args.inspect:
        return verify(pathlib.Path(args.inspect), inspect=True)
    if args.game:
        game = pathlib.Path(args.game)
        if args.out:
            out = pathlib.Path(args.out)
        else:
            try:
                legacy = json.loads((game / "manifest.json").read_text())
            except Exception as e:  # noqa: BLE001 - reported, exit 1
                print(f"{game}: cannot read manifest.json: {e}",
                      file=sys.stderr)
                return 1
            game_id = legacy.get("id") or legacy.get("gameId") or game.name
            out = pathlib.Path(f"{game_id}-{legacy.get('version', '1.0.0')}"
                               ".gvpkg")
        return convert(game, out)
    if args.all:
        dirs = [pathlib.Path(d) for d in args.dirs]
        if args.games_root:
            root = pathlib.Path(args.games_root)
            dirs += sorted(d for d in root.iterdir()
                           if d.is_dir() and (d / "manifest.json").is_file())
        if not dirs:
            ap.error("--all needs game dirs or --games-root <dir> "
                     "(no game names are hardcoded in Tools)")
        rc = 0
        for game in dirs:
            try:
                legacy = json.loads((game / "manifest.json").read_text())
                name = (f"{legacy.get('id') or legacy.get('gameId') or game.name}"
                        f"-{legacy.get('version', '1.0.0')}.gvpkg")
            except Exception as e:  # noqa: BLE001
                print(f"{game}: cannot read manifest.json: {e}",
                      file=sys.stderr)
                rc = 1
                continue
            rc |= convert(game, pathlib.Path(args.out_dir) / name)
        return rc
    ap.error("usage: --game <dir> [--out f] | --all <dir>... [--out-dir d] "
             "| --verify f | --inspect f")
    return 2


if __name__ == "__main__":
    sys.exit(main())
