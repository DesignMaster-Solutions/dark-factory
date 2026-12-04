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

Checker replies are one word. On this pair the local 1.5B was the model that separated the bug from the correct function, at 26.49 tokens/s. The 0.5B was faster and did not. Checker for kick-off is the local 1.5B file above. Builder is still an open-weight model through a free API. This run did not time a Builder-length reply on the 1.5B.

Nothing here is paid, and no API key lives in this repo.
