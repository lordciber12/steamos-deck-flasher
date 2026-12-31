"""Docs hygiene: the READMEs and docs may only reference files that exist, and the mockups are well-formed."""
import importlib.util
import os
import re
import tempfile
import unittest
import xml.dom.minidom

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = ("README.md", "README.es.md", "docs/HOW_IT_WORKS.md", "docs/PACKAGING.md", "SECURITY.md", "CONTRIBUTING.md")
# Paths the docs deliberately mention although they do not exist in this repository.
NOT_IN_REPO = {".github/workflows/tests.yml", ".github/FUNDING.yml"}
TOP = ("docs/", "tools/", "ci/", "assets/", "src/", "tests/")
SUBCOMMANDS = ("version", "gui", "catalog", "download", "verify", "list-devices", "write")


def read(rel):
    with open(os.path.join(ROOT, rel), encoding="utf-8") as f:
        return f.read()


def slug(heading):
    h = re.sub(r"[`*_]", "", heading.strip().lower())
    return re.sub(r"[^\w\- ]", "", h).replace(" ", "-")


def anchors(text):
    out, fenced = set(), False
    for line in text.splitlines():
        if line.startswith("```"):
            fenced = not fenced
        elif not fenced and re.match(r"#{1,6} ", line):
            out.add(slug(line.lstrip("#")))
    return out


def targets(text):
    """Markdown link/image targets and HTML src/href values (not inside fenced code)."""
    text = re.sub(r"```.*?```", "", text, flags=re.S)
    found = re.findall(r"\]\(([^)\s]+)\)", text) + re.findall(r'(?:src|href)="([^"]+)"', text)
    return found


def backticked_paths(text):
    text = re.sub(r"```.*?```", "", text, flags=re.S)
    for tok in re.findall(r"`([^`\n]+)`", text):
        if re.search(r"[<>*\s]", tok) or tok.startswith("-"):
            continue
        if tok.startswith(TOP) or re.fullmatch(r"[A-Za-z_.]+\.(md|yml|toml|example)", tok) or tok.startswith(".github/"):
            yield tok


class DocReferenceTests(unittest.TestCase):
    def test_docs_exist(self):
        for rel in DOCS + ("CHANGELOG.md", "ci/FUNDING.yml.example", "ci/github-workflows/tests.yml"):
            self.assertTrue(os.path.isfile(os.path.join(ROOT, rel)), rel)

    def test_links_and_images_point_to_existing_files(self):
        for rel in DOCS:
            base = os.path.dirname(os.path.join(ROOT, rel))
            text = read(rel)
            mine = anchors(text)
            for target in targets(text):
                if re.match(r"[a-z][a-z0-9+.-]*:", target):      # http(s), mailto
                    continue
                path, _, frag = target.partition("#")
                if not path:
                    self.assertIn(frag, mine, "%s: missing anchor #%s" % (rel, frag))
                    continue
                full = os.path.normpath(os.path.join(base, path))
                self.assertTrue(os.path.exists(full), "%s links to missing %s" % (rel, target))
                if frag and full.endswith(".md"):
                    self.assertIn(frag, anchors(read(os.path.relpath(full, ROOT))), "%s: %s" % (rel, target))

    def test_backticked_paths_exist(self):
        for rel in DOCS:
            for tok in backticked_paths(read(rel)):
                if tok in NOT_IN_REPO or tok.startswith(".github/"):      # owner-created, intentionally absent
                    continue
                self.assertTrue(os.path.exists(os.path.join(ROOT, tok)), "%s mentions missing %s" % (rel, tok))

    def test_readmes_are_cross_linked_and_complete(self):
        en, es = read("README.md"), read("README.es.md")
        self.assertIn("README.es.md", targets(en))
        self.assertIn("README.md", targets(es))
        for text in (en, es):
            for sub in SUBCOMMANDS:
                self.assertIn("steamos-deck-flasher " + sub, text)
            for must in ("assets/logo.png", "docs/screenshots/page-5-done.png", "docs/mockups/page-5-done.svg",
                         "TODO", "FUNDING.yml.example", "ci/github-workflows/tests.yml", "SECURITY.md", "CONTRIBUTING.md"):
                self.assertIn(must, text)

    def test_every_screenshot_and_mockup_is_shown_in_both_readmes(self):
        shots = sorted(os.listdir(os.path.join(ROOT, "docs", "screenshots")))
        mocks = sorted(os.listdir(os.path.join(ROOT, "docs", "mockups")))
        self.assertEqual(len(shots), 5)
        self.assertEqual(len(mocks), 5)
        for rel in ("README.md", "README.es.md"):
            text = read(rel)
            for n in shots:
                self.assertIn("docs/screenshots/" + n, text)
            for n in mocks:
                self.assertIn("docs/mockups/" + n, text)

    def test_honesty_statements_present(self):
        en = read("README.md")
        for phrase in ("Valve does **not** publish a hash", "not screenshots", "Python 3.8", "real USB drive",
                       "real Steam Deck", "Real Windows", "real download", "Human visual review", "CI"):
            self.assertIn(phrase.lower(), en.lower(), phrase)

    def test_no_invented_donation_urls(self):
        for rel in ("README.md", "README.es.md", "ci/FUNDING.yml.example"):
            text = read(rel).lower()
            for host in ("ko-fi.com", "paypal.me", "paypal.com", "github.com/sponsors", "patreon.com", "buymeacoffee"):
                self.assertNotIn(host, text, "%s mentions %s" % (rel, host))

    def test_pyproject_readme_exists(self):
        self.assertIn('readme = "README.md"', read("pyproject.toml"))


class MockupTests(unittest.TestCase):
    def setUp(self):
        spec = importlib.util.spec_from_file_location("make_mockups", os.path.join(ROOT, "tools", "make_mockups.py"))
        self.mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.mod)

    def test_svgs_are_well_formed_and_labelled(self):
        for name in self.mod.FILES:
            path = os.path.join(ROOT, "docs", "mockups", name)
            doc = xml.dom.minidom.parse(path)
            self.assertEqual(doc.documentElement.tagName, "svg")
            self.assertIn("not a screenshot", read("docs/mockups/" + name).lower())

    def test_committed_mockups_are_up_to_date(self):
        with tempfile.TemporaryDirectory() as tmp:
            import contextlib
            import io
            with contextlib.redirect_stdout(io.StringIO()):
                self.mod.main(tmp)
            for name in self.mod.FILES:
                with open(os.path.join(tmp, name), encoding="utf-8") as f:
                    self.assertEqual(f.read(), read("docs/mockups/" + name), name + " is stale: run tools/make_mockups.py")


if __name__ == "__main__":
    unittest.main()
