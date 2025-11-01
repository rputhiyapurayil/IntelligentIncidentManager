# Enhanced REST API Endpoints with Full Workflow Integration

import asyncio
import logging
from typing import Dict, List, Any, Optional
from datetime import datetime
from fastapi import APIRouter, HTTPException, Query, Path, BackgroundTasks, Body
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from services.incident_orchestrator import IncidentOrchestrator
from services.github_service import GitHubService
from services.email_service import EmailService
from services.feedback_learning_service import FeedbackLearningService
from config import settings

logger = logging.getLogger(__name__)

# Create API router
enhanced_api_router = APIRouter(prefix="/api/v1/enhanced", tags=["enhanced"])

# Initialize orchestrator
orchestrator = IncidentOrchestrator()
github_service = GitHubService()
feedback_service = FeedbackLearningService()


# Pydantic Models
class AlertBatch(BaseModel):
    alerts: List[Dict[str, Any]]
    auto_create_pr: bool = False
    auto_create_incidents: bool = True


class FeedbackSubmission(BaseModel):
    incident_id: str
    incident_data: Dict[str, Any]
    ai_predictions: Dict[str, Any]
    actual_outcome: Dict[str, Any]
    feedback: Optional[Dict[str, Any]] = None


class CommitCorrelationRequest(BaseModel):
    incident_data: Dict[str, Any]
    time_window_hours: int = 48


