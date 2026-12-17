#!/usr/bin/env python3
"""Tools repo tests beyond gvpack: checkers, shaders, signing, wrapper."""
import os, pathlib, subprocess, sys, tempfile, unittest
ROOT = pathlib.Path(__file__).resolve().parent.parent
DOCS = ROOT.parent / "GameVerse-Docs"
def run(*args, env=None):
    e = dict(os.environ); e.update(env or {})
    return subprocess.run([sys.executable, *args], capture_output=True, text=True, env=e)
class ToolsTest(unittest.TestCase):
    def test_check_modules_self_and_docs(self):
        for target in (ROOT, DOCS):
            if not target.exists(): continue
            r = run(str(ROOT/"tools/check_modules.py"), str(target))
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
    def test_check_links_self(self):
        r = run(str(ROOT/"tools/check_links.py"), str(ROOT))
        self.assertEqual(r.returncode, 0, r.stdout)
    def test_build_shaders_out(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = pathlib.Path(tmp)/"shaders.hpp"
            r = run(str(ROOT/"tools/build_shaders.py"), "--out", str(out))
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            text = out.read_text()
            self.assertIn("kMvpVertexSpirv", text); self.assertIn("kMvpFragmentSpirv", text)
    def test_signing_config_states(self):
        env = {"PACKAGE_ED25519_PRIVATE_KEY_PKCS8_B64": "", "PACKAGE_ED25519_PUBLIC_KEY_HEX": ""}
        r = run(str(ROOT/"tools/check_signing_config.py"), env=env)
        self.assertEqual(r.returncode, 2); self.assertIn("NOT provisioned", r.stdout)
        env = {"PACKAGE_ED25519_PRIVATE_KEY_PKCS8_B64": "dummy-not-a-real-key",
               "PACKAGE_ED25519_PUBLIC_KEY_HEX": "ab"*32}
        r = run(str(ROOT/"tools/check_signing_config.py"), env=env)
        self.assertEqual(r.returncode, 0, r.stdout); self.assertNotIn("dummy", r.stdout)
        env["PACKAGE_ED25519_PUBLIC_KEY_HEX"] = "xyz"
        r = run(str(ROOT/"tools/check_signing_config.py"), env=env)
        self.assertEqual(r.returncode, 1)
    def test_brand_tokens(self):
        if not DOCS.exists(): self.skipTest("GameVerse-Docs sibling not present")
        r = run(str(ROOT/"tools/check_brand_tokens.py"), str(DOCS))
        self.assertEqual(r.returncode, 0, r.stdout)
    def test_convert_wrapper_requires_repo(self):
        r = run(str(ROOT/"tools/convert_gvpkg.py"), env={"GAMEVERSE_REPO": ""})
        self.assertEqual(r.returncode, 2)
if __name__ == "__main__": unittest.main()
