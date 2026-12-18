#!/usr/bin/env python3
"""Check relative Markdown links/images in a repo resolve to files.
Usage: check_links.py [repo-root]. External URLs and #anchors skipped.
Exit 1 listing broken links. Stdlib only.

Canonical copy: GameVerse-Tools/tools/check_links.py; the
GameVerse-Docs copy is kept byte-identical. Edit here and re-sync."""
import pathlib, re, sys, urllib.parse
root = pathlib.Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else pathlib.Path(__file__).resolve().parent.parent
broken = []
for md in sorted(root.rglob("*.md")):
    if ".git" in md.parts: continue
    for target in re.findall(r"\[[^\]]*\]\(([^)]+)\)", md.read_text(encoding="utf-8", errors="ignore")):
        parts = target.strip().strip("<>").split("#")[0].split()
        t = parts[0] if parts else ""
        if not t or re.match(r"^[a-z][a-z0-9+.-]*:", t): continue
        if not (md.parent / urllib.parse.unquote(t)).exists():
            broken.append(f"{md.relative_to(root)} -> {target}")
print("\n".join(broken) if broken else "links OK")
sys.exit(1 if broken else 0)
