import unittest

from steamos_deck_flasher import catalog as c
from steamos_deck_flasher.urlpolicy import UrlNotAllowed, UrlPolicy
from tests.fixture_index import INDEX_HTML


class ParseTests(unittest.TestCase):
    def setUp(self):
        self.entries = c.parse_index(INDEX_HTML)

    def test_counts_and_ignored_links(self):
        self.assertEqual(len(self.entries), 8 - 1)  # 'latest', readme, evil ignored
        names = [e.name for e in self.entries]
        self.assertNotIn("steamdeck-repair-latest.img.bz2", names)
        self.assertFalse(any("evil" in e.url for e in self.entries))

    def test_fields(self):
        e = [x for x in self.entries if x.name.endswith("3.8.14.img.bz2")][0]
        self.assertEqual((e.family, e.kind, e.oobe, e.build_date, e.build, e.version, e.fmt),
                         ("deck", "repair", True, "20260707", 10, (3, 8, 14), "bz2"))
        self.assertEqual(e.url, "https://steamdeck-images.steamos.cloud/recovery/" + e.name)

    def test_sizes(self):
        by = {x.name: x for x in self.entries}
        self.assertEqual(by["steamdeck-oobe-repair-20260707.10-3.8.14.img.bz2"].size,
                         int(3.1 * 1024 ** 3))
        self.assertEqual(by["steamdeck-oobe-repair-20260707.10-3.8.14.img.zip"].size, 3300000000)

    def test_families(self):
        fams = {e.family for e in self.entries}
        self.assertEqual(fams, {"deck", "machine", "frame"})

    def test_parse_name_rejects_junk(self):
        for n in ("foo.img.bz2", "steamdeck-repair-latest.img.bz2", "steamdeck-repair-2026.img.bz2",
                  "steamdeck-repair-20260101.1-3.5.img.gz", "../steamdeck-repair-20260101.1-3.5.img.bz2"):
            self.assertIsNone(c.parse_name(n), n)

    def test_old_name_without_build(self):
        e = c.parse_name("steamdeck-repair-20220101-3.3.0.img.bz2")
        self.assertEqual((e.build, e.version), (0, (3, 3, 0)))

    def test_index_base_must_be_official(self):
        with self.assertRaises(UrlNotAllowed):
            c.parse_index(INDEX_HTML, base="https://evil.example/recovery/")
        with self.assertRaises(UrlNotAllowed):
            c.parse_index(INDEX_HTML, base="http://steamdeck-images.steamos.cloud/recovery/")


class NewestTests(unittest.TestCase):
    def test_newest_per_family(self):
        best = c.newest_per_family(c.parse_index(INDEX_HTML))
        self.assertEqual(best["deck"].version, (3, 8, 14))
        self.assertEqual(best["deck"].fmt, "bz2")
        self.assertEqual(best["frame"].build_date, "20260701")
        self.assertEqual(best["machine"].kind, "recovery")

    def test_prefers_zip_when_asked(self):
        best = c.newest_per_family(c.parse_index(INDEX_HTML), fmt="zip")
        self.assertEqual(best["deck"].fmt, "zip")

    def test_build_number_orders_numerically(self):
        a = c.parse_name("steamdeck-repair-20260101.9-3.5.0.img.bz2")
        b = c.parse_name("steamdeck-repair-20260101.10-3.5.0.img.bz2")
        self.assertEqual(c.newest_per_family([b, a])["deck"], b)
        self.assertEqual(c.newest_per_family([a, b])["deck"], b)

    def test_version_orders_numerically(self):
        a = c.parse_name("steamdeck-repair-20260101.1-3.9.0.img.bz2")
        b = c.parse_name("steamdeck-repair-20260101.1-3.10.0.img.bz2")
        self.assertEqual(c.newest_per_family([a, b])["deck"], b)


class LoadTests(unittest.TestCase):
    def test_live(self):
        cat = c.load_catalog(fetch=lambda url: INDEX_HTML)
        self.assertEqual(cat.source, "live")
        self.assertFalse(cat.stale)

    def test_fetch_error_falls_back_marked_stale(self):
        def boom(url):
            raise OSError("down")
        cat = c.load_catalog(fetch=boom)
        self.assertTrue(cat.stale)
        self.assertIn("down", cat.warning)
        self.assertTrue(all(e.stale for e in cat.entries))

    def test_empty_index_falls_back(self):
        self.assertTrue(c.load_catalog(fetch=lambda u: "<html></html>").stale)

    def test_offline(self):
        cat = c.load_catalog(offline=True)
        self.assertEqual(cat.source, "fallback")

    def test_fallback_is_official_https(self):
        for e in c.fallback_entries():
            UrlPolicy().check(e.url)

    def test_fetch_gets_index_url(self):
        seen = []
        c.load_catalog(fetch=lambda u: seen.append(u) or INDEX_HTML)
        self.assertEqual(seen, [c.INDEX_URL])


class PolicyTests(unittest.TestCase):
    def test_rejects(self):
        p = UrlPolicy()
        for u in ("http://steamdeck-images.steamos.cloud/x", "https://evil.example/x",
                  "https://steamdeck-images.steamos.cloud.evil.example/x",
                  "https://steamdeck-images.steamos.cloud@evil.example/x",
                  "https://evil.example\\@steamdeck-images.steamos.cloud/x",
                  "https://steamdeck-images.steamos.cloud:8443/x", "ftp://steamdeck-images.steamos.cloud/x",
                  "https://user:pw@steamdeck-images.steamos.cloud/x", "https://steamdeck-images.steamos.cloud/a b",
                  "", "file:///etc/passwd"):
            with self.assertRaises(UrlNotAllowed, msg=u):
                p.check(u)

    def test_accepts(self):
        p = UrlPolicy()
        p.check("https://steamdeck-images.steamos.cloud/recovery/x.img.bz2")
        p.check("https://steamdeck-images.steamos.cloud:443/recovery/x")

    def test_test_override_is_explicit(self):
        p = UrlPolicy.for_tests_only("127.0.0.1")
        p.check("http://127.0.0.1:8123/x")
        with self.assertRaises(UrlNotAllowed):
            p.check("http://localhost:8123/x")


if __name__ == "__main__":
    unittest.main()
