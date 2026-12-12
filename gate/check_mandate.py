#!/usr/bin/env python3
"""Flag task-specific detail in a seat mandate (disqualifier on the Dark Factory event page).

Rebuilt from the published spec of the Starfield Labs mandate tutorial
(starfieldlabs.ai/ai-tutorials/write-agent-mandate-ai-hackathon-team, 7 Dec 2026): the tutorial
describes check_mandate.py but does not publish its source. Same contract: four kinds of task detail
(endpoint paths, HTTP status codes, field names in code, superlatives), the four exact section headings,
one finding per line as file:line: kind: text, exit 1 on any finding.
shortcut: our patterns are a reading of the spec, not the organisers' regexes; swap in theirs if they publish it.

Usage: python3 gate/check_mandate.py mandates/*.md   |   python3 gate/check_mandate.py --self-test
"""
import re
import sys

SECTIONS = ("## Owns", "## Picks up work", "## Passes work on", "## Says no when")
PATTERNS = (
    ("endpoint path", re.compile(r"(?<![\w.~])/[\w{}:-]+(?:/[\w{}:.-]*)*")),
    ("status code", re.compile(r"\bHTTP\s*[1-5]\d\d\b|\b[45]\d\d\s+error\b|\b[45]xx\b", re.I)),
    # a code span naming a field, file or identifier (snake_case, dotted, camelCase); role handles like `@Builder` pass
    ("field name in code", re.compile(r"`([A-Za-z_]\w*(?:[_.]\w+)+|[a-z]+[A-Z]\w*)`")),
    ("superlative", re.compile(r"\b(?:best|worst|fastest|slowest|greatest|biggest|largest|smallest|simplest|plainest"
                               r"|cleanest|safest|easiest|hardest|strongest|most|least|ever)\b", re.I)),
)


def check(path, text):
    out = []
    for n, line in enumerate(text.splitlines(), 1):
        for kind, rx in PATTERNS:
            out += [f"{path}:{n}: {kind}: {m.group(0)}" for m in rx.finditer(line)]
    heads = {l.strip() for l in text.splitlines()}
    out += [f"{path}:0: missing section: {s}" for s in SECTIONS if s not in heads]
    return out


def self_test():
    clean = "# Planner\n" + "".join(f"{s}\nPlain words. A file the job names, written as `@Builder` says.\n" for s in SECTIONS)
    assert check("c.md", clean) == [], check("c.md", clean)
    bad = clean + "Owns POST /v1/orders/{id} and `order_total`; on HTTP 500 the fastest, most robust fix ever.\n"
    kinds = [f.split(": ")[1] for f in check("b.md", bad)]
    assert kinds == ["endpoint path", "status code", "field name in code"] + ["superlative"] * 3, kinds
    assert any("missing section: ## Says no when" in f for f in check("m.md", "# X\n## Owns\n"))
    assert check("n.md", clean + "Serve 500 users from the current directory.\n") == []
    print("self-test ok")


if __name__ == "__main__":
    if sys.argv[1:] == ["--self-test"]:
        sys.exit(self_test())
    findings = [f for p in sys.argv[1:] for f in check(p, open(p, encoding="utf-8").read())]
    print("\n".join(findings + [f"checked {len(sys.argv) - 1} files, {len(findings)} findings"]))
    sys.exit(1 if findings else 0)
