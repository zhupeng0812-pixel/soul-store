#!/usr/bin/env bash
set -euo pipefail

bash --version >/dev/null
curl --version >/dev/null
test "$(id -un)" = "node"
