#!/usr/bin/env python3
"""Check relative Markdown links across the repo (read-only).

Every relative link in every .md file must resolve to a file inside
the repo. External URLs are not fetched. Links that resolve outside
the repo root (e.g. ../../releases, which GitHub resolves against the
repository page) are reported as skipped, not broken.

Exit code 0 = no broken links; 1 = broken links found (each printed).
"""
import os
import re
import sys
import urllib.parse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LINK_RE = re.compile(r"\]\((<[^>]+>|[^)\s]+)(?:\s+\"[^\"]*\")?\)")


def main():
    total = broken = skipped = 0
    problems = []
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = [d for d in dirnames if d != ".git"]
        for name in filenames:
            if not name.endswith(".md"):
                continue
            path = os.path.join(dirpath, name)
            text = open(path, encoding="utf-8", errors="ignore").read()
            for m in LINK_RE.finditer(text):
                url = m.group(1).strip("<>")
                if re.match(r"^[a-z][a-z0-9+.-]*://|^mailto:|^#", url):
                    continue
                target = urllib.parse.unquote(url.split("#")[0])
                if not target:
                    continue
                total += 1
                resolved = os.path.normpath(os.path.join(dirpath, target))
                if os.path.commonpath([resolved, ROOT]) != ROOT:
                    skipped += 1  # GitHub-relative (e.g. ../../releases)
                    continue
                if not os.path.exists(resolved):
                    broken += 1
                    problems.append(
                        f"{os.path.relpath(path, ROOT)} -> {url}")
    for p in problems:
        print(f"BROKEN {p}")
    print(f"{total} relative links, {broken} broken, "
          f"{skipped} outside-repo (skipped)")
    return 1 if broken else 0


if __name__ == "__main__":
    sys.exit(main())
