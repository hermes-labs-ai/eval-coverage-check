#!/usr/bin/env bash
# Run the native probe against an isolated checkout of the reviewed release.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
git clone --quiet --depth 1 --branch v0.42.2 https://github.com/microsoft/waza.git "$work/waza"
cd "$work/waza"
test "$(git rev-parse HEAD)" = 0d704971cf3eb0bd9d9092bf1f5067dbc4b9ca3f
guard=$(RUNNER_TEMP="$work" RUNNER_OS="" bash .github/scripts/go_offline_env.sh)
while IFS= read -r setting; do export "$setting"; done <<< "$guard"
mkdir probe
cp "$here/probe.go" probe/
CGO_ENABLED=0 go run -mod=readonly ./probe > "$work/result.json"
test ! -e "$COPILOT_CLI_PATH.invoked"
diff -u "$here/result.json" "$work/result.json"
echo 'All seven pairs and both compatibility checks matched.'
