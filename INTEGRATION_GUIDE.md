# Integration Guide: AI-Driven Incident Triage System

## Overview

This comprehensive guide covers the integration of all components in the Intelligent Incident Manager system:

1. **Alert Correlation & Noise Reduction** - Convert noisy alerts into actionable insights
2. **ServiceNow Integration** - Automatic incident creation and updates
3. **GitHub Integration** - Commit correlation and automated PR creation
4. **Splunk Integration** - Log analysis and telemetry correlation
5. **Email Notifications** - Stakeholder alerts throughout the incident lifecycle
6. **Feedback Learning** - Continuous improvement from incident outcomes

---

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                    Intelligent Incident Manager                  │
└─────────────────────────────────────────────────────────────────┘
                                │
                    ┌───────────┴───────────┐
                    │                       │
            ┌───────▼──────┐        ┌──────▼────────┐
            │   Webhooks   │        │   REST API    │
            │   (Alerts)   │        │  (Enhanced)   │
            └───────┬──────┘        └──────┬────────┘
                    │                       │
                    └───────────┬───────────┘
                                │
                    ┌───────────▼────────────┐
                    │  Incident Orchestrator  │
                    └───────────┬────────────┘
                                │
        ┌───────────────┬───────┴────────┬──────────────┐
        │               │                │              │
┌───────▼────┐  ┌──────▼──────┐  ┌──────▼──────┐  ┌───▼────────┐
│   Alert    │  │  Commit-    │  │     AI      │  │  Feedback  │
│Correlation │  │ Telemetry   │  │   Triage    │  │  Learning  │
└────┬───────┘  └──────┬──────┘  └──────┬──────┘  └────┬───────┘
     │                 │                │              │
     │          ┌──────┴──────┐   ┌─────┴─────┐       │
     │          │             │   │           │       │
