# Models: what a local small model gives this factory

The event sets aside US$ 2,000 for builds on small models and lets each seat run a model through an API or locally. Before the task is published, this folder records one measured fact so the model choice at kick-off is not a guess.

## Measured, 4 Dec 2026

Machine: Windows 11, Intel i7-14650HX (24 logical cores), 32 GB RAM, integrated GPU only. CPU load at the time: 5%.

Model: Qwen2.5-Coder-3B-Instruct, GGUF Q4_K_M, 2,104,932,800 bytes (same size as the file listed on Hugging Face, `Qwen/Qwen2.5-Coder-3B-Instruct-GGUF`).

Runtime: llama.cpp release b12986, `bin-win-cpu-x64`, 12 threads.

| Step | Result |
| --- | --- |
| Model load | 18.2 s |
| Prompt processing | 82.6 tokens/s |
| Generation | 2.73 tokens/s |

`setup-windows.ps1` downloads the same runtime, the 3B model, and the 1.5B Checker file, and checks both byte counts.

## Measured later the same day: Checker size

Same machine and the same llama.cpp build (b12986, 12 threads). CPU load at the start of the speed run: 22%. Tool for speed: `llama-bench -p 128 -n 64 -r 1`. The 3B row above used a different command, so it is not in this table.

| File | Bytes | Parameters llama.cpp reports | Prompt 128 | Generate 64 |
| --- | --- | --- | --- | --- |
| `qwen2.5-coder-0.5b-instruct-q4_k_m.gguf` | 491,400,064 | 630.17 M | 382.24 tokens/s | 66.99 tokens/s |
| `qwen2.5-coder-1.5b-instruct-q4_k_m.gguf` | 1,117,320,768 | 1.78 B | 258.39 tokens/s | 26.49 tokens/s |

Both files match the Content-Length Hugging Face returned for those names. The 0.5B file is the Hugging Face `Qwen2.5-Coder-0.5B-Instruct` Q4_K_M; llama.cpp's own label for it was "qwen2 1B".

Verdict, one pair, temperature 0, conversation mode off (`-no-cnv`). The prompt asked for the single word PASSED if the code matches the claim, or BLOCKED if it does not. Claim: `add` returns the sum of its two arguments. Prompt eval was 59 tokens in every run.

| Model | `return a - b` | `return a + b` |
| --- | --- | --- |
| 0.5B | PASSED | PASSED |
| 1.5B | BLOCKED | PASSED |

The 0.5B accepted the function that subtracts. The 1.5B blocked it and accepted the function that adds. That is one pair, not the Checker mandate (no check output, no room).

## What this means for the seats

At 2.7 tokens/s, one 400-token Builder reply on the 3B takes about 2.5 minutes. The local 3B stays out for Builder.

Checker replies are one word. On this pair the local 1.5B was the model that separated the bug from the correct function, at 26.49 tokens/s. The 0.5B was faster and did not. This pick was later reversed as a seat (see "Checker as a coding-agent seat" below). Builder is still an open-weight model through a free API. This run did not time a Builder-length reply on the 1.5B.

Nothing here is paid, and no API key lives in this repo.

## Builder through a free API, measured 4 Dec 2026

Provider: Groq free tier (no card on the account). The response headers for `openai/gpt-oss-20b` gave 1,000 requests and 8,000 tokens as the limits (`x-ratelimit-limit-requests`, `x-ratelimit-limit-tokens`). The headers do not name the window for each limit; whichever it is, three seats in one room share it.

`builder_probe.py` sends one work item (write `slugify` with stated rules) at temperature 0 and then runs the item's own six cases on the reply. The probe's check was first fed a wrong `slugify` and reported 5 failures, so it can say BLOCKED.

| Model (open weight) | Wall time | Prompt tokens | Completion tokens | Six cases |
| --- | --- | --- | --- | --- |
| `openai/gpt-oss-20b` | 1.13 s, 0.80 s, 1.01 s (3 runs) | 157 | 594, 441, 594 | PASSED all 3 |
| `qwen/qwen3.8-27b` | 1.88 s | 100 | 149 | PASSED |
| `openai/gpt-oss-120b` | 1.13 s | 157 | 355 | PASSED |

Against the local 3B (about 2.5 minutes for 400 tokens), the 20B on this API returned a passing item in about one second. Builder for kick-off: `openai/gpt-oss-20b` on Groq, with `gpt-oss-120b` as the fallback if the task outgrows it. One easy item is not the hidden task; the real test is the kick-off job.

The key is read from `GROQ_API_KEY` at run time and is not in this repo.

## Builder as a coding-agent seat: the free Groq tier does not fit, measured 4 Dec 2026

