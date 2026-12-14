#!/usr/bin/env bash
# Download the evidence bundle of a GitHub Actions run and build an index.
#
# Usage:
#   ./scripts/collect_evidence.sh                 # latest run on the current branch
#   ./scripts/collect_evidence.sh <run-id>        # specific run
#   ./scripts/collect_evidence.sh <run-id> <dir>  # custom destination
set -euo pipefail

RUN_ID="${1:-}"
DEST="${2:-evidence}"

if ! command -v gh >/dev/null 2>&1; then
  echo "error: GitHub CLI (gh) is required. Install it or download artifacts from the Actions UI." >&2
  exit 1
fi

if [ -z "${RUN_ID}" ]; then
  RUN_ID="$(gh run list --limit 1 --json databaseId --jq '.[0].databaseId')"
  echo "Using latest run: ${RUN_ID}"
fi

TARGET="${DEST}/${RUN_ID}"
mkdir -p "${TARGET}"
gh run download "${RUN_ID}" --dir "${TARGET}"

INDEX="${TARGET}/index.md"
{
  echo "# Evidence bundle — run ${RUN_ID}"
  echo
  echo "Downloaded: $(date -u +%Y-%m-%dT%H:%M:%SZ)"
  echo
  echo "| Artifact | Files |"
  echo "| --- | --- |"
  for artifact in "${TARGET}"/*/; do
    [ -d "${artifact}" ] || continue
    name="$(basename "${artifact}")"
    count="$(find "${artifact}" -type f | wc -l | tr -d ' ')"
    echo "| \`${name}\` | ${count} |"
  done
  echo
  echo "## Gate decision"
  echo
  decision="$(find "${TARGET}" -name decision.json -print -quit)"
  if [ -n "${decision}" ]; then
    echo '```json'
    cat "${decision}"
    echo '```'
  else
    echo "_decision.json not found in this bundle._"
  fi
  echo
  echo "## Release manifest"
  echo
  manifest="$(find "${TARGET}" -name release-manifest.json -print -quit)"
  if [ -n "${manifest}" ]; then
    echo '```json'
    cat "${manifest}"
    echo '```'
  else
    echo "_release-manifest.json not found (expected on pull_request runs)._"
  fi
} > "${INDEX}"

echo "Evidence written to ${TARGET}"
echo "Index: ${INDEX}"
