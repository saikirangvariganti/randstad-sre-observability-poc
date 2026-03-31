# SRE Observability Platform POC

End-to-end observability platform demonstrating Prometheus monitoring, Grafana dashboards, ELK Stack log aggregation, Kafka data pipelines, Terraform infrastructure provisioning, and Ansible deployment automation.

## Architecture

```
                    +------------------+
                    |   Grafana        |
                    |   Dashboards     |
                    +--------+---------+
                             |
              +--------------+--------------+
              |                             |
    +---------v---------+       +-----------v-----------+
    |   Prometheus       |       |   Elasticsearch       |
    |   (Metrics)        |       |   (Logs)              |
    +---+----------+----+       +-----+------------+----+
        |          |                  |            |
        |   +------v------+   +------v------+     |
        |   | Recording   |   | Logstash    |     |
        |   | Rules       |   | Pipelines   |     |
        |   +-------------+   +------+------+     |
        |                            |            |
    +---v-----------+        +-------v-------+    |
    | Alert Manager |        | Kafka         |    |
    | + PagerDuty   |        | (Data Pipeline)|   |
    +---------------+        +---------------+    |
                                                  |
                             +--------------------v---+
                             | Kibana Dashboards      |
                             +------------------------+
```

## Components

### Prometheus (`prometheus/`)
- **Recording rules** for SRE golden signals (latency, traffic, errors, saturation)
- **Alerting rules** with SLO burn-rate calculations
- **Federation** configuration for multi-cluster monitoring
- **prometheus.yml** main configuration

### Grafana (`grafana/`)
- **SRE Golden Signals** dashboard (latency, traffic, errors, saturation)
- **SLO Burn Rate** dashboard with error budget tracking

### ELK Stack (`elk/`)
- **Elasticsearch** index templates with ILM (hot-warm-cold)
- **Logstash** pipelines for structured log ingestion
- **Kibana** dashboard exports for log analysis

### Kafka (`kafka/`)
- **Producer** for observability event ingestion (Python)
- **Consumer** for ETL to Elasticsearch and Prometheus remote-write (Python)

### Terraform (`terraform/`)
- Modular IaC for Prometheus, Grafana, Elasticsearch, and Kafka infrastructure
- Environment-based configuration (dev/staging/prod)

### Ansible (`ansible/`)
- Playbooks for monitoring stack deployment
- Roles for node-exporter, Filebeat, and Kafka agent installation

### Alerting (`alerting/`)
- PagerDuty and OpsGenie integration patterns
- Escalation policy definitions
- Runbook templates

## Testing

```bash
# Run all tests
python -m pytest tests/ -v

# Unit tests only
python -m pytest tests/unit/ -v

# Integration tests only
python -m pytest tests/integration/ -v
```

## Requirements

- Python 3.9+
- pytest
- pyyaml
- jsonschema

## Tech Stack

Prometheus, Grafana, Elasticsearch, Logstash, Kibana, Kafka, Terraform, Ansible, Python, Bash, Linux, PagerDuty, OpsGenie
