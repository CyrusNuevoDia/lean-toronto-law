"""Release keeps the checked Lean terms but does not print them during compilation."""
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import release_chapters


class ReleaseTests(unittest.TestCase):
    def test_only_the_exact_replay_directive_is_removed(self):
        raw = (b'namespace TorontoCompiled.C1.P1\n\ndef note := "#eval captured.writeLayout"\n\n'
               b'#eval captured.writeLayout\n\nend TorontoCompiled.C1.P1\n')
        expected = (b'namespace TorontoCompiled.C1.P1\n\ndef note := "#eval captured.writeLayout"\n\n'
                    b'end TorontoCompiled.C1.P1\n')
        self.assertEqual(release_chapters.published_module(raw), release_chapters.HEADER.encode() + expected)
        for bad in (expected, raw + release_chapters.EVAL):
            with self.subTest(bad=bad), self.assertRaisesRegex(ValueError, "one standalone"):
                release_chapters.published_module(bad)

    def test_missing_chapter_fails_before_source_publication(self):
        manifest = release_chapters.read(ROOT / "TorontoCompiled/manifest.json")
        manifest["chapters"].pop()
        with self.assertRaisesRegex(ValueError, "captured chapter set"):
            release_chapters.inventory(ROOT, manifest)

    def test_missing_physical_pages_fails(self):
        manifest = release_chapters.read(ROOT / "TorontoCompiled/manifest.json")
        chapter = manifest["chapters"][0]
        chapter["shards"][-1]["lastPage"] -= 1
        with self.assertRaisesRegex(ValueError, "incomplete page coverage"):
            release_chapters.inventory(ROOT, manifest)


if __name__ == "__main__":
    unittest.main()
