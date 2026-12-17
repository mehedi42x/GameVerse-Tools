# GameVerse Tools

Standalone developer/platform tools for GameVerse, extracted 2026-12-17
from `Gameverse`, `GameVerse-SDK`, and `GameVerse-Engine` (provenance:
`PROVENANCE.md`). Python 3 stdlib only — no installs. Local repo
contents only — not published/uploaded yet.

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
| convert-gvpkg | `tools/convert_gvpkg.py` | Wrapper delegating to the monorepo converter (`GAMEVERSE_REPO`) — not standalone, by design |

Game-specific check/generate scripts (FarmVerse/Parkour/Egg-Heist,
character builders) stay in the monorepo: they encode game content,
which tools must not know. Profiler/debugger are future modules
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

No license file yet: distribution terms are the owner's decision.
