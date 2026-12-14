#!/usr/bin/env bash
set -euo pipefail

BASE_URL="${1:-http://127.0.0.1:8000}"
mkdir -p reports/operate

echo "1. Checking /health..."
HEALTH_JSON="$(curl -fsS "${BASE_URL}/health")"
echo "${HEALTH_JSON}"

echo "2. Checking /ready (MySQL connectivity)..."
READY_JSON="$(curl -fsS "${BASE_URL}/ready")"
echo "${READY_JSON}"

echo "3. Checking security response headers..."
HEADERS="$(curl -fsSD - -o /dev/null "${BASE_URL}/health")"
echo "${HEADERS}" | grep -qi "X-Content-Type-Options: nosniff"
echo "${HEADERS}" | grep -qi "X-Frame-Options: DENY"
echo "${HEADERS}" | grep -qi "Content-Security-Policy:"

echo "4. Checking Prometheus /metrics endpoint..."
METRICS_SAMPLE="$(curl -fsS "${BASE_URL}/metrics" | grep -E "^axon_http_requests_total" | head -n 5 || true)"

cat > reports/operate/runtime-check.json <<EOF
{
  "checked_at_utc": "$(date -u +%Y-%m-%dT%H:%M:%SZ)",
  "target": "${BASE_URL}",
  "health": ${HEALTH_JSON},
  "ready": ${READY_JSON},
  "security_headers_verified": true,
  "metrics_sample_present": $([ -n "${METRICS_SAMPLE}" ] && echo "true" || echo "false")
}
EOF

echo "Operate verification saved to reports/operate/runtime-check.json"
