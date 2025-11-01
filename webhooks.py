# Webhook Handlers for Real-time Incident Processing

import asyncio
import json
import logging
from typing import Dict, Any, List
from datetime import datetime
from fastapi import APIRouter, HTTPException, Request, BackgroundTasks
from fastapi.responses import JSONResponse

from models import (
    SplunkWebhookPayload,
    ServiceNowWebhookPayload, IncidentCreate, IncidentResponse
)
from services.ai_service import AITriageService
from services.servicenow_service import ServiceNowService
from services.splunk_service import SplunkService
from config import settings

logger = logging.getLogger(__name__)

# Create router for webhook endpoints
webhook_router = APIRouter(prefix="/webhooks", tags=["webhooks"])

# Initialize services
ai_service = AITriageService()
servicenow_service = ServiceNowService()
splunk_service = SplunkService()


@webhook_router.post("/splunk")
async def splunk_webhook(
    request: Request,
    background_tasks: BackgroundTasks
) -> JSONResponse:
    """Handle Splunk webhook alerts"""
    try:
        # Parse webhook payload
        payload = await request.json()
        logger.info(f"Received Splunk webhook: {payload.get('search_name', 'Unknown')}")
        
        # Extract incident data from Splunk alert
        incident_data = await _extract_splunk_incident_data(payload)
        
        # Process incident in background
        background_tasks.add_task(
            _process_incident_from_webhook,
            incident_data,
            "splunk"
        )
        
        return JSONResponse(
            status_code=200,
            content={"status": "accepted", "message": "Incident processing started"}
        )
        
    except Exception as e:
        logger.error(f"Splunk webhook error: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))




@webhook_router.post("/servicenow")
async def servicenow_webhook(
    request: Request,
    background_tasks: BackgroundTasks
) -> JSONResponse:
    """Handle ServiceNow webhook updates"""
    try:
        # Parse webhook payload
        payload = await request.json()
        logger.info(f"Received ServiceNow webhook: {payload.get('sys_id', 'Unknown')}")
        
        # Extract incident data from ServiceNow update
        incident_data = await _extract_servicenow_incident_data(payload)
        
        # Process incident update in background
        background_tasks.add_task(
            _process_servicenow_update,
            incident_data
        )
        
        return JSONResponse(
            status_code=200,
            content={"status": "accepted", "message": "Incident update processed"}
        )
        
    except Exception as e:
        logger.error(f"ServiceNow webhook error: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@webhook_router.post("/generic")
async def generic_webhook(
    request: Request,
    background_tasks: BackgroundTasks
) -> JSONResponse:
    """Handle generic webhook alerts"""
    try:
        # Parse webhook payload
        payload = await request.json()
        logger.info("Received generic webhook")
        
        # Extract incident data from generic payload
        incident_data = await _extract_generic_incident_data(payload)
        
        # Process incident in background
        background_tasks.add_task(
            _process_incident_from_webhook,
            incident_data,
            "generic"
        )
        
        return JSONResponse(
            status_code=200,
            content={"status": "accepted", "message": "Incident processing started"}
        )
        
    except Exception as e:
        logger.error(f"Generic webhook error: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


async def _extract_splunk_incident_data(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Extract incident data from Splunk webhook payload"""
    try:
        search_name = payload.get('search_name', 'Unknown Alert')
        result_data = payload.get('result', {})
        
        # Extract relevant information
        title = f"Splunk Alert: {search_name}"
        description = result_data.get('_raw', 'No description available')
        
        # Determine severity based on search name and content
        severity = _determine_severity_from_content(description)
        
        # Extract host/system information
        affected_systems = []
        if 'host' in result_data:
            affected_systems.append(result_data['host'])
        
        return {
            'title': title,
            'description': description,
            'severity': severity,
            'source_system': 'splunk',
            'source_id': payload.get('search_id', ''),
            'affected_systems': affected_systems,
            'raw_data': payload,
            'timestamp': datetime.utcnow().isoformat()
        }
        
    except Exception as e:
        logger.error(f"Error extracting Splunk incident data: {str(e)}")
        raise




async def _extract_servicenow_incident_data(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Extract incident data from ServiceNow webhook payload"""
    try:
        sys_id = payload.get('sys_id', '')
        number = payload.get('number', '')
        state = payload.get('state', '')
        priority = payload.get('priority', '3')
        category = payload.get('category', 'General')
        
        title = f"ServiceNow Update: {number}"
        description = f"Incident {number} updated. State: {state}, Priority: {priority}"
        
        return {
            'sys_id': sys_id,
            'title': title,
            'description': description,
            'state': state,
            'priority': priority,
            'category': category,
            'raw_data': payload,
            'timestamp': datetime.utcnow().isoformat()
        }
        
    except Exception as e:
        logger.error(f"Error extracting ServiceNow incident data: {str(e)}")
        raise


async def _extract_generic_incident_data(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Extract incident data from generic webhook payload"""
    try:
        title = payload.get('title', payload.get('name', 'Generic Alert'))
        description = payload.get('description', payload.get('message', 'No description'))
        severity = payload.get('severity', payload.get('level', 'medium'))
        source = payload.get('source', 'generic')
        
        return {
            'title': title,
            'description': description,
            'severity': severity.lower(),
            'source_system': source,
            'source_id': payload.get('id', ''),
            'affected_systems': payload.get('affected_systems', []),
            'raw_data': payload,
            'timestamp': datetime.utcnow().isoformat()
        }
        
    except Exception as e:
        logger.error(f"Error extracting generic incident data: {str(e)}")
        raise


async def _process_incident_from_webhook(
    incident_data: Dict[str, Any],
    source: str
) -> None:
    """Process incident from webhook in background"""
    try:
        logger.info(f"Processing incident from {source}: {incident_data.get('title', 'Unknown')}")
        
        # Step 1: AI Triage
        triage_result = await ai_service.triage_incident(incident_data)
        
        # Step 2: Gather additional data based on source
        enriched_data = await _enrich_incident_data(incident_data, source)
        
        # Step 3: Root Cause Analysis
        rca_result = await ai_service.perform_root_cause_analysis(
            incident_data=enriched_data,
            log_data=enriched_data.get('log_data', []),
            metric_data=enriched_data.get('metric_data', [])
        )
        
        # Step 4: Generate Fix Suggestions
        fix_suggestions = await ai_service.generate_fix_suggestions(
            root_cause=rca_result.get('root_cause', ''),
            affected_systems=incident_data.get('affected_systems', []),
            incident_type=triage_result.get('category', ''),
            severity=incident_data.get('severity', 'medium')
        )
        
        # Step 5: Create ServiceNow Incident
        servicenow_data = {
            'short_description': incident_data['title'],
            'description': f"{incident_data['description']}\n\nAI Analysis:\nRoot Cause: {rca_result.get('root_cause', '')}\nFix Suggestions: {fix_suggestions.get('immediate_fixes', [])}",
            'urgency': triage_result.get('urgency', '3'),
            'impact': triage_result.get('impact', '3'),
            'category': triage_result.get('category', 'General'),
            'subcategory': triage_result.get('subcategory', ''),
            'assignment_group': triage_result.get('assignment_group', ''),
            'work_notes': f"AI Confidence: {triage_result.get('confidence', 0)}%\nReasoning: {triage_result.get('reasoning', '')}"
        }
        
        servicenow_incident = await servicenow_service.create_incident(servicenow_data)
        
        logger.info(f"Successfully processed incident: {servicenow_incident.get('sys_id', 'Unknown')}")
        
    except Exception as e:
        logger.error(f"Error processing incident from webhook: {str(e)}")


async def _process_servicenow_update(incident_data: Dict[str, Any]) -> None:
    """Process ServiceNow incident update"""
    try:
        logger.info(f"Processing ServiceNow update: {incident_data.get('sys_id', 'Unknown')}")
        
        # Add work note with AI analysis if needed
        if incident_data.get('state') == '6':  # Resolved
            work_note = f"Incident resolved. AI analysis completed at {datetime.utcnow().isoformat()}"
            await servicenow_service.add_work_note(
                incident_data['sys_id'],
                work_note
            )
        
    except Exception as e:
        logger.error(f"Error processing ServiceNow update: {str(e)}")


async def _enrich_incident_data(
    incident_data: Dict[str, Any],
    source: str
) -> Dict[str, Any]:
    """Enrich incident data with additional context"""
    try:
        enriched_data = incident_data.copy()
        
        if source == 'splunk':
            # Get additional Splunk context
            affected_systems = incident_data.get('affected_systems', [])
            if affected_systems:
                async with SplunkService() as splunk_service:
                    try:
                        # Get more detailed logs for affected systems
                        logs = await splunk_service.search_related_logs(
                            affected_systems,
                            datetime.utcnow()
                        )
                        enriched_data['log_data'] = logs
                    except Exception as e:
                        logger.warning(f"Could not get additional Splunk data: {str(e)}")
        
        return enriched_data
        
    except Exception as e:
        logger.error(f"Error enriching incident data: {str(e)}")
        return incident_data


def _determine_severity_from_content(content: str) -> str:
    """Determine severity based on content analysis"""
    content_lower = content.lower()
    
    # Critical keywords
    critical_keywords = ['critical', 'fatal', 'down', 'outage', 'emergency']
    if any(keyword in content_lower for keyword in critical_keywords):
        return 'critical'
    
    # High keywords
    high_keywords = ['error', 'failed', 'failure', 'timeout', 'exception']
    if any(keyword in content_lower for keyword in high_keywords):
        return 'high'
    
    # Medium keywords
    medium_keywords = ['warning', 'slow', 'degraded', 'performance']
    if any(keyword in content_lower for keyword in medium_keywords):
        return 'medium'
    
    # Default to low
    return 'low'
