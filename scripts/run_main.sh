#!/usr/bin/env bash
# Run the main grid one model at a time, logging machine power for each block.
# Resumable: finished episodes are skipped.
set -euo pipefail
cd "$(dirname "$0")/.."
PY=${PY:-.venv/bin/python}
export PYTHONPATH=src
POWER=results/main/power.csv
MODELS=("${@:-}")
[[ -z "${MODELS[0]}" ]] && MODELS=(qwen3:4b-instruct ministral-3:8b qwen3:14b)
mkdir -p results/main

if ! grep -q ',idle$' "$POWER" 2>/dev/null; then
  for m in $(ollama ps | awk 'NR>1{print $1}'); do ollama stop "$m"; done
  "$PY" -m partialdata.power --out "$POWER" --label idle --seconds 300
fi
for model in "${MODELS[@]}"; do
  "$PY" -m partialdata.power --out "$POWER" --label "$model" &
  logger=$!
  trap 'kill "$logger" 2>/dev/null || true' EXIT
  caffeinate -i "$PY" -m partialdata.experiment --models "$model"
  kill "$logger"
  ollama stop "$model"
done
