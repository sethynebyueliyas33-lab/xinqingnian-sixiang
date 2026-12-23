#!/usr/bin/env python3
"""Unit tests for check_links (stdlib only): python3 -m unittest discover -s scripts"""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check_links


class ExtractTargets(unittest.TestCase):
    def test_inline_and_image(self):
        text = "[a](docs/a.md) ![图](img/p.png) [b](<dir with space/b.md>)"
        self.assertEqual(check_links.extract_targets(text),
                         ["docs/a.md", "img/p.png", "dir with space/b.md"])

    def test_reference_definition(self):
        text = "见[甲][a]。\n\n[a]: docs/a.md \"标题\"\n"
        self.assertEqual(check_links.extract_targets(text), ["docs/a.md"])

    def test_raw_html(self):
        text = '<a href="docs/a.md">甲</a> <img src=\'img/p.png\'>'
        self.assertEqual(check_links.extract_targets(text),
                         ["docs/a.md", "img/p.png"])

    def test_single_quoted_and_paren_titles(self):
        text = "[a](docs/a.md '标题') [b](docs/b.md (标题))"
        self.assertEqual(check_links.extract_targets(text),
                         ["docs/a.md", "docs/b.md"])

    def test_code_spans_and_fences_are_not_links(self):
        # Link syntax shown as an example inside code is not a link;
        # counting it would report a broken link that no reader sees.
        text = ("正文 [a](docs/a.md)，示例 `[x](gone.md)` 与 ``[y](also-gone.md)``。\n"
                "```markdown\n[z](fenced-gone.md)\n```\n"
                "~~~\n[w]: tilde-gone.md\n~~~\n"
                "[r]: docs/r.md\n")
        self.assertEqual(check_links.extract_targets(text),
                         ["docs/a.md", "docs/r.md"])

    def test_external_forms(self):
        for url in ("https://example.com/x", "mailto:a@example.com",
                    "tel:+10000000000", "data:image/png;base64,AAAA",
                    "//example.com/x", "#anchor"):
            self.assertTrue(check_links.is_external(url), url)
        self.assertFalse(check_links.is_external("docs/a.md"))


class CheckTree(unittest.TestCase):
    def build(self, files):
        root = tempfile.mkdtemp()
        for rel, content in files.items():
            path = os.path.join(root, rel)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8") as f:
                f.write(content)
        return root

    def test_broken_html_and_ref_links_caught(self):
        root = self.build({
            "README.md": '[ok](docs/a.md) <a href="docs/gone.md">x</a>\n\n[r]: docs/also-gone.md\n',
            "docs/a.md": "正文\n",
        })
        total, broken, skipped, problems = check_links.check(root)
        self.assertEqual((total, broken, skipped), (3, 2, 0))
        self.assertEqual(len(problems), 2)

    def test_outside_repo_skipped_not_broken(self):
        root = self.build({"README.md": "[releases](../../releases)\n"})
        total, broken, skipped, _ = check_links.check(root)
        self.assertEqual((total, broken, skipped), (1, 0, 1))

    def test_anchor_and_query_stripped(self):
        root = self.build({
            "README.md": "[a](docs/a.md#节) [b](docs/a.md?raw=1)\n",
            "docs/a.md": "正文\n",
        })
        total, broken, skipped, _ = check_links.check(root)
        self.assertEqual((total, broken, skipped), (2, 0, 0))


if __name__ == "__main__":
    unittest.main()
