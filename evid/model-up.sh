#!/bin/sh
# Reminder watch: 0 = the model answers a five-token request within 15 s, 1 = not yet, 2 = no key.
model=${1:-nvidia/nemotron-3-ultra-550b-a55b}
key=${NVIDIA_API_KEY:-$(cld vault get env:NVIDIA_API_KEY 2>/dev/null)} || exit 2
[ -n "$key" ] || exit 2
code=$(curl -s -m 15 -o /dev/null -w '%{http_code}' https://integrate.api.nvidia.com/v1/chat/completions \
  -H "Authorization: Bearer $key" -H 'Content-Type: application/json' \
  -d "{\"model\":\"$model\",\"messages\":[{\"role\":\"user\",\"content\":\"Say ok\"}],\"max_tokens\":5}")
[ "$code" = 200 ]
