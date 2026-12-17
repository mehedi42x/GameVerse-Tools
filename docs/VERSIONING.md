# Versioning — every module separate

Same contract as GameVerse-Engine / GameVerse-SDK / GameVerse-Docs:
each tool module has its **own SemVer** in `modules.json` and its **own
git tag** `<module>/v<version>`; whole-repo release tag
`v<toolsVersion>`. Breaking CLI/format change = major, new
tool/capability = minor, fix = patch. Modules may only depend on
modules in `modules.json`; cycles forbidden. Bump: edit `modules.json`,
add a `CHANGELOG.md` entry under the module, run
`python3 tools/check_modules.py` + the test suite, tag after merge.
`gvpack` format changes additionally follow the package-format rules in
GameVerse-Docs `docs/developer/PACKAGE_FORMAT.md`.
