#!/bin/sh
set -eu

sendto="${1:-demo}"
subject="${2:-}"
message="${3:-}"

event_id="$(printf '%s' "$subject" | cut -d'|' -f1)"
host="$(printf '%s' "$subject" | cut -d'|' -f2)"
event_name="$(printf '%s' "$subject" | cut -d'|' -f3-)"

set -- \
  --network zabbix-llm-summary-demo_default \
  -e DEMO_ZABBIX_API_URL="${DEMO_ZABBIX_API_URL:-http://zabbix-web:8080/api_jsonrpc.php}" \
  -e DEMO_ZABBIX_API_USER="${DEMO_ZABBIX_API_USER:-Admin}" \
  -e DEMO_ZABBIX_API_PASSWORD="${DEMO_ZABBIX_API_PASSWORD:-zabbix}" \
  -e DEMO_SSH_USER="${DEMO_SSH_USER:-demo}" \
  -e DEMO_SSH_PASSWORD="${DEMO_SSH_PASSWORD:-demo}" \
  -e CODEX_MODEL="${CODEX_MODEL:-}" \
  -e CODEX_REASONING_EFFORT="${CODEX_REASONING_EFFORT:-xhigh}" \
  zabbix-llm-summary-demo-ai-runner:local

if [ -n "${DEMO_CODEX_HOME:-}" ]; then
  set -- -v "${DEMO_CODEX_HOME}:/root/.codex" "$@"
fi

docker run -d --rm \
  --label zabbix-llm-summary-demo.async-summary=1 \
  "$@" \
  "$event_id" "$host" "$event_name" "$message" "$sendto" >/dev/null
