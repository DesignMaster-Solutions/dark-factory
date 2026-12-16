"""OpenCode provider config with the models the mandates name. usage: models_config.py <mandates dir>"""
import json
import re
import sys
from pathlib import Path


def model(mandate: str) -> str:
    """The model id on the mandate's Model: line, the same line the event check and the judges read."""
    found = re.search(r"^Model: (\S+)$", mandate, re.M)
    if not found:
        raise SystemExit("mandate has no Model: line")
    return found.group(1)


if __name__ == "__main__":
    ids = sorted({model(f.read_text()) for f in Path(sys.argv[1]).glob("*.md")})
    print(json.dumps({"$schema": "https://opencode.ai/config.json", "provider": {"nim": {
        "npm": "@ai-sdk/openai-compatible", "name": "NVIDIA NIM",
        "options": {"baseURL": "https://integrate.api.nvidia.com/v1", "apiKey": "{env:NVIDIA_API_KEY}"},
        "models": {i: {"name": i} for i in ids}}}}))