# Alert Processing Endpoints
@enhanced_api_router.post("/alerts/process")
async def process_alert_batch(
    alert_batch: AlertBatch,
    background_tasks: BackgroundTasks
) -> Dict[str, Any]:
    """
    Process a batch of alerts through the complete workflow:
    - Alert correlation and deduplication
    - Convert to actionable incidents
    - AI triage and analysis
    - Commit correlation
    - Automated PR creation (optional)
    - Email notifications
    """
    try:
        logger.info(f"Processing batch of {len(alert_batch.alerts)} alerts")
        
        # Process alerts through orchestrator
        result = await orchestrator.process_alerts(
            alerts=alert_batch.alerts,
            auto_create_incidents=alert_batch.auto_create_incidents,
            auto_create_pr=alert_batch.auto_create_pr
        )
        
        return {
            "status": "success",
            "workflow_id": result["workflow_id"],
            "summary": {
                "input_alerts": result["input_alerts"],
                "actionable_incidents": result["actionable_incidents"],
                "noise_reduction": result["noise_reduction"]
            },
            "incidents": result["incidents"],
            "message": f"Processed {result['input_alerts']} alerts into {result['actionable_incidents']} incidents"
        }
        
    except Exception as e:
        logger.error(f"Error processing alert batch: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@enhanced_api_router.post("/alerts/correlate")
async def correlate_alerts(
    alerts: List[Dict[str, Any]] = Body(...),
    time_window_minutes: int = Query(15, ge=1, le=120),
    similarity_threshold: float = Query(0.7, ge=0.0, le=1.0)
) -> Dict[str, Any]:
    """
    Correlate alerts and identify patterns without creating incidents
    """
    try:
        correlation_result = await orchestrator.alert_correlation_service.correlate_alerts(
            alerts=alerts,
            time_window_minutes=time_window_minutes,
            similarity_threshold=similarity_threshold
        )
        
        return {
            "status": "success",
            "correlation_result": correlation_result
        }
        
    except Exception as e:
        logger.error(f"Error correlating alerts: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


# Commit Correlation Endpoints
@enhanced_api_router.post("/commits/correlate")
async def correlate_commits_with_incident(
    request: CommitCorrelationRequest
) -> Dict[str, Any]:
    """
    Correlate recent code commits with an incident
    """
    try:
        # Get recent commits
        incident_time = datetime.utcnow()
        commits = await github_service.get_recent_commits(
            since=incident_time - timedelta(hours=request.time_window_hours),
            until=incident_time
        )
        
        # Correlate with incident
        correlation = await orchestrator.commit_telemetry_service.correlate_incident_with_commits(
            incident_data=request.incident_data,
            commits=commits,
            time_window_hours=request.time_window_hours
        )
        
        return {
            "status": "success",
            "correlation": correlation
        }
        
    except Exception as e:
        logger.error(f"Error correlating commits: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@enhanced_api_router.get("/commits/recent")
async def get_recent_commits(
    hours: int = Query(24, ge=1, le=168),
    repo: Optional[str] = Query(None)
) -> Dict[str, Any]:
    """
    Get recent commits from GitHub
    """
    try:
        from datetime import timedelta
        
        since = datetime.utcnow() - timedelta(hours=hours)
        commits = await github_service.get_recent_commits(
            repo=repo,
            since=since,
            limit=100
        )
        
        return {
            "status": "success",
            "commits": commits,
            "count": len(commits),
            "time_range_hours": hours
        }
        
    except Exception as e:
        logger.error(f"Error getting recent commits: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


# Pull Request Endpoints
@enhanced_api_router.post("/pull-requests/create")
async def create_fix_pull_request(
    incident_id: str = Body(...),
    incident_title: str = Body(...),
    root_cause: str = Body(...),
    fix_suggestions: Dict[str, Any] = Body(...),
    affected_systems: List[str] = Body(...),
    correlated_commits: Optional[List[Dict[str, Any]]] = Body(None)
) -> Dict[str, Any]:
    """
    Create an automated pull request with fix suggestions
    """
    try:
        pr_result = await github_service.create_automated_fix_pr(
            incident_id=incident_id,
            incident_title=incident_title,
            root_cause=root_cause,
            fix_suggestions=fix_suggestions,
            affected_systems=affected_systems,
            correlated_commits=correlated_commits
        )
        
        return {
            "status": "success",
            "pull_request": pr_result
        }
        
    except Exception as e:
        logger.error(f"Error creating pull request: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@enhanced_api_router.get("/pull-requests/{pr_number}")
async def get_pull_request_status(
    pr_number: int = Path(...),
    repo: Optional[str] = Query(None)
) -> Dict[str, Any]:
    """
    Get status of a pull request
    """
    try:
        pr_status = await github_service.get_pull_request_status(
            pr_number=pr_number,
            repo=repo
        )
        
        return {
            "status": "success",
            "pull_request": pr_status
        }
        
    except Exception as e:
        logger.error(f"Error getting PR status: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


# Feedback and Learning Endpoints
@enhanced_api_router.post("/feedback/submit")
async def submit_incident_feedback(
    feedback: FeedbackSubmission
) -> Dict[str, Any]:
    """
    Submit feedback on incident outcome for learning
    """
    try:
        result = await orchestrator.record_incident_feedback(
            incident_id=feedback.incident_id,
            incident_data=feedback.incident_data,
            ai_predictions=feedback.ai_predictions,
            actual_outcome=feedback.actual_outcome,
            feedback=feedback.feedback
        )
        
        return {
            "status": "success",
            "feedback_recorded": result
        }
        
    except Exception as e:
        logger.error(f"Error submitting feedback: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@enhanced_api_router.get("/feedback/metrics")
async def get_learning_metrics() -> Dict[str, Any]:
    """
    Get AI performance metrics and learning progress
    """
    try:
        metrics = await orchestrator.get_performance_metrics()
        
        return {
            "status": "success",
            "metrics": metrics
        }
        
    except Exception as e:
        logger.error(f"Error getting metrics: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@enhanced_api_router.get("/knowledge/institutional")
async def get_institutional_knowledge(
    incident_type: Optional[str] = Query(None),
    root_cause: Optional[str] = Query(None),
    limit: int = Query(10, ge=1, le=50)
) -> Dict[str, Any]:
    """
    Get institutional knowledge for incident handling
    """
    try:
        knowledge = await feedback_service.get_institutional_knowledge(
            incident_type=incident_type,
            root_cause=root_cause,
            limit=limit
        )
        
        return {
            "status": "success",
            "knowledge": knowledge
        }
        
    except Exception as e:
        logger.error(f"Error getting institutional knowledge: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@enhanced_api_router.get("/knowledge/improvements")
async def get_suggested_improvements() -> Dict[str, Any]:
    """
    Get suggested improvements based on learning
    """
    try:
        improvements = await feedback_service.suggest_improvements()
        
        return {
            "status": "success",
            "suggestions": improvements
        }
        
    except Exception as e:
        logger.error(f"Error getting improvements: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


# Notification Endpoints
@enhanced_api_router.post("/notifications/test")
async def test_email_notification(
    recipient: str = Query(...),
    notification_type: str = Query("alert", regex="^(alert|rca|fix|resolved)$")
) -> Dict[str, Any]:
    """
    Test email notification functionality
    """
    try:
        email_service = orchestrator.email_service
        
        test_incident = {
            "id": "TEST-001",
            "title": "Test Incident",
            "description": "This is a test incident",
            "severity": "medium",
            "created_at": datetime.utcnow().isoformat()
        }
        
        if notification_type == "alert":
            result = await email_service.send_incident_alert(
                incident_data=test_incident,
                recipients=[recipient]
            )
        elif notification_type == "rca":
            result = await email_service.send_root_cause_analysis(
                incident_data=test_incident,
                rca_data={"root_cause": "Test root cause", "confidence": 85},
                recipients=[recipient]
            )
        elif notification_type == "fix":
            result = await email_service.send_fix_suggestions(
                incident_data=test_incident,
                fix_data={"immediate_fixes": ["Test fix 1", "Test fix 2"]},
                recipients=[recipient]
            )
        else:
            result = await email_service.send_incident_resolved(
                incident_data=test_incident,
                resolution_notes="Test resolution",
                recipients=[recipient]
            )
        
        return {
            "status": "success" if result else "failed",
            "notification_sent": result,
            "recipient": recipient,
            "type": notification_type
        }
        
    except Exception as e:
        logger.error(f"Error testing notification: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


# Workflow Status Endpoint
@enhanced_api_router.get("/workflow/status")
async def get_workflow_status() -> Dict[str, Any]:
    """
    Get current status of all workflow services
    """
    try:
        status = {
            "timestamp": datetime.utcnow().isoformat(),
            "services": {}
        }
        
        # Test each service
        try:
            status["services"]["github"] = "connected" if await github_service.test_connection() else "disconnected"
        except:
            status["services"]["github"] = "error"
        
        try:
            status["services"]["email"] = "connected" if await orchestrator.email_service.test_connection() else "disconnected"
        except:
            status["services"]["email"] = "error"
        
        try:
            status["services"]["splunk"] = "connected" if await orchestrator.splunk_service.test_connection() else "disconnected"
        except:
            status["services"]["splunk"] = "error"
        
        try:
            status["services"]["servicenow"] = "connected" if await orchestrator.servicenow_service.test_connection() else "disconnected"
        except:
            status["services"]["servicenow"] = "error"
        
        # Get learning metrics
        try:
            metrics = await orchestrator.get_performance_metrics()
            status["learning_metrics"] = metrics
        except:
            status["learning_metrics"] = {"error": "Unable to retrieve metrics"}
        
        return status
        
    except Exception as e:
        logger.error(f"Error getting workflow status: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


# Import timedelta for commit correlation
from datetime import timedelta

