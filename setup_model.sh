#!/usr/bin/env bash
# Pinned, public, official CPU runtime and Apache-2.0 Qwen weights.
set -euo pipefail
cd -- "$(dirname -- "$0")"
mkdir -p .local-model
cd .local-model
runtime='llama.tar.gz'
weights='qwen2.5-1.5b-instruct-q4_k_m.gguf'
runtime_sha='951bc946345dbd7a290e7eef5ef73bb9179bc305dbcb82f520fadd76ded4915d'
weights_sha='6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e'
fetch() {
    local file="$1" expected="$2" url="$3"
    if [[ ! -f "$file" ]]; then
        curl -fL --retry 2 --connect-timeout 30 "$url" -o "${file}.part"
        printf '%s  %s\n' "$expected" "${file}.part" | sha256sum -c -
        mv -- "${file}.part" "$file"
    else
        printf '%s  %s\n' "$expected" "$file" | sha256sum -c -
    fi
}
fetch "$runtime" "$runtime_sha" 'https://github.com/ggml-org/llama.cpp/releases/download/b13725/llama-b13725-bin-ubuntu-x64.tar.gz'
[ -x llama-b13725/llama-server ] || tar -xzf "$runtime"
fetch "$weights" "$weights_sha" 'https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF/resolve/91cad51170dc346986eccefdc2dd33a9da36ead9/qwen2.5-1.5b-instruct-q4_k_m.gguf'
printf '%s\n' 'Verified CPU runtime and GGUF. Run python model.py for a real two-prompt smoke test.'
