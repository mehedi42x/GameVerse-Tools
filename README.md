# GameVerse Tools

Standalone developer/platform tools for GameVerse, extracted 2026-12-17
from `Gameverse`, `GameVerse-SDK`, and `GameVerse-Engine` (provenance:
`PROVENANCE.md`). Python 3 stdlib only — no installs. Cutover is done:
this split repo is the tools source (see banner above).


> **Source of truth (cutover done):** the split `GameVerse-*` repos are
> the source for their areas; deploy sources were repointed to them
> (verified 2026-12-17). The main `Gameverse` repo holds only
> docs/games/packages/scripts (pre-split tree at tag `monorepo-final`)
> and is not the live runtime or shipping source. Local edits in this
> checkout are not uploaded or deployed until the owner approves a
> publish; production deployment always needs that explicit approval.

## Modules (each versioned separately, SemVer + `<module>/v<version>`)

| Module | Path | What it does |
|---|---|---|
| gvpack | `tools/gvpack.py` | Build/verify/inspect `.gvpkg` v2 packages (deterministic) |
| new-project | `tools/new_project.py` + `templates/` | Scaffold `cpp-game` / `minimal` game projects |
| check-modules | `tools/check_modules.py` | Validate any GameVerse repo's `modules.json` contract |
| check-links | `tools/check_links.py` | Broken relative Markdown link checker |
| build-shaders | `tools/build_shaders.py` + `shaders/` | Assemble MVP GLSL to SPIR-V `shaders.hpp` (`--out`) |
| check-signing-config | `tools/check_signing_config.py` | Signing provisioning check, never prints secret values |
| check-brand-tokens | `tools/check_brand_tokens.py` | Docs branding JSON tokens == CSS variables |
| convert-gvpkg | `tools/convert_gvpkg.py` | Standalone scene-package → `.gvpkg` v2 converter (`--game`/`--all`/`--verify`/`--inspect`), built on the local `gvpack` builder |

Game-specific check/generate scripts (FarmVerse/Parkour/Egg-Heist,
character builders) stay with the game packages / Infrastructure:
they encode game content, which tools must not know. Profiler/debugger are future modules
(roadmap §3/§4), not claimed here.

## Quick start

```sh
python3 tools/new_project.py ~/my-game --title "My Game" --max-players 20
python3 tools/gvpack.py build ~/my-game --out my-game.gvpkg
python3 tools/gvpack.py verify my-game.gvpkg
python3 tools/check_modules.py            # this repo (or pass a repo path)
python3 tools/check_signing_config.py     # exit 2 = not provisioned yet
```

## Test

```sh
python3 -m unittest discover -s tests -v
```

Proprietary: see `LICENSE` (all rights reserved; changing the terms
is the owner's decision).
