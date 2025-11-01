# REST API Endpoints for Intelligent Incident Manager

import asyncio
import logging
from typing import Dict, List, Any, Optional
from datetime import datetime
from fastapi import APIRouter, HTTPException, Query, Path, BackgroundTasks
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from models import (
    IncidentCreate, IncidentUpdate, IncidentResponse,
    RootCauseAnalysis, FixSuggestion, IncidentTriage
)
from services.ai_service import AITriageService
from services.servicenow_service import ServiceNowService
from services.splunk_service import SplunkService
from config import settings

logger = logging.getLogger(__name__)

# Create API router
api_router = APIRouter(prefix="/api/v1", tags=["incidents"])

# Initialize services
ai_service = AITriageService()
servicenow_service = ServiceNowService()
splunk_service = SplunkService()


@api_router.get("/health")
async def health_check() -> Dict[str, Any]:
    """Health check endpoint"""
    try:
        # Test connections to external services
        splunk_status = await splunk_service.test_connection()
        servicenow_status = await servicenow_service.test_connection()
        
        return {
            "status": "healthy",
            "timestamp": datetime.utcnow().isoformat(),
            "services": {
                "splunk": "connected" if splunk_status else "disconnected",
                "servicenow": "connected" if servicenow_status else "disconnected"
            },
            "version": settings.app_version
        }
    except Exception as e:
        logger.error(f"Health check error: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@api_router.post("/incidents", response_model=IncidentResponse)
async def create_incident(
    incident: IncidentCreate,
    background_tasks: BackgroundTasks
) -> IncidentResponse:
    """Create a new incident"""
    try:
        logger.info(f"Creating incident: {incident.title}")
        
        # Process incident with AI triage
        triage_result = await ai_service.triage_incident(incident.dict())
        
        # Create ServiceNow incident
        servicenow_data = {
            "short_description": incident.title,
            "description": incident.description,
            "urgency": triage_result.get("urgency", "3"),
            "impact": triage_result.get("impact", "3"),
            "category": triage_result.get("category", "General"),
            "subcategory": triage_result.get("subcategory", ""),
            "assignment_group": triage_result.get("assignment_group", ""),
            "work_notes": f"AI Triage Confidence: {triage_result.get('confidence', 0)}%"
        }
        
        servicenow_incident = await servicenow_service.create_incident(servicenow_data)
        
        # Perform background analysis
        background_tasks.add_task(
            _perform_background_analysis,
            servicenow_incident.get("sys_id"),
            incident.dict()
        )
        
        return IncidentResponse(
            id=0,  # Would be from database
            sys_id=servicenow_incident.get("sys_id"),
            title=incident.title,
            description=incident.description,
            severity=incident.severity,
            status="new",
            category=incident.category,
            subcategory=incident.subcategory,
            source_system=incident.source_system,
            source_id=incident.source_id,
            assignment_group=incident.assignment_group,
            assigned_to=incident.assigned_to,
            ai_analyzed=True,
            ai_confidence=triage_result.get("confidence", 0),
            root_cause=None,
            fix_suggestions=None,
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow(),
            resolved_at=None,
            raw_data=incident.raw_data
        )
        
    except Exception as e:
        logger.error(f"Error creating incident: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@api_router.get("/incidents", response_model=List[IncidentResponse])
async def list_incidents(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    status: Optional[str] = Query(None),
    severity: Optional[str] = Query(None),
    category: Optional[str] = Query(None)
) -> List[IncidentResponse]:
    """List incidents with filtering"""
    try:
        # Build query parameters for ServiceNow
        query_params = {
            "sysparm_limit": limit,
            "sysparm_offset": skip
        }
        
        if status:
            query_params["state"] = status
        if severity:
            query_params["urgency"] = severity
        if category:
            query_params["category"] = category
        
        # Get incidents from ServiceNow
        incidents = await servicenow_service.search_incidents(query_params)
        
        # Convert to response format
        incident_responses = []
        for incident in incidents:
            incident_responses.append(IncidentResponse(
                id=0,  # Would be from database
                sys_id=incident.get("sys_id"),
                title=incident.get("short_description", ""),
                description=incident.get("description", ""),
                severity=incident.get("urgency", "3"),
                status=incident.get("state", "new"),
                category=incident.get("category", "General"),
                subcategory=incident.get("subcategory", ""),
                source_system="servicenow",
                source_id=incident.get("number"),
                assignment_group=incident.get("assignment_group", ""),
                assigned_to=incident.get("assigned_to", ""),
                ai_analyzed=False,  # Would be determined from database
                ai_confidence=None,
                root_cause=None,
                fix_suggestions=None,
                created_at=datetime.fromisoformat(incident.get("sys_created_on", datetime.utcnow().isoformat())),
                updated_at=datetime.fromisoformat(incident.get("sys_updated_on", datetime.utcnow().isoformat())),
                resolved_at=datetime.fromisoformat(incident.get("resolved_at")) if incident.get("resolved_at") else None,
                raw_data=incident
            ))
        
        return incident_responses
        
    except Exception as e:
        logger.error(f"Error listing incidents: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@api_router.get("/incidents/{incident_id}", response_model=IncidentResponse)
async def get_incident(incident_id: str = Path(...)) -> IncidentResponse:
    """Get incident by ID"""
    try:
        # Get incident from ServiceNow
        incident = await servicenow_service.get_incident(incident_id)
        
        if not incident:
            raise HTTPException(status_code=404, detail="Incident not found")
        
        return IncidentResponse(
            id=0,  # Would be from database
            sys_id=incident.get("sys_id"),
            title=incident.get("short_description", ""),
            description=incident.get("description", ""),
            severity=incident.get("urgency", "3"),
            status=incident.get("state", "new"),
            category=incident.get("category", "General"),
            subcategory=incident.get("subcategory", ""),
            source_system="servicenow",
            source_id=incident.get("number"),
            assignment_group=incident.get("assignment_group", ""),
            assigned_to=incident.get("assigned_to", ""),
            ai_analyzed=False,  # Would be determined from database
            ai_confidence=None,
            root_cause=None,
            fix_suggestions=None,
            created_at=datetime.fromisoformat(incident.get("sys_created_on", datetime.utcnow().isoformat())),
            updated_at=datetime.fromisoformat(incident.get("sys_updated_on", datetime.utcnow().isoformat())),
            resolved_at=datetime.fromisoformat(incident.get("resolved_at")) if incident.get("resolved_at") else None,
            raw_data=incident
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting incident: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@api_router.put("/incidents/{incident_id}", response_model=IncidentResponse)
async def update_incident(
    incident_id: str = Path(...),
    incident_update: IncidentUpdate = None
) -> IncidentResponse:
    """Update incident"""
    try:
        # Update incident in ServiceNow
        update_data = incident_update.dict(exclude_unset=True)
        updated_incident = await servicenow_service.update_incident(incident_id, update_data)
        
        return IncidentResponse(
            id=0,  # Would be from database
            sys_id=updated_incident.get("sys_id"),
            title=updated_incident.get("short_description", ""),
            description=updated_incident.get("description", ""),
            severity=updated_incident.get("urgency", "3"),
            status=updated_incident.get("state", "new"),
            category=updated_incident.get("category", "General"),
            subcategory=updated_incident.get("subcategory", ""),
            source_system="servicenow",
            source_id=updated_incident.get("number"),
            assignment_group=updated_incident.get("assignment_group", ""),
            assigned_to=updated_incident.get("assigned_to", ""),
            ai_analyzed=False,  # Would be determined from database
            ai_confidence=None,
            root_cause=updated_incident.get("root_cause"),
            fix_suggestions=updated_incident.get("fix_suggestions"),
            created_at=datetime.fromisoformat(updated_incident.get("sys_created_on", datetime.utcnow().isoformat())),
            updated_at=datetime.fromisoformat(updated_incident.get("sys_updated_on", datetime.utcnow().isoformat())),
            resolved_at=datetime.fromisoformat(updated_incident.get("resolved_at")) if updated_incident.get("resolved_at") else None,
            raw_data=updated_incident
        )
        
    except Exception as e:
        logger.error(f"Error updating incident: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@api_router.post("/incidents/{incident_id}/analyze")
async def analyze_incident(
    incident_id: str = Path(...),
    background_tasks: BackgroundTasks = None
) -> Dict[str, Any]:
    """Trigger AI analysis for an incident"""
    try:
        # Get incident details
        incident = await servicenow_service.get_incident(incident_id)
        
        if not incident:
            raise HTTPException(status_code=404, detail="Incident not found")
        
        # Perform analysis in background
        background_tasks.add_task(
            _perform_incident_analysis,
            incident_id,
            incident
        )
        
        return {
            "status": "analysis_started",
            "incident_id": incident_id,
            "message": "AI analysis has been initiated"
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error analyzing incident: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@api_router.get("/incidents/{incident_id}/analysis")
async def get_incident_analysis(incident_id: str = Path(...)) -> Dict[str, Any]:
    """Get AI analysis results for an incident"""
    try:
        # Get incident details
        incident = await servicenow_service.get_incident(incident_id)
        
        if not incident:
            raise HTTPException(status_code=404, detail="Incident not found")
        
        # Extract analysis from work notes or comments
        work_notes = incident.get("work_notes", "")
        comments = incident.get("comments", "")
        
        return {
            "incident_id": incident_id,
            "analysis_available": bool(work_notes or comments),
            "work_notes": work_notes,
            "comments": comments,
            "last_analyzed": incident.get("sys_updated_on")
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting incident analysis: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@api_router.get("/incidents/{incident_id}/correlations")
async def get_incident_correlations(incident_id: str = Path(...)) -> Dict[str, Any]:
    """Get correlated incidents"""
    try:
        # This would typically query a correlation service
        # For now, return empty correlations
        return {
            "incident_id": incident_id,
            "correlations": [],
            "message": "Correlation analysis not yet implemented"
        }
        
    except Exception as e:
        logger.error(f"Error getting incident correlations: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@api_router.post("/incidents/{incident_id}/resolve")
async def resolve_incident(
    incident_id: str = Path(...),
    resolution_notes: str = Query(..., description="Resolution notes")
) -> Dict[str, Any]:
    """Resolve an incident"""
    try:
        # Resolve incident in ServiceNow
        result = await servicenow_service.resolve_incident(incident_id, resolution_notes)
        
        return {
            "status": "resolved",
            "incident_id": incident_id,
            "resolution_notes": resolution_notes,
            "resolved_at": datetime.utcnow().isoformat()
        }
        
    except Exception as e:
        logger.error(f"Error resolving incident: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@api_router.get("/analytics/summary")
async def get_analytics_summary() -> Dict[str, Any]:
    """Get analytics summary"""
    try:
        # Get incident statistics
        query_params = {"sysparm_limit": 1000}
        incidents = await servicenow_service.search_incidents(query_params)
        
        # Calculate statistics
        total_incidents = len(incidents)
        resolved_incidents = len([i for i in incidents if i.get("state") == "6"])
        open_incidents = total_incidents - resolved_incidents
        
        # Severity breakdown
        severity_counts = {}
        for incident in incidents:
            severity = incident.get("urgency", "3")
            severity_counts[severity] = severity_counts.get(severity, 0) + 1
        
        # Category breakdown
        category_counts = {}
        for incident in incidents:
            category = incident.get("category", "General")
            category_counts[category] = category_counts.get(category, 0) + 1
        
        return {
            "total_incidents": total_incidents,
            "open_incidents": open_incidents,
            "resolved_incidents": resolved_incidents,
            "resolution_rate": (resolved_incidents / total_incidents * 100) if total_incidents > 0 else 0,
            "severity_breakdown": severity_counts,
            "category_breakdown": category_counts,
            "last_updated": datetime.utcnow().isoformat()
        }
        
    except Exception as e:
        logger.error(f"Error getting analytics summary: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


# Background task functions
async def _perform_background_analysis(sys_id: str, incident_data: Dict[str, Any]) -> None:
    """Perform background analysis for an incident"""
    try:
        logger.info(f"Performing background analysis for incident: {sys_id}")
        
        # Perform root cause analysis
        rca_result = await ai_service.perform_root_cause_analysis(incident_data)
        
        # Generate fix suggestions
        fix_suggestions = await ai_service.generate_fix_suggestions(
            root_cause=rca_result.get("root_cause", ""),
            affected_systems=incident_data.get("affected_systems", [])
        )
        
        # Update ServiceNow incident with analysis
        work_note = f"""
AI Analysis Results:
Root Cause: {rca_result.get('root_cause', 'Unknown')}
Confidence: {rca_result.get('confidence', 0)}%
Fix Suggestions: {', '.join(fix_suggestions.get('immediate_fixes', []))}
Analysis Time: {datetime.utcnow().isoformat()}
        """
        
        await servicenow_service.add_work_note(sys_id, work_note)
        
        logger.info(f"Background analysis completed for incident: {sys_id}")
        
    except Exception as e:
        logger.error(f"Error in background analysis: {str(e)}")


async def _perform_incident_analysis(incident_id: str, incident_data: Dict[str, Any]) -> None:
    """Perform detailed incident analysis"""
    try:
        logger.info(f"Performing detailed analysis for incident: {incident_id}")
        
        # Perform comprehensive analysis
        rca_result = await ai_service.perform_root_cause_analysis(incident_data)
        fix_suggestions = await ai_service.generate_fix_suggestions(
            root_cause=rca_result.get("root_cause", ""),
            affected_systems=incident_data.get("affected_systems", [])
        )
        
        # Update incident with detailed analysis
        analysis_note = f"""
Detailed AI Analysis:
Root Cause: {rca_result.get('root_cause', 'Unknown')}
Evidence: {', '.join(rca_result.get('evidence', []))}
Confidence: {rca_result.get('confidence', 0)}%
Timeline: {', '.join(rca_result.get('timeline', []))}
Immediate Fixes: {', '.join(fix_suggestions.get('immediate_fixes', []))}
Long-term Solutions: {', '.join(fix_suggestions.get('long_term_solutions', []))}
Preventive Measures: {', '.join(fix_suggestions.get('preventive_measures', []))}
        """
        
        await servicenow_service.add_work_note(incident_id, analysis_note)
        
        logger.info(f"Detailed analysis completed for incident: {incident_id}")
        
    except Exception as e:
        logger.error(f"Error in detailed incident analysis: {str(e)}")