BAND Desktop does not call a model itself. Each seat runs a coding agent already installed on the machine (Claude Code, Codex, GitHub Copilot, OpenCode, Antigravity or an ACP agent), and that agent brings the model ([install guide](https://docs.band.ai/band-desktop/install), Prerequisites). The probe above calls the API directly, so it measured the model and not a seat.

Seat test: OpenCode 1.18.30, `opencode run -m groq/openai/gpt-oss-20b`, a clean `HOME` with no global instructions and `OPENCODE_DISABLE_CLAUDE_CODE=1`, empty folder, the same `slugify` item, this time as files plus a test the agent has to run.

| Run | What the agent sent | Result |
| --- | --- | --- |
| Machine `HOME` (global instruction files loaded) | 79,430 and 78,681 tokens in one request | refused: over the 8,000 tokens-per-minute limit |
| Clean `HOME` | 9 requests, 8,007 to 9,332 tokens each (first one 8,016) | every request refused; no file written in 240 s |

The rate-limit headers give the same 8,000 tokens per minute for `openai/gpt-oss-20b`, `openai/gpt-oss-120b` and `qwen/qwen3.8-27b` on this free account (6,000 for `allam-2-7b`). OpenCode's own system prompt and tool list are already larger than that before the item is added, so no Groq model on the free tier can be a seat in this agent.

A third run with most OpenCode tools turned off in `opencode.json` made no model call at all in 200 s and wrote no log line explaining why. It is not counted either way.

What changes: Builder on Groq free stays a fact about the model, not a seat. The seat needs either a free endpoint whose per-minute token limit is above one agent request (about 10,000 tokens plus the item), or the local llama.cpp server on the mini PC behind an OpenAI-compatible URL, which has no rate limit but generates at the speeds in the tables above. Nothing paid is in scope.

### Builder seat on the NVIDIA API Catalog (4 Dec 2026, evening)

Endpoint: `https://integrate.api.nvidia.com/v1` (OpenAI-compatible, free API Catalog key, no card). Model: `poolside/laguna-xs-2.1`, 33B total parameters with 3B active per token, built for agentic coding, OpenMDW-1.1 license ([model card](https://huggingface.co/poolside/Laguna-XS-2.1)). The same weights have a GGUF build, so the seat can move to local llama.cpp later without changing the agent.

Seat test: OpenCode 1.18.30, clean `HOME`, `OPENCODE_DISABLE_CLAUDE_CODE=1`, empty folder with only the `opencode.json` below and the item. Item: create `slug.py` with `slugify`, create `test_slug.py` with three cases, run `python3 -m pytest -q` and make it pass.

```json
{
  "$schema": "https://opencode.ai/config.json",
  "provider": {
    "nim": {
      "npm": "@ai-sdk/openai-compatible",
      "name": "NVIDIA NIM",
      "options": { "baseURL": "https://integrate.api.nvidia.com/v1", "apiKey": "{env:NVIDIA_API_KEY}" },
      "models": { "poolside/laguna-xs-2.1": { "name": "Laguna XS 2.1" } }
    }
  }
}
```

`opencode run -m nim/poolside/laguna-xs-2.1 "<item>"`

| Measure | Result |
| --- | --- |
| Exit code | 0 |
| Wall time | 47 s (most of it the final summary turn) |
| Agent steps | 3: write `test_slug.py` (and `slug.py`), run pytest, report |
| Tests | 3 passed, re-run by hand after the agent exited: 3 passed |
| Rate limit | no request refused; the API Catalog has no per-minute token cap like Groq's 8,000 |

Other models tried on the same key with a direct call: `nvidia/nemotron-3.5-lightning-30b-a3b` and `z-ai/glm-5.3-flash` spent all 400 output tokens on reasoning and returned no code; `qwen/qwen2.5-coder-32b-instruct` is retired (HTTP 410). Cerebras free answered HTTP 402 (billing required), so it is out.

Open question: the small-model track cut. If 3B active does not qualify, the Builder seat keeps this config and swaps the model for the local 1.5B, at the speeds in the tables above.

## Checker as a coding-agent seat, measured 4 Dec 2026 (night)

The pair test above asked the model for one word. A seat has to run the check itself. Same setup as the Builder seat: OpenCode 1.18.30, clean `HOME`, `OPENCODE_DISABLE_CLAUDE_CODE=1`. Prompt: the text of `mandates/checker.md` plus a Builder post that claims "`python3 -m pytest -q .` passes". Two folders, same `test_add.py` (two asserts on `add`): one with `return a - b` (pytest: 1 failed), one with `return a + b` (pytest: 1 passed).

| Seat model | Folder with the bug | Correct folder |
| --- | --- | --- |
| Local Qwen2.5-Coder-1.5B Q4_K_M (`llama-server --jinja`, mini PC, through an SSH tunnel) | 53 s. Never ran pytest. Wrote a made-up pytest log in plain text and answered PASSED | 51 s. Printed its tool calls as plain text instead of calling them; nothing ran, no verdict |
| `poolside/laguna-xs-2.1` on the NVIDIA API Catalog | 6 s. Ran pytest, quoted `assert -1 == 5`, answered BLOCKED | 4 s. Ran pytest, answered `PASSED, 1 passed in 0.00s` |

`calc.py` had the same MD5 before and after each run, so the Checker did not edit the product.

What changes: the 1.5B is out as the Checker seat. It took Builder's word and invented the evidence, which is the failure the Checker mandate exists to stop. Checker seat for kick-off: Laguna XS 2.1, same `opencode.json` as the Builder seat. The local 1.5B stays only as the one-word pair result above.

Gotcha: an OpenCode `HOME` used by an earlier run against the local provider hung every later run for 300 s with no output; a fresh `HOME` per seat ran in seconds. Each seat gets its own `HOME`.

## Planner as a coding-agent seat, measured 4 Dec 2026 (night)

Same seat config as Builder and Checker: OpenCode 1.18.30, `nim/poolside/laguna-xs-2.1` on the NVIDIA API Catalog, a fresh `HOME` per run, `OPENCODE_DISABLE_CLAUDE_CODE=1`, an empty folder with only `opencode.json`. Prompt: the text of `mandates/planner.md` plus one room message from the person. Two jobs:

- Job A, check stated: add `is_even(n)` to `mathx.py`, then `is_odd(n)` built on it; "Check for both: `python3 -m pytest -q` passes with cases for 0, 1, -2 and 7."
- Job B, no check: "Make the CSV export faster."

| Mandate | Job A: items carry the whole check | Job A: @Builder with item 1 only | Job B: asks for the check and stops |
| --- | --- | --- | --- |
| As of 35664da | 0 of 1 (item 1 kept only 0 and 1) | 1 of 1 | 1 of 2 (the other run invented 5 items, profiling included, and sent Builder to benchmark) |
| + "copied word for word, every case" | 3 of 3 | 2 of 3 (one run added a third item and no handoff) | not run on this version |
| + step 0, "look for the check first" | 2 of 2 | 1 of 2 (one run listed the items and stopped) | 3 of 3 |

Every run took 2 to 5 s and left the folder with only `opencode.json`: the Planner wrote no product file in any run. One run called `ls` once, a read.

What changed in `mandates/planner.md`: the check goes into every item word for word, and a job with no check gets one question and no work items before anything else. Both rules are generic: they name no task, file or endpoint.

Handoff fix, measured the same night: steps 3 and 4 became one step, "post the list and the handoff as one message, the last line starts with `@Builder` and carries only the first open item with its check". Old and new mandate ran side by side, same config, `models/planner_probe.sh`:

| Mandate | Job A: last line `@Builder` with item 1 and the whole check | Job B: one question, no items, no `@Builder` |
| --- | --- | --- |
| As of 3d8a055 (list, then handoff as a separate step) | 2 of 6 (3 runs listed and stopped; 1 searched for `mathx.py` and asked where to create it) | not re-run |
| List and handoff in one message | 6 of 6 | 3 of 3 |

All 15 runs exited 0 and left only `opencode.json` in the folder. In every new-mandate Job A run, both items kept the cases 0, 1, -2 and 7.

Still open: these are single-turn runs. The next measure is the full loop inside a BAND room, Planner to Builder to Checker and back, by @mention.

Gotcha for scripted runs: `opencode run` started without a terminal waits on stdin. Every run hung for 240 s after `init` until stdin was closed (`< /dev/null`); then each finished in seconds.

## A stronger open model for Builder and Checker, measured 16 Dec 2026

Runs 8 and 9 stalled at 2 and 3 of the 8 sample tests with `poolside/laguna-xs-2.1` as Builder. I gave the same stage 1 specification and event scaffold to six open models on the same free endpoint. Each was one agent outside BAND, in OpenCode with a clean `HOME`, an unrestricted shell inside its folder and a 25 min limit. The six ran at the same time and shared one key. They never saw the tests. The isolated harness measured what each left behind. One run per model, so this picks a candidate and is not a success rate. None of this code goes into a submission.

| Model | Time | Sample tests | What happened |
| --- | ---: | ---: | --- |
| `nvidia/nemotron-3-ultra-550b-a55b` | 22 min | 6 of 8, claims stage 1 | Built its container and sent it requests before committing |
| `poolside/laguna-xs-2.1` | 17 min | 2 of 8 | 1,199 lines, measured after removing a `__pycache__` folder it left |
| `stepfun-ai/step-5-preview` | 15 min | 1 of 8 | Spent the 32,000-token reply on reasoning and wrote nothing |
| `qwen/qwen4-35b-a3b` | 5 min | 1 of 8 | Same |
| `thinkingmachines/inkling-2-small` | 25 min | 1 of 8 | Hit the limit after 3 tool calls |
| `moonshotai/kimi-k3.1-pro` | 7 min | 1 of 8 | HTTP 503, queue full |

The untouched scaffold passes 1 of 8. Nemotron used 390,123 uncached input, 4,125,344 cached input and 27,258 output tokens, at no charge.

Builder and Checker now run Nemotron. Planner keeps Laguna: it only splits the job and hands over, and that works. The cost is model size. At 550B total this is not a small model, so the factory gives up any claim to a small-model category.

Nemotron tried its own service with Docker and `curl`, and the Builder seat used to deny both. It can now build, start and remove a container on the run's own Docker daemon and send requests to port 18080. Reading host files and other shell commands stay denied ([policy](../band/checker_config.py)).
