"""Builder probe: one work item, one open-weight model on an OpenAI-compatible API, then the item's own test.

Usage: GROQ_API_KEY=... python3 builder_probe.py openai/gpt-oss-20b
Prints wall time, token counts and the pytest-free check result. No key is stored here.
"""
import json
import os
import re
import sys
import time
import urllib.request

BASE = os.environ.get("BUILDER_BASE", "https://api.groq.com/openai/v1")
KEY = os.environ.get("BUILDER_KEY") or os.environ["GROQ_API_KEY"]

ITEM = """Work item 1 of 1. Write a Python function `slugify(text: str) -> str`.
Rules: lowercase; strip accents (é -> e, ç -> c); every run of characters that are not a-z or 0-9 becomes one hyphen;
no leading or trailing hyphen; empty or symbol-only input returns "".
Reply with one ```python fenced block containing only the function and its imports."""

# The check the item states. Checker reads this output, not Builder's word.
CASES = [
    ("Olá, Mundo!", "ola-mundo"),
    ("  Ação  Rápida -- 2026 ", "acao-rapida-2026"),
    ("***", ""),
    ("", ""),
    ("Já_está", "ja-esta"),
    ("C++ e C#", "c-e-c"),
]


def ask(model: str) -> tuple[str, dict, float]:
    body = json.dumps({"model": model, "temperature": 0, "messages": [{"role": "user", "content": ITEM}]}).encode()
    req = urllib.request.Request(
        f"{BASE}/chat/completions",
        data=body,
        headers={"Authorization": f"Bearer {KEY}", "Content-Type": "application/json", "User-Agent": "builder-probe/1"},
    )
    t0 = time.monotonic()
    with urllib.request.urlopen(req, timeout=120) as r:
        data = json.load(r)
    return data["choices"][0]["message"]["content"], data.get("usage", {}), time.monotonic() - t0


def check(reply: str) -> list[str]:
    m = re.search(r"```python\n(.*?)```", reply, re.S)
    if not m:
        return ["no python block in reply"]
    ns: dict = {}
    exec(m.group(1), ns)  # shortcut: runs model code in-process; the factory's service runs it in a no-network container
    fails = []
    for given, want in CASES:
        got = ns["slugify"](given)
        if got != want:
            fails.append(f"slugify({given!r}) = {got!r}, want {want!r}")
    return fails


if __name__ == "__main__":
    model = sys.argv[1]
    reply, usage, secs = ask(model)
    fails = check(reply)
    print(f"model={model} wall={secs:.2f}s prompt={usage.get('prompt_tokens')} completion={usage.get('completion_tokens')}")
    print("PASSED" if not fails else "BLOCKED\n" + "\n".join(fails))
