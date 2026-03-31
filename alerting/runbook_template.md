# Runbook: {{ Alert Name }}

## Alert Details
- **Alert:** {{ alert_name }}
- **Severity:** {{ severity }}
- **Service:** {{ service }}
- **Dashboard:** {{ dashboard_url }}

## Symptoms
- What does this alert indicate?
- What user-facing impact is expected?

## Investigation Steps

### 1. Verify the alert
```bash
# Check current metric value
curl -s 'http://prometheus:9090/api/v1/query?query={{ query }}' | jq .
```

### 2. Check related dashboards
- Open Grafana: {{ dashboard_url }}
- Check service golden signals
- Review recent deployments

### 3. Investigate root cause
```bash
# Check service logs
kubectl logs -l app={{ service }} --tail=100 -n {{ namespace }}

# Check pod status
kubectl get pods -l app={{ service }} -n {{ namespace }}

# Check node resources
kubectl top nodes
```

## Remediation

### Automatic remediation
- Is there an auto-scaling policy?
- Is there a circuit breaker?

### Manual remediation
1. Step 1: ...
2. Step 2: ...
3. Step 3: ...

## Escalation
- If not resolved within 15 minutes, escalate to {{ escalation_target }}
- If user-facing impact confirmed, create incident in PagerDuty

## Post-Incident
- Update this runbook with findings
- Create post-mortem document
- Track action items in JIRA
