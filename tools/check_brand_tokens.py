#!/usr/bin/env python3
"""Validate GameVerse-Docs branding tokens: JSON colors == CSS vars.
Usage: check_brand_tokens.py <GameVerse-Docs-root>. Stdlib only."""
import json, pathlib, sys
def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if not argv: print("usage: check_brand_tokens.py <docs-root>"); return 1
    root = pathlib.Path(argv[0])
    tokens = json.loads((root/"branding/design-tokens.json").read_text())
    css = (root/"branding/tokens.css").read_text()
    errors = [f"--gv-{k} != {v}" for k, v in tokens["color"].items()
              if f"--gv-{k}: {v};" not in css]
    print("\n".join(errors) if errors else f"brand tokens OK: {len(tokens['color'])} colors")
    return 1 if errors else 0
if __name__ == "__main__": sys.exit(main())
