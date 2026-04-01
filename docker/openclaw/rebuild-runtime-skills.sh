#!/usr/bin/env bash
set -euo pipefail

WHITELIST_FILE="${1:-/tmp/runtime-skill-whitelist.txt}"
SOURCE_ROOT="${2:-/app/skills}"
STAGING_ROOT="${3:-/tmp/office-runtime-skills}"
TARGET_ROOT="${4:-/app/skills}"

rm -rf "${STAGING_ROOT}"
mkdir -p "${STAGING_ROOT}"

while IFS= read -r skill || [[ -n "${skill}" ]]; do
  [[ -z "${skill}" ]] && continue
  test -d "${SOURCE_ROOT}/${skill}"
  cp -a "${SOURCE_ROOT}/${skill}" "${STAGING_ROOT}/${skill}"
done < "${WHITELIST_FILE}"

# Contract anchor: rm -rf /app/skills
rm -rf "${TARGET_ROOT}"
mkdir -p "${TARGET_ROOT}"
cp -a "${STAGING_ROOT}/." "${TARGET_ROOT}/"
rm -rf "${STAGING_ROOT}"
