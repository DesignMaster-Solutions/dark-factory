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

`setup-windows.ps1` downloads the same runtime and model, so the numbers can be checked again.

## What this means for the seats

At 2.7 tokens/s, one 400-token Builder reply takes about 2.5 minutes, and three seats on one CPU share that. A plan, build, check loop with a few BLOCKED rounds would not fit the event week on this machine.

So the local CPU path is out for all three seats. What stays open for kick-off:

- An open-weight model through a free API tier, for the seat that writes the most (Builder).
- A smaller local model (0.5B to 1.5B) only for Checker, whose replies are short verdicts. Not measured yet.

Nothing here is paid, and no API key lives in this repo.
