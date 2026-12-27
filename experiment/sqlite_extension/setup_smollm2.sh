#!/usr/bin/env bash
# Second model only; use ../setup_model.sh separately for the pinned runtime.
set -euo pipefail
cd -- "$(dirname -- "$0")/.."
mkdir -p .local-model/smollm2
cd .local-model/smollm2
weights='smollm2-1.7b-instruct-q4_k_m.gguf'
sha='decd2598bc2c8ed08c19adc3c8fdd461ee19ed5708679d1c54ef54a5a30d4f33'
url='https://huggingface.co/HuggingFaceTB/SmolLM2-1.7B-Instruct-GGUF/resolve/2d4a76a30b4af41ecd395c35725ac11688d4cfe4/smollm2-1.7b-instruct-q4_k_m.gguf'
if [[ ! -f "$weights" ]]; then
  curl -fL --retry 2 --connect-timeout 30 "$url" -o "$weights.part"
  printf '%s  %s\n' "$sha" "$weights.part" | sha256sum -c -
  mv -- "$weights.part" "$weights"
else
  printf '%s  %s\n' "$sha" "$weights" | sha256sum -c -
fi
printf '%s\n' 'Verified SmolLM2 second-model GGUF (Apache-2.0). No inference executed.'
