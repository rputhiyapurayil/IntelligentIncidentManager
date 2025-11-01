# Quick Start Guide

Get the Intelligent Incident Manager up and running in 10 minutes!

## Prerequisites Checklist

- [ ] Python 3.9 or higher installed
- [ ] PostgreSQL database available
- [ ] OpenAI API key
- [ ] GitHub personal access token
- [ ] ServiceNow instance access
- [ ] Splunk instance access
- [ ] SMTP credentials for email

## Step-by-Step Setup

### 1. Installation (2 minutes)

```bash
# Clone and navigate
git clone <your-repo-url>
cd IntelligentIncidentManager

# Create virtual environment
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

### 2. Configuration (5 minutes)

```bash
# Copy environment template
cp .env.example .env

# Edit .env with your credentials
nano .env  # or use your preferred editor
```

**Minimum Required Configuration:**

```bash
# Must configure these
OPENAI_API_KEY=sk-your-key-here
GITHUB_TOKEN=ghp_your-token-here
GITHUB_ORG=your-org
GITHUB_REPO=your-repo

# Email settings
SMTP_HOST=smtp.gmail.com
SMTP_USERNAME=your-email@company.com
SMTP_PASSWORD=your-app-password
SMTP_FROM_EMAIL=incidents@company.com
NOTIFICATION_RECIPIENTS=team@company.com

# ServiceNow
SERVICENOW_INSTANCE=https://yourinstance.service-now.com
SERVICENOW_USERNAME=admin
SERVICENOW_PASSWORD=your-password

# Splunk
SPLUNK_HOST=https://splunk.company.com:8089
SPLUNK_USERNAME=admin
SPLUNK_PASSWORD=your-password
```

### 3. Start the Application (1 minute)

```bash
python main.py
```

You should see:
```
INFO:     Started server process
INFO:     Waiting for application startup.
INFO:     Application startup complete.
INFO:     Uvicorn running on http://0.0.0.0:8000
```

### 4. Verify Installation (2 minutes)

**Test the health endpoint:**
```bash
curl http://localhost:8000/health
```

**Expected response:**
```json
{
  "status": "healthy",
  "services": {
    "splunk": "connected",
    "servicenow": "connected"
  }
}
```

**Check workflow status:**
```bash
curl http://localhost:8000/api/v1/enhanced/workflow/status
```

**Access API documentation:**
Open http://localhost:8000/docs in your browser

## Test with Sample Data

### 1. Test Alert Processing

Create a file `test_alerts.json`:
```json
{
  "alerts": [
    {
      "timestamp": "2025-10-31T10:00:00Z",
      "severity": "high",
      "title": "High CPU Usage",
      "message": "CPU usage exceeded 90% on web-server-01",
      "affected_systems": ["web-server-01"],
      "source": "monitoring"
    },
    {
      "timestamp": "2025-10-31T10:02:00Z",
      "severity": "high",
      "title": "Memory Alert",
      "message": "Memory usage at 95% on web-server-01",
      "affected_systems": ["web-server-01"],
      "source": "monitoring"
    },
    {
      "timestamp": "2025-10-31T10:05:00Z",
      "severity": "critical",
      "title": "Service Unavailable",
      "message": "API service returning 503 errors",
      "affected_systems": ["web-server-01", "api-service"],
      "source": "monitoring"
    }
  ],
  "auto_create_pr": false,
  "auto_create_incidents": true
}
```

**Process the alerts:**
```bash
curl -X POST http://localhost:8000/api/v1/enhanced/alerts/process \
  -H "Content-Type: application/json" \
  -d @test_alerts.json
```

**Expected result:**
```json
{
  "status": "success",
  "summary": {
    "input_alerts": 3,
    "actionable_incidents": 1,
    "noise_reduction": "66.7%"
  }
}
```

### 2. Test Email Notifications

```bash
curl -X POST "http://localhost:8000/api/v1/enhanced/notifications/test?recipient=your-email@company.com&notification_type=alert"
```

Check your email for the test notification!

### 3. Test Commit Correlation

```bash
curl http://localhost:8000/api/v1/enhanced/commits/recent?hours=24
```

This will fetch recent commits from your configured repository.

## Next Steps

### Configure Webhooks

**For Splunk:**
1. Go to Settings → Alert Actions
2. Create a webhook action
3. URL: `http://your-server:8000/webhooks/splunk`
4. Method: POST
5. Configure alerts to use this webhook

### Enable Automated PR Creation

Set in your alerts processing:
```json
{
  "alerts": [...],
  "auto_create_pr": true,
  "auto_create_incidents": true
}
```

### Start Learning

After resolving incidents, submit feedback:
```bash
curl -X POST http://localhost:8000/api/v1/enhanced/feedback/submit \
  -H "Content-Type: application/json" \
  -d '{
    "incident_id": "INC-001",
    "incident_data": {...},
    "ai_predictions": {...},
    "actual_outcome": {
      "resolution": {
        "successful": true,
        "fix_applied": "Increased connection pool size",
        "time_to_resolve": "30 minutes"
      }
    }
  }'
```

## Monitoring

### View Performance Metrics

```bash
curl http://localhost:8000/api/v1/enhanced/feedback/metrics
```

### Check Service Health

```bash
curl http://localhost:8000/api/v1/enhanced/workflow/status
```

### View Logs

```bash
tail -f incident_manager.log
```

## Docker Quick Start

**Fastest way to get started:**

```bash
# Configure .env first
cp .env.example .env
# Edit .env with your credentials

# Start with Docker Compose
docker-compose up -d

# Check logs
docker-compose logs -f

# Access at http://localhost:8000
```

## Troubleshooting Quick Fixes

**Problem**: Can't connect to services

**Solution**:
```bash
# Test each service individually
curl http://localhost:8000/api/v1/health
```
Check the services section to see which service is failing.

---

**Problem**: Import errors

**Solution**:
```bash
# Reinstall dependencies
pip install -r requirements.txt --force-reinstall
```

---

**Problem**: Database errors

**Solution**:
```bash
# Check DATABASE_URL in .env
# Verify PostgreSQL is running
pg_isready -h localhost -p 5432
```

---

## Production Deployment

### Using Docker

```bash
docker build -t incident-manager .
docker run -d -p 8000:8000 --env-file .env incident-manager
```

### Using Kubernetes

```bash
# Update k8s-deployment.yaml with your settings
kubectl apply -f k8s-deployment.yaml
```

### Behind Nginx

See `nginx.conf` for reverse proxy configuration.

## Support

- **Full Documentation**: [INTEGRATION_GUIDE.md](INTEGRATION_GUIDE.md)
- **Detailed README**: [README_FULL.md](README_FULL.md)
- **API Docs**: http://localhost:8000/docs

## Success Checklist

After completing this guide, you should have:

- [x] Application running on port 8000
- [x] All services connected (check /health)
- [x] Tested alert processing
- [x] Received test email notification
- [x] Viewed API documentation
- [x] Processed sample alerts successfully

**Congratulations! Your Intelligent Incident Manager is ready to use! 🎉**

---

**Need Help?** Check the full documentation or open an issue on GitHub.