┌────▼────┐  ┌─▼─────┐  ┌────▼───▼──┐  ┌─────▼──┐  ┌─▼────┐
│ Splunk  │  │GitHub │  │ServiceNow │  │ Email  │  │  DB  │
└─────────┘  └───────┘  └───────────┘  └────────┘  └──────┘
```

---

## Workflow: From Alert to Resolution

### 1. **Alert Ingestion**

Alerts arrive from Splunk (or other monitoring tools) via webhooks:

```bash
POST /webhooks/splunk
```

**Alert Format:**
```json
{
  "search_name": "High CPU Alert",
  "results": [
    {
      "timestamp": "2025-10-31T10:00:00Z",
      "severity": "high",
      "title": "CPU usage over 90%",
      "message": "Host web-server-01 CPU at 95%",
      "affected_systems": ["web-server-01"],
      "source": "splunk"
    }
  ]
}
```

### 2. **Alert Correlation & Noise Reduction**

The system automatically:
- **Groups alerts** by time proximity (configurable window)
- **Deduplicates** similar alerts using ML similarity matching
- **Identifies causal chains** (e.g., disk full → memory issues → app errors)
- **Reduces noise** by 70-90% typically

**Example:**
- Input: 50 alerts
- Output: 3 actionable incidents
- Noise reduction: 94%

### 3. **AI-Powered Triage**

For each actionable incident, the AI:
- Determines **priority** (Critical, High, Medium, Low)
- Classifies **category** (Application, Infrastructure, Network, etc.)
- Recommends **assignment group**
- Provides **confidence score**

### 4. **Commit-Telemetry Correlation**

The system:
- Fetches **recent commits** from GitHub (configurable time window)
- **Correlates commits** with incident timeline
- Analyzes **file changes** and commit messages
- Identifies **potentially causative commits**

**Correlation Factors:**
- Keyword matching (incident vs. commit)
- File relevance (affected systems)
- Commit patterns (hotfix, emergency)
- Log mentions
- System overlap

### 5. **Root Cause Analysis**

Combines:
- **Log data** from Splunk
- **Correlated commits** from GitHub
- **Historical incidents** from knowledge base
- **Pattern detection** in telemetry

Output:
```json
{
  "root_cause": "Database connection pool exhaustion due to config change",
  "confidence": 87,
  "evidence": [...],
  "timeline": [...],
  "contributing_factors": [...]
}
```

### 6. **Fix Suggestions with Institutional Knowledge**

The AI generates:
- **Immediate fixes** (urgent actions)
- **Long-term solutions**
- **Preventive measures**
- **Implementation steps**
- **Risk assessment**

Enhanced with:
- Previously successful fixes
- Failed approaches (warnings)
- Success probability based on history

### 7. **Automated PR Creation**

If enabled, the system:
- Creates a **new branch** (`fix/incident-{id}`)
- Generates **PR with context**:
  - Root cause
  - Fix suggestions
  - Correlated commits
  - Implementation steps
- Applies **labels** (incident-fix, automated)

### 8. **ServiceNow Integration**

Throughout the workflow:
- **Create incident** with AI triage data
- **Update with analysis** (RCA, fixes, PR link)
- **Add work notes** at each stage
- **Resolve incident** with feedback

### 9. **Email Notifications**

Stakeholders receive:
- **Incident alerts** (high severity)
- **RCA notifications** (when completed)
- **Fix suggestions** (with PR link)
- **Resolution notifications**

### 10. **Feedback Learning**

After resolution:
- **Record outcome** (successful/failed)
- **Evaluate AI predictions** (triage accuracy, RCA accuracy, fix effectiveness)
- **Extract learnings** (patterns, successful approaches)
- **Update knowledge base**
- **Improve future predictions**

---

## API Endpoints

### Enhanced API (`/api/v1/enhanced`)

#### Process Alert Batch
```bash
POST /api/v1/enhanced/alerts/process
```

**Request:**
```json
{
  "alerts": [...],
  "auto_create_pr": false,
  "auto_create_incidents": true
}
```

**Response:**
```json
{
  "status": "success",
  "workflow_id": "workflow_1730375....",
  "summary": {
    "input_alerts": 50,
    "actionable_incidents": 3,
    "noise_reduction": "94.0%"
  },
  "incidents": [...]
}
```

#### Correlate Commits
```bash
POST /api/v1/enhanced/commits/correlate
```

**Request:**
```json
{
  "incident_data": {...},
  "time_window_hours": 48
}
```

#### Create Automated PR
```bash
POST /api/v1/enhanced/pull-requests/create
```

#### Submit Feedback
```bash
POST /api/v1/enhanced/feedback/submit
```

**Request:**
```json
{
  "incident_id": "INC-001",
  "incident_data": {...},
  "ai_predictions": {
    "triage": {...},
    "root_cause": "...",
    "fix_suggestions": {...}
  },
  "actual_outcome": {
    "triage": {...},
    "root_cause": "Actual cause was...",
    "resolution": {
      "successful": true,
      "fix_applied": "...",
      "time_to_resolve": "2h 30m"
    }
  }
}
```

#### Get Performance Metrics
```bash
GET /api/v1/enhanced/feedback/metrics
```

**Response:**
```json
{
  "triage_accuracy": 0.87,
  "rca_accuracy": 0.82,
  "fix_success_rate": 0.75,
  "total_incidents_learned": 150,
  "trend": {
    "triage_accuracy": "improving",
    "rca_accuracy": "stable"
  }
}
```

#### Get Institutional Knowledge
```bash
GET /api/v1/enhanced/knowledge/institutional?incident_type=database&limit=10
```

---

## Configuration

### Required Environment Variables

```bash
# GitHub
GITHUB_TOKEN=ghp_xxxxx
GITHUB_ORG=your-org
GITHUB_REPO=your-repo

# Email
SMTP_HOST=smtp.gmail.com
SMTP_USERNAME=your-email@company.com
SMTP_PASSWORD=app-password
NOTIFICATION_RECIPIENTS=team@company.com,oncall@company.com

# Alert Correlation
ALERT_TIME_WINDOW_MINUTES=15
ALERT_SIMILARITY_THRESHOLD=0.7
ALERT_NOISE_REDUCTION_ENABLED=true

# Commit Correlation
COMMIT_CORRELATION_TIME_WINDOW_HOURS=48

# Others (OpenAI, Splunk, ServiceNow)
...
```

---

## Integration Examples

### 1. Splunk Alert Action

Configure Splunk to send webhooks:

```python
# Splunk Alert Action
import requests

