# Intelligent Incident Manager

An AI-driven incident triage system with root cause analysis and fix suggestions, integrating with Splunk, ServiceNow, and MCP (Model Context Protocol).

## Features

- **AI-Powered Incident Triage**: Automatic classification and prioritization
- **Root Cause Analysis**: ML and LLM-based analysis with confidence scoring
- **Fix Suggestions**: Automated remediation recommendations
- **Real-time Integration**: Webhook-based processing from monitoring tools
- **MCP Integration**: Standardized tool integration protocol
- **Multi-source Correlation**: Correlate data from Splunk and ServiceNow

## Architecture

```
Splunk (Logs) ──┐
                ├──► MCP Server ──► AI Triage Engine ──► ServiceNow (Incidents)
ServiceNow ─────┘
```

## Quick Start

1. Install dependencies: `pip install -r requirements.txt`
2. Configure environment variables in `.env`
3. Start the MCP server: `python mcp_server.py`
4. Start the main application: `python main.py`

## API Endpoints

- `POST /webhooks/splunk` - Splunk webhook handler
- `GET /incidents` - List incidents
- `POST /incidents/{id}/analyze` - Trigger AI analysis
- `GET /health` - Health check

## Configuration

See `config.py` for configuration options and environment variables.
