#!/bin/sh
# Run once in a new directory. The replay itself needs no network.
set -eu
work=${1:?pass a new directory outside the checkout}
mkdir -m 700 "$work"
python3.12 -m venv "$work/venv"
"$work/venv/bin/python" -m pip install lintlang==1.0.1 hermes-rubric==1.2.3 eval-coverage-check==0.4.2 PyYAML==6.0.3
for version in 0.128.0 0.127.0; do
  npm install --prefix "$work/$version" --ignore-scripts --no-audit --no-fund "promptfoo@$version"
done
mkdir -p "$work/lintlang/prompts" "$work/hermes-rubric"
base=https://raw.githubusercontent.com/hermes-labs-ai
lint=$base/lintlang/119436197a1e12bf96712df40a1db1d34d33b29f/examples/promptfoo
rubric=$base/hermes-rubric/ab6b945636951adac7defddb93cf1c3e0c380ad9/examples/promptfoo
for name in prompts/support-triage.json promptfooconfig.yaml; do
  curl -fsS --max-time 30 "$lint/$name" -o "$work/lintlang/$name"
done
for name in promptfooconfig.yaml hermes_assert.py replay_backend.py; do
  curl -fsS --max-time 30 "$rubric/$name" -o "$work/hermes-rubric/$name"
done
