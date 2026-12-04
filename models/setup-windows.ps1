$d = "C:\tools\llama"
New-Item -ItemType Directory -Force $d | Out-Null
if (-not (Test-Path "$d\llama-server.exe")) {
  curl.exe -sSL -o "$d\llama.zip" https://github.com/ggml-org/llama.cpp/releases/download/b12986/llama-b12986-bin-win-cpu-x64.zip
  Expand-Archive -Force "$d\llama.zip" $d
}
$m = "$d\qwen2.5-coder-3b-q4km.gguf"
if (-not (Test-Path $m) -or (Get-Item $m).Length -ne 2104932800) {
  curl.exe -sSL -o $m https://huggingface.co/Qwen/Qwen2.5-Coder-3B-Instruct-GGUF/resolve/main/qwen2.5-coder-3b-instruct-q4_k_m.gguf
}
$c = "$d\qwen2.5-coder-1.5b-q4km.gguf"
if (-not (Test-Path $c) -or (Get-Item $c).Length -ne 1117320768) {
  curl.exe -sSL -o $c https://huggingface.co/Qwen/Qwen2.5-Coder-1.5B-Instruct-GGUF/resolve/main/qwen2.5-coder-1.5b-instruct-q4_k_m.gguf
}
"3B bytes: " + (Get-Item $m).Length
"1.5B bytes: " + (Get-Item $c).Length
(Get-FileHash $m -Algorithm SHA256).Hash
& "$d\llama-server.exe" --version 2>&1 | Select-Object -First 2
