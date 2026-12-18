#!/usr/bin/env python3
"""GameVerse package builder / verifier (.gvpkg formatVersion 2).

Standalone, stdlib-only reimplementation of the package format specified in
docs/PACKAGE_FORMAT.md (byte-compatible with the GameVerse platform builder:
same header, section table, stable-sorted JSON, SHA-256 trailer; identical
inputs produce byte-identical output, no timestamps anywhere).

Canonical copy: GameVerse-Tools/tools/gvpack.py. GameVerse-SDK keeps a
byte-identical copy so the SDK is self-contained; edit the canonical
copy and re-sync, never edit one copy alone.

Usage:
  gvpack.py build <project-dir> [--out file.gvpkg]
  gvpack.py verify <file.gvpkg>
  gvpack.py inspect <file.gvpkg>

A project dir contains manifest.json + scene.json (+ assets). Developer
logic sources (.cpp/.hpp/.h) are declared in the manifest, never embedded:
native code does not ship inside a downloadable package.
"""
import argparse
import hashlib
import json
import re
import struct
import sys
from pathlib import Path

MAGIC = b"GVPKG\0\0\0"
TRAILER_MAGIC = b"GVPKGEND"
FORMAT_VERSION = 2
HEADER_SIZE = 64
SECTION_ENTRY_SIZE = 56
TRAILER_SIZE = 40
MAX_SECTIONS = 16
MAX_CONTAINER_BYTES = 128 * 1024 * 1024
MAX_MANIFEST_BYTES = 1024 * 1024

# Package limits (platform defaults).
MAX_FILES = 500
MAX_TOTAL_BYTES = 100 * 1024 * 1024
MAX_SINGLE_FILE_BYTES = 25 * 1024 * 1024
MAX_PLAYERS_PER_ROOM = 50  # developer-chosen lobby size ceiling

ALLOWED_EXTENSIONS = {
    "json", "js", "png", "jpg", "jpeg", "webp",
    "glb", "gltf", "mp3", "ogg", "wav", "txt", "md",
}
LOGIC_EXTENSIONS = {"cpp", "cc", "cxx", "hpp", "h", "hxx"}
PROTECTED_PATH_PARTS = (
    "character/", "characters/", "engine/", "protected/",
    "boy.glb", "girl.glb", "character-controller", "animation-library",
)
# Capability names a package may declare (SDK ABI v1, gv/sdk.hpp).
CAPABILITIES = (
    "message", "score", "health", "teleport", "query-player", "sound",
    "objects", "npc", "quest", "inventory", "shop", "farming", "ui",
    "multiplayer", "save", "economy",
)
KIND_BY_EXT = {
    "json": ("scene", "application/json"),
    "png": ("texture", "image/png"), "jpg": ("texture", "image/jpeg"),
    "jpeg": ("texture", "image/jpeg"), "webp": ("texture", "image/webp"),
    "glb": ("model", "model/gltf-binary"),
    "gltf": ("model", "model/gltf+json"),
    "mp3": ("audio", "audio/mpeg"), "ogg": ("audio", "audio/ogg"),
    "wav": ("audio", "audio/wav"), "js": ("script", "text/javascript"),
    "txt": ("data", "text/plain"), "md": ("data", "text/markdown"),
}
SECTION = {"manifest": 1, "declarations": 2, "index": 3, "assets": 4,
           "signature": 5}
VERSION_RE = re.compile(r"^(\d+)\.(\d+)\.(\d+)(?:-([0-9A-Za-z.-]+))?$")
SKIP_DIRS = {".git", "build", "__pycache__", "node_modules"}


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def stable_json(value) -> bytes:
    """Stable-sorted compact JSON, identical to the platform builder."""
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False).encode("utf-8")


def is_valid_version(v) -> bool:
    return isinstance(v, str) and VERSION_RE.match(v.strip()) is not None


def path_problem(path: str):
    """None if the package-relative path is allowed, else the reason."""
    if not path:
        return "path is empty"
    if len(path) > 256:
        return "path is over 256 characters"
    if "\0" in path:
        return "path contains a null byte"
    if "\\" in path:
        return "path must use forward slashes"
    if path.startswith("/") or re.match(r"^[A-Za-z]:", path):
        return "path must be relative"
    if any(seg in ("", ".", "..") for seg in path.split("/")):
        return "path contains an empty, '.' or '..' segment"
    lower = path.lower()
    if any(p in lower for p in PROTECTED_PATH_PARTS):
        return ("path targets a protected platform system "
                "(character/engine) and may not be replaced")
    ext = lower.rsplit(".", 1)[-1] if "." in lower[1:] else ""
    if ext not in ALLOWED_EXTENSIONS:
        return f'file type ".{ext or "(none)"}" is not allowed in a game package'
    return None


