#!/usr/bin/env python3
"""Package builder/verifier tests: round-trip, determinism, tamper
detection, path/protected rules, manifest validation, templates."""
import json
import pathlib
import shutil
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import gvpack  # noqa: E402


def make_project(tmp, manifest=None, scene=None, extra=None):
    project = pathlib.Path(tmp) / "proj"
    project.mkdir()
    (project / "manifest.json").write_text(json.dumps(manifest or {
        "id": "demo-game", "title": "Demo", "version": "1.2.3",
        "maxPlayers": 20, "entryScene": "scene.json",
        "capabilities": ["message", "score"],
        "logic": {"language": "cpp20", "source": "main.cpp"},
    }))
    (project / "scene.json").write_text(json.dumps(scene or {
        "format": "3d", "version": 1, "name": "Demo", "objects": [{}],
        "runtime": {"multiplayer": {"maxPlayers": 20},
                    "capabilities": ["message", "score"]},
    }))
    for name, data in (extra or {}).items():
        p = project / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data if isinstance(data, bytes) else data.encode())
    return project


class BuildVerifyTest(unittest.TestCase):
    def test_round_trip_and_determinism(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = make_project(tmp, extra={
                "main.cpp": "// logic, declared not embedded",
                "textures/wall.png": b"\x89PNG fake",
                "notes.md": "hello",
            })
            data1, manifest, warnings = gvpack.build_package(project)
            data2, _, _ = gvpack.build_package(project)
            self.assertEqual(data1, data2)  # byte-identical, no timestamps
            self.assertTrue(any("main.cpp" in w for w in warnings))
            self.assertEqual(manifest["formatVersion"], 2)
            self.assertEqual(manifest["maxPlayers"], 20)
            self.assertEqual(manifest["assets"],
                             ["notes.md", "scene.json", "textures/wall.png"])
            parsed = gvpack.parse_package(data1)
            self.assertTrue(parsed["ok"], parsed["errors"])
            self.assertEqual(parsed["manifest"]["gameId"], "demo-game")
            self.assertEqual(parsed["declarations"]["capabilities"],
                             ["message", "score"])
            self.assertEqual(parsed["files"]["textures/wall.png"],
                             b"\x89PNG fake")
            self.assertNotIn("main.cpp", parsed["files"])

    def test_tamper_detected(self):
        with tempfile.TemporaryDirectory() as tmp:
            data, _, _ = gvpack.build_package(make_project(tmp))
            for at in (100, len(data) // 2, len(data) - 41):
                bad = bytearray(data)
                bad[at] ^= 0xFF
                parsed = gvpack.parse_package(bytes(bad))
                self.assertFalse(parsed["ok"], f"tamper at {at} accepted")
            self.assertFalse(gvpack.parse_package(b"{}")["ok"])
            self.assertFalse(gvpack.parse_package(data[:50])["ok"])
            self.assertFalse(gvpack.parse_package(b"")["ok"])

    def test_validation_rejects(self):
        cases = [
            ({"maxPlayers": 0}, None, "maxPlayers"),
            ({"maxPlayers": 51}, None, "maxPlayers"),
            ({"version": "1.2"}, None, "version"),
            ({"capabilities": ["fly"]}, None, "capabilities"),
            ({"entryScene": "missing.json"}, None, "entry scene"),
            (None, {"evil.exe": b"MZ"}, "not allowed"),
            (None, {"character/hero.glb": b"x"}, "protected"),
            (None, {"engine/core.json": b"{}"}, "protected"),
        ]
        for manifest_patch, extra, needle in cases:
            with tempfile.TemporaryDirectory() as tmp:
                manifest = {
                    "id": "demo", "title": "Demo", "version": "1.0.0",
                    "maxPlayers": 4, "entryScene": "scene.json",
                    "capabilities": [],
                }
                manifest.update(manifest_patch or {})
                project = make_project(tmp, manifest=manifest, extra=extra)
                with self.assertRaises(gvpack.PackageError) as ctx:
                    gvpack.build_package(project)
                self.assertIn(needle, str(ctx.exception))

    def test_runtime_capabilities_are_not_sdk_capabilities(self):
        # Real scene packages declare runtime systems (entities/physics/
        # hud/...), not SDK ABI capabilities; they must build, with the
        # declarations carried through verbatim.
        with tempfile.TemporaryDirectory() as tmp:
            manifest = {"id": "demo", "title": "Demo", "version": "1.0.0",
                        "maxPlayers": 4, "entryScene": "scene.json"}
            scene = {"format": "3d", "version": 1, "name": "Demo",
                     "runtime": {"capabilities": ["entities", "physics",
                                                  "hud", "multiplayer"]}}
            project = make_project(tmp, manifest=manifest, scene=scene)
            data, _, _ = gvpack.build_package(project)
            parsed = gvpack.parse_package(data)
            self.assertTrue(parsed["ok"], parsed["errors"])
            self.assertEqual(parsed["declarations"]["capabilities"],
                             ["entities", "physics", "hud", "multiplayer"])

    def test_path_problem(self):
        self.assertIsNone(gvpack.path_problem("textures/wall.png"))
        for bad in ("../x.json", "/x.json", "a//b.json", "a\\b.json",
                    "x.dll", "boy.glb", ""):
            self.assertIsNotNone(gvpack.path_problem(bad), bad)


class TemplateTest(unittest.TestCase):
    def test_templates_build_and_verify(self):
        for name in ("cpp-game", "minimal"):
            with tempfile.TemporaryDirectory() as tmp:
                project = pathlib.Path(tmp) / name
                shutil.copytree(ROOT / "templates" / name, project)
                data, manifest, _ = gvpack.build_package(project)
                parsed = gvpack.parse_package(data)
                self.assertTrue(parsed["ok"], (name, parsed["errors"]))
                self.assertIn("scene.json", parsed["files"])
                if name == "cpp-game":
                    self.assertNotIn("main.cpp", parsed["files"])

    def test_new_project_scaffold(self):
        sys.path.insert(0, str(ROOT / "tools"))
        import new_project
        with tempfile.TemporaryDirectory() as tmp:
            dest = pathlib.Path(tmp) / "my-quest"
            rc = new_project.main([str(dest), "--title", "My Quest",
                                   "--max-players", "8"])
            self.assertEqual(rc, 0)
            manifest = json.loads((dest / "manifest.json").read_text())
            self.assertEqual(manifest["id"], "my-quest")
            self.assertEqual(manifest["maxPlayers"], 8)
            data, _, _ = gvpack.build_package(dest)
            self.assertTrue(gvpack.parse_package(data)["ok"])
            # Refuses non-empty destination and out-of-range lobby size.
            self.assertEqual(new_project.main([str(dest)]), 1)
            self.assertEqual(new_project.main(
                [str(pathlib.Path(tmp) / "x"), "--max-players", "99"]), 1)


if __name__ == "__main__":
    unittest.main()
