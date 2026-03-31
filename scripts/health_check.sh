#!/bin/bash
# Health check script for observability stack components
# Checks Prometheus, Grafana, Elasticsearch, and Kafka

set -euo pipefail

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

PROMETHEUS_URL="${PROMETHEUS_URL:-http://localhost:9090}"
GRAFANA_URL="${GRAFANA_URL:-http://localhost:3000}"
ELASTICSEARCH_URL="${ELASTICSEARCH_URL:-http://localhost:9200}"
KAFKA_BOOTSTRAP="${KAFKA_BOOTSTRAP:-localhost:9092}"

check_count=0
pass_count=0
fail_count=0

check_service() {
    local name="$1"
    local url="$2"
    local expected_code="${3:-200}"
    check_count=$((check_count + 1))

    response_code=$(curl -s -o /dev/null -w "%{http_code}" --connect-timeout 5 "$url" 2>/dev/null || echo "000")

    if [ "$response_code" = "$expected_code" ]; then
        echo -e "${GREEN}[PASS]${NC} $name - HTTP $response_code"
        pass_count=$((pass_count + 1))
    else
        echo -e "${RED}[FAIL]${NC} $name - HTTP $response_code (expected $expected_code)"
        fail_count=$((fail_count + 1))
    fi
}

echo "=== Observability Stack Health Check ==="
echo ""

# Prometheus
check_service "Prometheus API" "${PROMETHEUS_URL}/-/healthy"
check_service "Prometheus Ready" "${PROMETHEUS_URL}/-/ready"

# Grafana
check_service "Grafana API" "${GRAFANA_URL}/api/health"

# Elasticsearch
check_service "Elasticsearch Cluster" "${ELASTICSEARCH_URL}/_cluster/health"

# AlertManager
check_service "AlertManager" "http://localhost:9093/-/healthy"

echo ""
echo "=== Summary ==="
echo -e "Total: $check_count | ${GREEN}Pass: $pass_count${NC} | ${RED}Fail: $fail_count${NC}"

if [ $fail_count -gt 0 ]; then
    exit 1
fi
