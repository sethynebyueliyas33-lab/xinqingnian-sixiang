#!/usr/bin/env python3
"""Check relative Markdown links across the repo (read-only).

Every relative link in every .md file must resolve to a file inside
the repo. Covered forms: inline [text](target) / ![alt](target),
reference definitions [id]: target, and raw HTML href=/src= targets
(a renamed file referenced only from HTML would otherwise 404
silently). Link syntax inside fenced code blocks or inline code
spans is an example, not a link, and is ignored; the same goes for
link syntax inside HTML comments (commented out, so no reader sees
it) and for footnote definitions ([^1]: note text is a footnote,
not a reference definition -- though a real link inside the note
still counts). External URLs (any scheme:, protocol-relative //host)
are not fetched. Links that resolve outside the repo root (e.g.
../../releases, which GitHub resolves against the repository page)
are reported as skipped, not broken. A root-absolute target (/foo)
is different: GitHub resolves it against the domain root, so it
404s no matter what the repo contains -- that is broken, and must
not hide in the outside-repo skip bucket.

Exit code 0 = no broken links; 1 = broken links found (each printed).
"""
import os
import re
import sys
import urllib.parse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# A bare target may contain one level of balanced parentheses
# (CommonMark allows it, and filenames like a_(1).md occur): stopping
# at the first ")" would truncate the target and report a live link
# as broken.
LINK_RE = re.compile(
    r"\]\((<[^>]+>|(?:[^()\s]|\([^()\s]*\))+)"
    r"(?:\s+(?:\"[^\"]*\"|'[^']*'|\([^)]*\)))?\)")
# (?!\^): [^1]: ... is a footnote definition, not a link reference.
REF_RE = re.compile(r"^\s{0,3}\[(?!\^)[^\]]+\]:\s*(<[^>]+>|\S+)", re.M)
HTML_RE = re.compile(r"""<(?:a|img|link|source)\b[^>]*?\b(?:href|src)\s*=\s*(?:"([^"]*)"|'([^']*)')""", re.I)
SCHEME_RE = re.compile(r"^[a-z][a-z0-9+.-]*:", re.I)
FENCE_RE = re.compile(r"^([ ]{0,3})(`{3,}|~{3,})[^\n]*\n"
                      r"(?:.*?^\1\2[ ]*$|.*\Z)", re.M | re.S)
CODE_SPAN_RE = re.compile(r"(`+)(?:(?!\1).)*?\1", re.S)
COMMENT_RE = re.compile(r"<!--.*?-->", re.S)


def strip_non_rendered(text):
    """Blank out fenced blocks, HTML comments and inline code spans
    (same length, newlines kept) so link syntax a reader never sees
    -- an example in code, a commented-out link -- is not checked
    as a real link."""
    def blank(m):
        return "".join("\n" if c == "\n" else " " for c in m.group(0))
    return CODE_SPAN_RE.sub(blank, COMMENT_RE.sub(blank, FENCE_RE.sub(blank, text)))


def extract_targets(text):
    """All link targets in a Markdown document, in source order."""
    text = strip_non_rendered(text)
    found = []
    for m in LINK_RE.finditer(text):
        found.append((m.start(), m.group(1).strip("<>")))
    for m in REF_RE.finditer(text):
        found.append((m.start(), m.group(1).strip("<>")))
    for m in HTML_RE.finditer(text):
        found.append((m.start(), m.group(1) if m.group(1) is not None else m.group(2)))
    return [url for _, url in sorted(found)]


def is_external(url):
    return bool(SCHEME_RE.match(url)) or url.startswith("//") or url.startswith("#")


def check(root):
    total = broken = skipped = 0
    problems = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d != ".git"]
        for name in filenames:
            if not name.endswith(".md"):
                continue
            path = os.path.join(dirpath, name)
            text = open(path, encoding="utf-8", errors="ignore").read()
            for url in extract_targets(text):
                if is_external(url):
                    continue
                target = urllib.parse.unquote(url.split("#")[0].split("?")[0])
                if not target:
                    continue
                total += 1
                if target.startswith("/"):
                    broken += 1
                    problems.append(
                        f"{os.path.relpath(path, root)} -> {url} "
                        "(root-absolute, 404s on GitHub)")
                    continue
                resolved = os.path.normpath(os.path.join(dirpath, target))
                if os.path.commonpath([resolved, root]) != root:
                    skipped += 1  # GitHub-relative (e.g. ../../releases)
                    continue
                if not os.path.exists(resolved):
                    broken += 1
                    problems.append(
                        f"{os.path.relpath(path, root)} -> {url}")
    return total, broken, skipped, problems


def main():
    total, broken, skipped, problems = check(ROOT)
    for p in problems:
        print(f"BROKEN {p}")
    print(f"{total} relative links, {broken} broken, "
          f"{skipped} outside-repo (skipped)")
    return 1 if broken else 0


if __name__ == "__main__":
    sys.exit(main())