class PackageError(Exception):
    pass


def _as_record(v):
    return v if isinstance(v, dict) else {}


def collect_project(project: Path):
    """Read manifest.json + package files from a project directory."""
    manifest_path = project / "manifest.json"
    if not manifest_path.is_file():
        raise PackageError(f"{project}: manifest.json not found")
    legacy_bytes = manifest_path.read_bytes()
    try:
        legacy = json.loads(legacy_bytes)
    except json.JSONDecodeError as e:
        raise PackageError(f"manifest.json is not valid JSON: {e}")
    if not isinstance(legacy, dict):
        raise PackageError("manifest.json must be a JSON object")

    files, warnings = {}, []
    for p in sorted(project.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(project).as_posix()
        if any(part in SKIP_DIRS or part.startswith(".")
               for part in rel.split("/")[:-1]) or rel.startswith("."):
            continue
        if rel == "manifest.json" or rel.endswith(".gvpkg"):
            continue
        if rel in ("CMakeLists.txt", "README.md"):
            continue  # project scaffolding, not game content
        ext = rel.rsplit(".", 1)[-1].lower() if "." in rel else ""
        if ext in LOGIC_EXTENSIONS:
            warnings.append(
                f'logic source "{rel}" declared only, not embedded in package')
            continue
        files[rel] = p.read_bytes()
    return legacy, legacy_bytes, files, warnings


def build_package(project: Path):
    """Build a deterministic v2 container. Returns (bytes, manifest, warnings).

    Raises PackageError on invalid contents: an invalid package is never
    serialized.
    """
    legacy, legacy_bytes, files, warnings = collect_project(project)
    errors = []

    game_id = legacy.get("id") or legacy.get("gameId") or project.name
    if not (legacy.get("id") or legacy.get("gameId")):
        warnings.append(f'manifest has no id; using directory name "{game_id}"')
    entry_scene = legacy.get("entryScene") or "scene.json"
    version = legacy.get("version") or "1.0.0"
    if not is_valid_version(version):
        errors.append(f'version "{version}" is not x.y.z')

    scene = {}
    if entry_scene in files:
        try:
            scene = _as_record(json.loads(files[entry_scene]))
            if not scene:
                errors.append("entry scene is not a JSON object")
        except json.JSONDecodeError:
            errors.append("entry scene is not valid JSON")
    else:
        errors.append(f'entry scene "{entry_scene}" is not in the package')

    runtime = _as_record(scene.get("runtime"))
    runtime_mp = _as_record(runtime.get("multiplayer"))
    max_players = legacy.get("maxPlayers", runtime_mp.get("maxPlayers", 1))
    if "maxPlayers" not in legacy and "maxPlayers" not in runtime_mp:
        warnings.append("no maxPlayers declared; defaulting to 1 "
                        "(developer must declare lobby size)")
    if (not isinstance(max_players, int) or isinstance(max_players, bool)
            or not 1 <= max_players <= MAX_PLAYERS_PER_ROOM):
        errors.append(f"maxPlayers must be 1-{MAX_PLAYERS_PER_ROOM} "
                      "(developer-chosen)")

    # Two different namespaces: manifest "capabilities" are SDK ABI
    # capabilities (validated against CAPABILITIES); scene
    # runtime.capabilities are runtime-system declarations (entities,
    # physics, hud, ...) carried through verbatim, exactly as the
    # platform converter does. Validating the latter against the SDK
    # list rejected every real scene package.
    if "capabilities" in legacy:
        capabilities = legacy.get("capabilities") or []
        if not isinstance(capabilities, list) or \
                any(c not in CAPABILITIES for c in capabilities):
            errors.append(
                f"capabilities must be chosen from {list(CAPABILITIES)}")
    else:
        capabilities = runtime.get("capabilities") or []
        if not isinstance(capabilities, list) or \
                any(not isinstance(c, str) for c in capabilities):
            errors.append("runtime capabilities must be a list of strings")

    if not files:
        errors.append("package contains no files")
    if len(files) > MAX_FILES:
        errors.append(f"{len(files)} files > limit {MAX_FILES}")
    total, seen_lower = 0, {}
    for path, data in files.items():
        problem = path_problem(path)
        if problem:
            errors.append(f"{path}: {problem}")
        lower = path.lower()
        if lower in seen_lower and seen_lower[lower] != path:
            errors.append(f'"{seen_lower[lower]}" and "{path}" collide')
        seen_lower[lower] = path
        total += len(data)
        if len(data) > MAX_SINGLE_FILE_BYTES:
            errors.append(f"{path} exceeds single-file limit")
        if len(data) == 0:
            warnings.append(f"{path} is empty")
    if total > MAX_TOTAL_BYTES:
        errors.append(f"files total {total} > limit {MAX_TOTAL_BYTES}")
    if errors:
        raise PackageError("package validation failed: " + "; ".join(errors))

    logic = _as_record(legacy.get("logic"))
    declarations = {
        "capabilities": capabilities,
        "characterSystem": _as_record(legacy.get("characterSystem")) or {
            "characters": ["boy", "girl"],
            "movement": "platform-controlled",
            "animation": "platform-controlled",
            "protected": True,
        },
        "interactions": scene.get("interactions"),
        "logic": logic or None,
        "rules": _as_record(legacy.get("rules")),
        "runtime": runtime or None,
        "scene": {
            "checkpoints": len(scene.get("checkpoints") or []),
            "format": scene.get("format"),
            "objects": len(scene.get("objects") or []),
            "platforms": len(scene.get("platforms") or []),
            "version": scene.get("version"),
        },
        "systems": legacy.get("systems") or scene.get("systems") or {},
    }
    manifest = {
        "assets": sorted(files),
        "category": legacy.get("category") or "adventure",
        "engine": {
            "compatibility": legacy.get("engineCompatibility") or ">=0.1.0",
            "minNativeRuntime": "0.1.0",
            "renderers": ["vulkan", "gles3"],
        },
        "entryScene": entry_scene,
        "format": "gameverse-package",
        "formatVersion": FORMAT_VERSION,
        "gameId": game_id,
        "legacy": legacy,
        "maxPlayers": max_players,
        "permissions": [p for p in legacy.get("permissions") or []
                        if isinstance(p, str)],
        "sceneFormat": legacy.get("sceneFormat") or "3d",
        "sceneVersion": legacy.get("sceneVersion", scene.get("version")),
        "source": {"kind": "scene-json",
                   "legacyManifestSha256": sha256_hex(legacy_bytes)},
        "title": legacy.get("title") or scene.get("name") or game_id,
        "version": version,
    }

    assets, blob = [], bytearray()
    for path in sorted(files):
        data = files[path]
        kind, mime = KIND_BY_EXT.get(
            path.rsplit(".", 1)[-1].lower(), ("data", "application/octet-stream"))
        assets.append({
            "kind": "scene" if path == entry_scene else kind,
            "mime": mime, "offset": len(blob), "path": path,
            "sha256": sha256_hex(data), "size": len(data),
        })
        blob += data

    sections = [
        (SECTION["manifest"], stable_json(manifest)),
        (SECTION["declarations"], stable_json(declarations)),
        (SECTION["index"], stable_json({"assets": assets})),
        (SECTION["assets"], bytes(blob)),
    ]
    align8 = lambda n: (n + 7) // 8 * 8  # noqa: E731
    cursor = HEADER_SIZE + len(sections) * SECTION_ENTRY_SIZE
    placed = []
    for type_, payload in sections:
        cursor = align8(cursor)
        placed.append((type_, cursor, payload))
        cursor += len(payload)
    trailer_offset = align8(cursor)
    out = bytearray(trailer_offset + TRAILER_SIZE)
    out[0:8] = MAGIC
    struct.pack_into("<HHIII", out, 8, FORMAT_VERSION, HEADER_SIZE,
                     0b10, len(sections), 0)  # flags: declarations present
    struct.pack_into("<QQQ", out, 24, len(out), HEADER_SIZE, trailer_offset)
    for i, (type_, offset, payload) in enumerate(placed):
        at = HEADER_SIZE + i * SECTION_ENTRY_SIZE
        struct.pack_into("<IIQQ", out, at, type_, 0, offset, len(payload))
        out[at + 24:at + 56] = hashlib.sha256(payload).digest()
        out[offset:offset + len(payload)] = payload
    out[trailer_offset:trailer_offset + 32] = \
        hashlib.sha256(bytes(out[:trailer_offset])).digest()
    out[trailer_offset + 32:trailer_offset + 40] = TRAILER_MAGIC
    return bytes(out), manifest, warnings


def parse_package(data: bytes):
    """Parse + fully verify a v2 container. Never raises on bad input.

    Returns dict(ok, errors, warnings, manifest, declarations, assets, files).
    """
    errors, warnings, files = [], [], {}
    result = {"ok": False, "errors": errors, "warnings": warnings,
              "manifest": None, "declarations": None, "assets": [],
              "files": files}
    if len(data) < 8 or data[:8] != MAGIC:
        errors.append("not a native .gvpkg (bad magic)")
        return result
    if len(data) < HEADER_SIZE + TRAILER_SIZE:
        errors.append("container too small")
        return result
    if len(data) > MAX_CONTAINER_BYTES:
        errors.append("container exceeds size limit")
        return result
    fmt, header_size = struct.unpack_from("<HH", data, 8)
    flags, = struct.unpack_from("<I", data, 12)
    section_count, = struct.unpack_from("<I", data, 16)
    total_size, table_offset, trailer_offset = \
        struct.unpack_from("<QQQ", data, 24)
    if fmt != FORMAT_VERSION:
        errors.append(f"unsupported native formatVersion {fmt}")
        return result
    if header_size != HEADER_SIZE:
        errors.append("bad header size")
        return result
    # Format v2.0: only bit1 (declarations) is defined. Bit0 claims a
    # signature section, which is reserved/unused and never verified
    # here — a package claiming one must fail closed, not verify ok.
    # Authenticity is the server-published manifest Ed25519 signature.
    if flags & ~0b10:
        errors.append(
            f"unsupported header flags {flags:#x} (signature section is "
            "reserved in format v2.0 and is not verified)")
        return result
    if not 1 <= section_count <= MAX_SECTIONS:
        errors.append("bad section count")
        return result
    if total_size != len(data):
        errors.append(f"header totalSize {total_size} != actual {len(data)}")
    if table_offset != HEADER_SIZE or \
            table_offset + section_count * SECTION_ENTRY_SIZE > len(data):
        errors.append("section table out of bounds")
        return result
    if trailer_offset + TRAILER_SIZE != len(data) or trailer_offset < table_offset:
        errors.append("trailer out of bounds")
        return result
    if data[trailer_offset + 32:trailer_offset + 40] != TRAILER_MAGIC:
        errors.append("bad trailer magic")
    if data[trailer_offset:trailer_offset + 32] != \
            hashlib.sha256(data[:trailer_offset]).digest():
        errors.append("trailer SHA-256 mismatch (tampered or corrupted)")

    sections = {}
    for i in range(section_count):
        at = table_offset + i * SECTION_ENTRY_SIZE
        type_, _, offset, length = struct.unpack_from("<IIQQ", data, at)
        if type_ not in (SECTION["manifest"], SECTION["declarations"],
                         SECTION["index"], SECTION["assets"]):
            # Includes type 5 (signature, reserved/unverified in v2.0)
            # and any unknown/future section: fail closed.
            errors.append(
                f"unsupported section type {type_} (signature section is "
                "reserved in format v2.0 and is not verified)")
            continue
        if type_ in sections:
            errors.append(f"duplicate section type {type_}")
            continue
        if offset < table_offset + section_count * SECTION_ENTRY_SIZE or \
                offset + length > trailer_offset:
            errors.append(f"section {type_} out of bounds")
            continue
        payload = data[offset:offset + length]
        if data[at + 24:at + 56] != hashlib.sha256(payload).digest():
            errors.append(f"section {type_} SHA-256 mismatch")
            continue
        sections[type_] = payload
    for required in (SECTION["manifest"], SECTION["index"], SECTION["assets"]):
        if required not in sections:
            errors.append(f"missing required section {required}")
    if SECTION["manifest"] not in sections:
        return result

    def json_section(type_):
        raw = sections.get(type_)
        if raw is None:
            return None
        if len(raw) > MAX_MANIFEST_BYTES and type_ != SECTION["index"]:
            errors.append(f"section {type_} too large")
            return None
        try:
            return json.loads(raw)
        except (json.JSONDecodeError, UnicodeDecodeError):
            errors.append(f"section {type_} is not valid JSON")
            return None

    manifest = json_section(SECTION["manifest"])
    result["manifest"] = manifest
    result["declarations"] = json_section(SECTION["declarations"])
    index = json_section(SECTION["index"]) or {}
    if not isinstance(manifest, dict) or manifest.get("formatVersion") != 2:
        errors.append("manifest missing or not formatVersion 2")
        return result
    if not manifest.get("gameId"):
        errors.append("gameId is required")
    if not is_valid_version(manifest.get("version")):
        errors.append(f'version "{manifest.get("version")}" is not x.y.z')
    mp = manifest.get("maxPlayers")
    if not isinstance(mp, int) or not 1 <= mp <= MAX_PLAYERS_PER_ROOM:
        errors.append(f"maxPlayers must be 1-{MAX_PLAYERS_PER_ROOM} "
                      "(developer-chosen)")

    blob = sections.get(SECTION["assets"], b"")
    assets = index.get("assets") if isinstance(index, dict) else None
    assets = assets if isinstance(assets, list) else []
    result["assets"] = assets
    if not assets:
        errors.append("asset index is empty")
    seen = set()
    for a in assets:
        if not isinstance(a, dict) or not isinstance(a.get("path"), str) \
                or a["path"] in seen:
            errors.append(f"duplicate/invalid asset entry {a!r}")
            continue
        seen.add(a["path"])
        problem = path_problem(a["path"])
        if problem:
            errors.append(f"{a['path']}: {problem}")
            continue
        offset, size = a.get("offset"), a.get("size")
        if not isinstance(offset, int) or not isinstance(size, int) or \
                offset < 0 or size < 0 or offset + size > len(blob):
            errors.append(f"{a['path']} range out of bounds")
            continue
        payload = blob[offset:offset + size]
        if sha256_hex(payload) != a.get("sha256"):
            errors.append(f"{a['path']} failed SHA-256 verification")
            continue
        files[a["path"]] = payload
    if manifest.get("entryScene") not in files:
        errors.append(
            f'entry scene "{manifest.get("entryScene")}" is not in the package')
    result["ok"] = not errors
    return result


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="gvpack", description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build", help="build .gvpkg from a project directory")
    b.add_argument("project")
    b.add_argument("--out")
    for name in ("verify", "inspect"):
        p = sub.add_parser(name)
        p.add_argument("package")
    args = ap.parse_args(argv)

    if args.cmd == "build":
        project = Path(args.project)
        try:
            data, manifest, warnings = build_package(project)
        except PackageError as e:
            print(f"error: {e}", file=sys.stderr)
            return 1
        out = Path(args.out) if args.out else \
            Path(f"{manifest['gameId']}-{manifest['version']}.gvpkg")
        out.write_bytes(data)
        for w in warnings:
            print(f"warning: {w}")
        print(f"{out}: {manifest['gameId']} v{manifest['version']} "
              f"{len(data)} bytes sha256={sha256_hex(data)} "
              f"assets={manifest['assets']}")
        # Round-trip: a builder that cannot read its own output must fail.
        parsed = parse_package(out.read_bytes())
        if not parsed["ok"]:
            print(f"round-trip FAILED: {parsed['errors']}", file=sys.stderr)
            return 1
        return 0

    data = Path(args.package).read_bytes()
    parsed = parse_package(data)
    m = parsed["manifest"] or {}
    print(f"{args.package}: ok={parsed['ok']} game={m.get('gameId')} "
          f"version={m.get('version')} assets={len(parsed['assets'])}")
    for e in parsed["errors"]:
        print(f"  error: {e}", file=sys.stderr)
    for w in parsed["warnings"]:
        print(f"  warning: {w}")
    if args.cmd == "inspect" and parsed["manifest"]:
        view = dict(parsed["manifest"])
        view["legacy"] = "<omitted>"
        print(json.dumps({"manifest": view,
                          "declarations": parsed["declarations"],
                          "assets": parsed["assets"]}, indent=2))
    return 0 if parsed["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
