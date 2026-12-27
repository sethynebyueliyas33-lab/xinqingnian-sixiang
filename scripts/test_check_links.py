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

    def test_raw_html_media_and_form_targets(self):
        # A renamed file referenced only from video/form/object/cite
        # markup would 404 silently if only a/img href/src were checked.
        text = ('<video src="v.mp4"></video> <audio src=\'a.mp3\'></audio> '
                '<form action="go.md"></form> '
                '<button formaction="btn.md">x</button> '
                '<object data="o.pdf"></object> '
                '<blockquote cite="q.md">x</blockquote> '
                '<iframe src="frame.md"></iframe>')
        self.assertEqual(check_links.extract_targets(text),
                         ["v.mp4", "a.mp3", "go.md", "btn.md", "o.pdf",
                          "q.md", "frame.md"])

    def test_balanced_parens_in_bare_target(self):
        # Filenames like a_(1).md are legal bare targets; truncating
        # at the inner ")" would report a live link as broken.
        text = "[a](docs/a_(1).md) [b](docs/b.md (标题))"
        self.assertEqual(check_links.extract_targets(text),
                         ["docs/a_(1).md", "docs/b.md"])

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

    def test_footnote_definition_is_not_a_reference(self):
        # [^1]: note text -- the first word of the note is not a link
        # target, but a real link inside the note still counts.
        text = ("正文[^1][^2]。\n\n"
                "[^1]: 这是脚注说明文字\n"
                "[^2]: 见 [甲](docs/a.md)\n")
        self.assertEqual(check_links.extract_targets(text), ["docs/a.md"])

    def test_commented_out_links_are_not_links(self):
        # HTML comments are already used as markers in the texts; a
        # link commented out with them is invisible to readers.
        text = ("<!-- 旧链接 [x](gone.md) <a href=\"also-gone.md\">y</a> -->\n"
                "<!--\n[z]: ref-gone.md\n-->\n"
                "[ok](docs/a.md)\n")
        self.assertEqual(check_links.extract_targets(text), ["docs/a.md"])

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

    def test_root_absolute_is_broken_not_skipped(self):
        # /foo resolves against the GitHub domain root, not the repo,
        # so it 404s even when foo exists in the repo; it must not
        # hide in the outside-repo skip bucket like ../../releases.
        root = self.build({
            "README.md": "[a](/docs/a.md) [b](../../releases)\n",
            "docs/a.md": "正文\n",
        })
        total, broken, skipped, problems = check_links.check(root)
        self.assertEqual((total, broken, skipped), (2, 1, 1))
        self.assertIn("/docs/a.md", problems[0])

    def test_anchor_and_query_stripped(self):
        root = self.build({
            "README.md": "[a](docs/a.md#节) [b](docs/a.md?raw=1)\n",
            "docs/a.md": "正文\n",
        })
        total, broken, skipped, _ = check_links.check(root)
        self.assertEqual((total, broken, skipped), (2, 0, 0))


if __name__ == "__main__":
    unittest.main()