webhook_url = "https://your-incident-manager.com/webhooks/splunk"
payload = {
    "search_name": "$name$",
    "results": [...]
}

requests.post(webhook_url, json=payload)
```

### 2. Direct API Integration

Process alerts programmatically:

```python
import httpx

async def process_monitoring_alerts(alerts):
    async with httpx.AsyncClient() as client:
        response = await client.post(
            "http://localhost:8000/api/v1/enhanced/alerts/process",
            json={
                "alerts": alerts,
                "auto_create_pr": True,
                "auto_create_incidents": True
            }
        )
        return response.json()
```

### 3. Feedback Submission

After incident resolution:

```python
async def submit_resolution_feedback(incident_id, outcome):
    async with httpx.AsyncClient() as client:
        await client.post(
            "http://localhost:8000/api/v1/enhanced/feedback/submit",
            json={
                "incident_id": incident_id,
                "incident_data": {...},
                "ai_predictions": {...},
                "actual_outcome": outcome,
                "feedback": {
                    "comments": "RCA was accurate, fix worked perfectly"
                }
            }
        )
```

---

## Deployment

### Docker Compose

```yaml
version: '3.8'
services:
  incident-manager:
    build: .
    ports:
      - "8000:8000"
    environment:
      - DATABASE_URL=postgresql://...
      - REDIS_URL=redis://redis:6379
      - OPENAI_API_KEY=${OPENAI_API_KEY}
      - GITHUB_TOKEN=${GITHUB_TOKEN}
      - SMTP_PASSWORD=${SMTP_PASSWORD}
    depends_on:
      - postgres
      - redis
  
  postgres:
    image: postgres:15
    environment:
      POSTGRES_DB: incident_manager
      POSTGRES_USER: user
      POSTGRES_PASSWORD: password
  
  redis:
    image: redis:7-alpine
```

### Kubernetes

See `k8s-deployment.yaml` for full configuration.

---

## Best Practices

### 1. Alert Configuration
- Set appropriate time windows (15-30 min typical)
- Adjust similarity threshold based on alert diversity
- Monitor noise reduction metrics

### 2. Commit Correlation
- Use 24-48 hour time windows
- Ensure meaningful commit messages
- Tag deployment-related commits

### 3. Feedback Learning
- Submit feedback for all resolved incidents
- Include actual root cause
- Note what worked and what didn't

### 4. Email Notifications
- Configure appropriate recipients per severity
- Use distribution lists for teams
- Test notifications before production

### 5. GitHub Integration
- Use dedicated bot account
- Configure branch protection rules
- Review automated PRs before merging

---

## Monitoring & Metrics

### Key Metrics to Track

1. **Alert Noise Reduction**: Target 70-90%
2. **Triage Accuracy**: Target >85%
3. **RCA Accuracy**: Target >80%
4. **Fix Success Rate**: Target >75%
5. **Mean Time to Detect (MTTD)**
6. **Mean Time to Resolve (MTTR)**

### Dashboards

Access metrics via:
- `/api/v1/enhanced/feedback/metrics` - Learning metrics
- `/api/v1/enhanced/workflow/status` - Service health
- `/metrics` - Prometheus metrics

---

## Troubleshooting

### Common Issues

**1. High False Positive Rate**
- Increase similarity threshold
- Adjust time window
- Review alert patterns

**2. Low Commit Correlation**
- Extend time window
- Improve commit messages
- Check GitHub token permissions

**3. Email Delivery Issues**
- Verify SMTP credentials
- Check firewall rules
- Test with `/notifications/test` endpoint

**4. Poor AI Accuracy**
- Submit more feedback
- Check OpenAI API key
- Review training data

---

## Support & Resources

- **Documentation**: `/docs` (when DEBUG=true)
- **API Reference**: `/redoc`
- **Health Check**: `/health`
- **Workflow Status**: `/api/v1/enhanced/workflow/status`

---

## Next Steps

1. Configure all integrations in `.env`
2. Test with sample alerts
3. Enable automated PR creation
4. Configure email notifications
5. Start submitting feedback
6. Monitor learning metrics
7. Refine based on results

---

**Version**: 1.0.0  
**Last Updated**: 2025-10-31

