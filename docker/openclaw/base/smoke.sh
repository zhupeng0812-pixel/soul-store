#!/usr/bin/env bash
set -euo pipefail

bash --version >/dev/null
curl --version >/dev/null
test -d /app/skills/summarize
test -f /app/skills/summarize/_meta.json
grep -q 'steipete/tap/summarize' /app/skills/summarize/SKILL.md
test -f /app/plugins/metaso/openclaw.plugin.json
openclaw plugins list --json | grep -q '"metaso"'
test "$(id -un)" = "node"
