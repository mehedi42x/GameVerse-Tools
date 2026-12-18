# Changelog

Per-module entries; tag `<module>/v<version>` (see docs/VERSIONING.md).

## Unreleased
- convert-gvpkg is now standalone (local gvpack builder, no
  monorepo/GAMEVERSE_REPO delegation); gvpack no longer rejects scene
  runtime capabilities (entities/physics/hud/...) as SDK capabilities.
  Canonical copies of gvpack/check_modules/check_links/new_project
  live here; SDK/Docs copies are byte-identical. Added proprietary
  LICENSE. README cutover status corrected (split repos are source).

## v0.1.0 — 2026-12-17 (initial extraction)
- gvpack/v0.1.0 — `.gvpkg` v2 builder/verifier/inspector from SDK.
- new-project/v0.1.0 — project scaffolder + cpp-game/minimal templates.
- check-modules/v0.1.0 — generalized modules.json validator (any repo).
- check-links/v0.1.0 — relative Markdown link checker.
- build-shaders/v0.1.0 — SPIR-V assembler from Engine, `--out` added.
- check-signing-config/v0.1.0 — provisioning/format check, no values.
- check-brand-tokens/v0.1.0 — branding token JSON/CSS consistency.
- convert-gvpkg/v0.1.0 — delegating wrapper; converter stays monorepo.
- Tests: gvpack round-trip/tamper/validation/templates (from SDK) +
  checkers/shaders/signing/brand/wrapper tests.
