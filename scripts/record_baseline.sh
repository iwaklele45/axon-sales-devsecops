#!/usr/bin/env bash
set -euo pipefail

mkdir -p reports/baseline

GIT_VER="$(git --version 2>/dev/null || echo 'not installed')"
PYTHON_VER="$(python3 --version 2>/dev/null || echo 'not installed')"
DOCKER_VER="$(docker --version 2>/dev/null || echo 'not installed')"
COMPOSE_VER="$(docker-compose --version 2>/dev/null || docker compose version 2>/dev/null || echo 'not installed')"
OPENSSL_VER="$(openssl version 2>/dev/null || echo 'not installed')"
SECURITY_OPTS="$(docker info --format '{{json .SecurityOptions}}' 2>/dev/null || echo '["docker-daemon-unavailable"]')"
BRANCH="$(git rev-parse --abbrev-ref HEAD 2>/dev/null || echo 'unknown')"
COMMIT="$(git rev-parse --short HEAD 2>/dev/null || echo 'none')"
TIMESTAMP="$(date -u +%Y-%m-%dT%H:%M:%SZ)"

cat > reports/baseline/environment.json <<EOF
{
  "recorded_at_utc": "${TIMESTAMP}",
  "git_branch": "${BRANCH}",
  "git_commit": "${COMMIT}",
  "os": "$(uname -srm)",
  "tools": {
    "git": "${GIT_VER}",
    "python": "${PYTHON_VER}",
    "docker": "${DOCKER_VER}",
    "compose": "${COMPOSE_VER}",
    "openssl": "${OPENSSL_VER}"
  },
  "docker_security_options": ${SECURITY_OPTS}
}
EOF

echo "Baseline saved to reports/baseline/environment.json"
