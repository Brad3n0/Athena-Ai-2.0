import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from athena import v2_atlas as atlas


class AtlasTests(unittest.TestCase):
    def test_markdown_and_html(self):
        md = "## Programming\n- [Python](https://python.org/) - language\n- [duplicate](https://python.org/)\n"
        rows = atlas.parse("Awesome", md)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["title"], "Python")
        book = '#### CLI Tools\n##### Editors\n&nbsp;&nbsp; <a href="https://vim.org/"><b>Vim</b></a> - editor<br>'
        self.assertEqual(atlas.parse("Secret Knowledge", book)[0]["title"], "Vim")

    def test_excludes_code_and_invalid_links(self):
        text = "## Resources\n- [Bad](https://user:pass@example.com/)\n~~~sh\n- [Hidden](https://example.org/)\n~~~\n## Shell Tricks\n- [Ignored](https://example.net/)\n"
        self.assertEqual(atlas.parse("Awesome", text), [])
        self.assertFalse(atlas.safe_url("javascript:alert(1)"))
        self.assertFalse(atlas.safe_url("https://example.org:1234/"))

    def test_search_and_settings(self):
        data = {"Awesome": {"items": [
            {"title": "Python", "category": "Programming", "source": "Awesome", "url": "https://python.org/"},
            {"title": "Other", "category": "Gaming", "source": "Awesome", "url": "https://example.org/"}]}}
        with patch.object(atlas, "_read", return_value=data), patch.object(atlas.store, "get_settings", return_value={}):
            self.assertEqual(atlas.search("Python")[0]["title"], "Python")
            self.assertEqual(atlas.search("unmatched"), [])
            self.assertEqual(atlas.search("Python", 0), [])
        with patch.object(atlas.store, "get_settings", return_value={"library_enabled": False}):
            self.assertEqual(atlas.search("Python"), [])

    def test_refresh_blocked_without_network(self):
        with patch.object(atlas, "_allowed", return_value="protected"), patch.object(atlas, "_read", return_value={}), patch.object(atlas.httpx, "Client") as client:
            self.assertEqual(atlas.refresh()["error"], "protected")
            client.assert_not_called()

    def test_clear(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "atlas.json"
            path.write_text("{}")
            with patch.object(atlas, "CACHE", path):
                self.assertTrue(atlas.clear())
                self.assertFalse(path.exists())


if __name__ == "__main__":
    unittest.main()
