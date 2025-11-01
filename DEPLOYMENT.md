# Deployment Guide for Intelligent Incident Manager

## Overview

This guide covers deploying the Intelligent Incident Manager with MCP integration for Splunk, AppDynamics, and ServiceNow.

## Prerequisites

- Python 3.11+
- Docker and Docker Compose (for containerized deployment)
- Kubernetes cluster (for K8s deployment)
- Access to Splunk, AppDynamics, and ServiceNow instances
- OpenAI API key

## Quick Start

### 1. Local Development Setup

```bash
# Clone the repository
git clone <repository-url>
cd IntelligentIncidentManager

# Copy environment template
cp env.example .env

# Edit .env with your configuration
nano .env

# Install dependencies
pip install -r requirements.txt

# Start the application
./start.sh
```

### 2. Docker Deployment

```bash
# Build and start with Docker Compose
docker-compose up -d

# Check logs
docker-compose logs -f incident-manager

# Stop services
docker-compose down
```

### 3. Kubernetes Deployment

```bash
# Create namespace and secrets
kubectl create namespace incident-manager

# Update secrets in k8s-deployment.yaml with base64 encoded values
kubectl apply -f k8s-deployment.yaml

# Check deployment status
kubectl get pods -n incident-manager
```

## Configuration

### Environment Variables

| Variable | Description | Required |
|----------|-------------|----------|
| `SPLUNK_HOST` | Splunk instance URL | Yes |
| `SPLUNK_USERNAME` | Splunk username | Yes |
| `SPLUNK_PASSWORD` | Splunk password | Yes |
| `APPD_CONTROLLER_URL` | AppDynamics controller URL | Yes |
| `APPD_USERNAME` | AppDynamics username | Yes |
| `APPD_PASSWORD` | AppDynamics password | Yes |
| `SERVICENOW_INSTANCE` | ServiceNow instance URL | Yes |
| `SERVICENOW_USERNAME` | ServiceNow username | Yes |
| `SERVICENOW_PASSWORD` | ServiceNow password | Yes |
| `OPENAI_API_KEY` | OpenAI API key | Yes |
| `WEBHOOK_SECRET` | Webhook authentication secret | Yes |

### Service Configuration

#### Splunk Integration
1. Create webhook alerts in Splunk pointing to `/webhooks/splunk`
2. Configure authentication using `WEBHOOK_SECRET`
3. Test connection using `/health` endpoint

#### AppDynamics Integration
1. Configure health rule webhooks pointing to `/webhooks/appdynamics`
2. Set up application monitoring
3. Test connection using `/health` endpoint

#### ServiceNow Integration
1. Configure webhook subscriptions for incident updates
2. Set up proper permissions for API access
3. Test connection using `/health` endpoint

## API Endpoints

### Core Endpoints
- `GET /` - Root endpoint
- `GET /health` - Health check
- `GET /metrics` - Basic metrics

### Incident Management
- `POST /api/v1/incidents` - Create incident
- `GET /api/v1/incidents` - List incidents
- `GET /api/v1/incidents/{id}` - Get incident
- `PUT /api/v1/incidents/{id}` - Update incident
- `POST /api/v1/incidents/{id}/analyze` - Trigger AI analysis
- `POST /api/v1/incidents/{id}/resolve` - Resolve incident

### Webhooks
- `POST /webhooks/splunk` - Splunk webhook handler
- `POST /webhooks/appdynamics` - AppDynamics webhook handler
- `POST /webhooks/servicenow` - ServiceNow webhook handler
- `POST /webhooks/generic` - Generic webhook handler

## MCP Integration

The MCP (Model Context Protocol) server provides standardized access to all integrated tools:

### Available MCP Tools
- `splunk_search` - Search Splunk logs
- `appd_get_metrics` - Get AppDynamics metrics
- `servicenow_create_incident` - Create ServiceNow incidents
- `analyze_root_cause` - Perform root cause analysis
- `suggest_fixes` - Generate fix suggestions
- `triage_incident` - AI-powered incident triage
- `correlate_incidents` - Find incident correlations

### MCP Client Usage
```python
from mcp.client import Client

client = Client("http://localhost:8001")

# Search Splunk logs
result = await client.call_tool("splunk_search", {
    "query": "error OR failure",
    "time_range": "-1h"
})

# Get AppDynamics metrics
metrics = await client.call_tool("appd_get_metrics", {
    "application_id": "123",
    "metric_path": "Application Infrastructure Performance|*|*|*|*"
})
```

## Monitoring and Observability

### Health Checks
- Application health: `GET /health`
- Service connections: Checked automatically
- Database connectivity: Monitored via health endpoint

### Metrics
- Incident counts and resolution rates
- Service connection status
- AI analysis performance
- Webhook processing statistics

### Logging
- Structured JSON logging
- Log levels: DEBUG, INFO, WARNING, ERROR
- Log rotation configured
- Centralized logging in production

## Security Considerations

### Authentication
- Webhook secret validation
- API key management
- Service account permissions

### Network Security
- HTTPS/TLS encryption
- Firewall rules
- Network segmentation
- Rate limiting

### Data Protection
- Sensitive data encryption
- Secure credential storage
- Audit logging
- Data retention policies

## Troubleshooting

### Common Issues

1. **Service Connection Failures**
   - Check credentials and URLs
   - Verify network connectivity
   - Review firewall rules

2. **AI Analysis Errors**
   - Verify OpenAI API key
   - Check rate limits
   - Review input data format

3. **Webhook Processing Issues**
   - Validate webhook signatures
   - Check payload format
   - Review error logs

### Debug Mode
Enable debug mode by setting `DEBUG=true` in environment variables.

### Log Analysis
```bash
# View application logs
docker-compose logs -f incident-manager

# View specific service logs
kubectl logs -f deployment/incident-manager -n incident-manager
```

## Performance Tuning

### Resource Allocation
- CPU: 250m-500m per pod
- Memory: 512Mi-1Gi per pod
- Storage: 10Gi for database

### Scaling
- Horizontal pod autoscaling
- Load balancing
- Database connection pooling

### Optimization
- Caching strategies
- Background task processing
- Database indexing
- Query optimization

## Backup and Recovery

### Database Backups
```bash
# PostgreSQL backup
pg_dump incident_manager > backup.sql

# Restore from backup
psql incident_manager < backup.sql
```

### Configuration Backups
- Environment variables
- Kubernetes secrets
- Docker Compose files
- Application configuration

## Support and Maintenance

### Regular Maintenance
- Security updates
- Dependency updates
- Performance monitoring
- Log rotation

### Monitoring Alerts
- Service down alerts
- High error rates
- Resource utilization
- Security incidents

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make changes
4. Add tests
5. Submit a pull request

## License

[Add your license information here]
