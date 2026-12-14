#!/usr/bin/env bash
# Create a local .env with generated passwords from .env.example.
# Existing .env files are never overwritten.
set -euo pipefail

ENV_FILE="${1:-.env}"
EXAMPLE_FILE=".env.example"

if [ -f "${ENV_FILE}" ]; then
  echo "${ENV_FILE} already exists; leaving it untouched."
  exit 0
fi

if [ ! -f "${EXAMPLE_FILE}" ]; then
  echo "error: ${EXAMPLE_FILE} not found" >&2
  exit 1
fi

generate_secret() {
  if command -v openssl >/dev/null 2>&1; then
    openssl rand -hex 16
  else
    python3 -c 'import secrets; print(secrets.token_hex(16))'
  fi
}

ROOT_PASSWORD="$(generate_secret)"
APP_PASSWORD="$(generate_secret)"
GRAFANA_PASSWORD="$(generate_secret)"

sed \
  -e "s|^MYSQL_ROOT_PASSWORD=.*|MYSQL_ROOT_PASSWORD=${ROOT_PASSWORD}|" \
  -e "s|^MYSQL_PASSWORD=.*|MYSQL_PASSWORD=${APP_PASSWORD}|" \
  -e "s|^GF_SECURITY_ADMIN_PASSWORD=.*|GF_SECURITY_ADMIN_PASSWORD=${GRAFANA_PASSWORD}|" \
  "${EXAMPLE_FILE}" > "${ENV_FILE}"

chmod 600 "${ENV_FILE}"

echo "Created ${ENV_FILE} with generated local passwords."
echo "The file is gitignored and must not be committed."
