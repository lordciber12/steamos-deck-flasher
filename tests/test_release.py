"""tools/build_release.py: zip contents, reproducibility and SHA256SUMS (no network, no pip)."""
import contextlib
import hashlib
import importlib.util
import io
import os
import tempfile
import unittest
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def load():
    spec = importlib.util.spec_from_file_location("build_release", os.path.join(ROOT, "tools", "build_release.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class ReleaseTests(unittest.TestCase):
    def setUp(self):
        self.mod = load()

    def build(self, out):
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(self.mod.main(["--out", out]), 0)
        return os.path.join(out, "steamos-deck-flasher-%s.zip" % self.mod.read_version())

    def test_version_matches_package_and_pyproject(self):
        from steamos_deck_flasher import __version__
        self.assertEqual(self.mod.read_version(), __version__)
        with open(os.path.join(ROOT, "pyproject.toml"), encoding="utf-8") as f:
            self.assertIn('version = "%s"' % __version__, f.read())

    def test_zip_contents(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = self.build(tmp)
            prefix = "steamos-deck-flasher-%s/" % self.mod.read_version()
            with zipfile.ZipFile(path) as z:
                self.assertIsNone(z.testzip())
                names = z.namelist()
            self.assertEqual(names, sorted(names))
            for need in ("README.md", "README.es.md", "LICENSE", "CHANGELOG.md", "SECURITY.md", "CONTRIBUTING.md",
                         "pyproject.toml", "src/steamos_deck_flasher/cli.py", "docs/HOW_IT_WORKS.md",
                         "docs/mockups/page-1-welcome.svg", "assets/logo.png", "tools/build_release.py"):
                self.assertIn(prefix + need, names)
            for n in names:
                self.assertTrue(n.startswith(prefix), n)
                self.assertNotIn("__pycache__", n)
                self.assertFalse(n.endswith((".pyc", ".img", ".bz2", ".part")), n)
                self.assertNotIn("/dist/", n)
                self.assertNotIn(".egg-info", n)

    def test_reproducible(self):
        with tempfile.TemporaryDirectory() as a, tempfile.TemporaryDirectory() as b:
            with open(self.build(a), "rb") as f1, open(self.build(b), "rb") as f2:
                self.assertEqual(f1.read(), f2.read())

    def test_sha256sums(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = self.build(tmp)
            with open(os.path.join(tmp, "SHA256SUMS"), encoding="utf-8") as f:
                lines = f.read().splitlines()
            self.assertEqual(len(lines), 1)
            digest, _, name = lines[0].partition("  ")
            self.assertEqual(name, os.path.basename(path))
            with open(path, "rb") as f:
                self.assertEqual(digest, hashlib.sha256(f.read()).hexdigest())

    def test_skips_caches_and_images(self):
        with tempfile.TemporaryDirectory() as root:
            for rel in ("src/p/__init__.py", "src/p/__pycache__/x.pyc", "src/p/big.img", "docs/a.md", "dist/old.zip"):
                os.makedirs(os.path.join(root, os.path.dirname(rel)), exist_ok=True)
                with open(os.path.join(root, rel), "wb") as f:
                    f.write(b"x")
            self.assertEqual(self.mod.collect(root), ["docs/a.md", "src/p/__init__.py"])


if __name__ == "__main__":
    unittest.main()
