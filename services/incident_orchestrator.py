# Incident Orchestration Service - Coordinates Full Incident Workflow

import asyncio
import logging
from typing import Dict, List, Any, Optional
from datetime import datetime

from config import settings
from services.ai_service import AITriageService
from services.alert_correlation_service import AlertCorrelationService
from services.commit_telemetry_service import CommitTelemetryCorrelationService
from services.github_service import GitHubService
from services.email_service import EmailService
from services.feedback_learning_service import FeedbackLearningService
from services.splunk_service import SplunkService
from services.servicenow_service import ServiceNowService

logger = logging.getLogger(__name__)


class IncidentOrchestrator:
    """
    Orchestrates the complete incident management workflow:
    1. Alert correlation and noise reduction
    2. AI-powered triage
    3. Root cause analysis with commit correlation
    4. Fix suggestions with institutional knowledge
    5. Automated PR creation
    6. Notifications
    7. Feedback learning
    """
    
    def __init__(self):
        # Initialize all services
        self.feedback_service = FeedbackLearningService()
        self.ai_service = AITriageService(feedback_service=self.feedback_service)
        self.alert_correlation_service = AlertCorrelationService()
        self.commit_telemetry_service = CommitTelemetryCorrelationService()
        self.github_service = GitHubService()
        self.email_service = EmailService()
        self.splunk_service = SplunkService()
        self.servicenow_service = ServiceNowService()
    
    async def process_alerts(
        self,
        alerts: List[Dict[str, Any]],
        auto_create_incidents: bool = True,
        auto_create_pr: bool = False
    ) -> Dict[str, Any]:
        """
        Process incoming alerts through the complete workflow
        
        Workflow:
        1. Correlate and deduplicate alerts
        2. Convert to actionable incidents
        3. Create incidents in ServiceNow
        4. Perform full incident analysis
        5. Send notifications
        """
        try:
            workflow_id = f"workflow_{datetime.utcnow().timestamp()}"
            logger.info(f"Starting incident workflow {workflow_id} for {len(alerts)} alerts")
            
            # Step 1: Alert Correlation and Noise Reduction
            correlation_result = await self.alert_correlation_service.correlate_alerts(
                alerts=alerts,
                time_window_minutes=settings.alert_time_window_minutes,
                similarity_threshold=settings.alert_similarity_threshold
            )
            
            logger.info(
                f"Alert correlation complete: {len(alerts)} alerts → "
                f"{len(correlation_result['actionable_incidents'])} actionable incidents "
                f"({correlation_result['noise_reduction_percentage']:.1f}% noise reduction)"
            )
            
            # Step 2: Process each actionable incident
            processed_incidents = []
            
            for incident_info in correlation_result["actionable_incidents"]:
                incident_result = await self._process_single_incident(
                    incident_info=incident_info,
                    auto_create_pr=auto_create_pr
                )
                processed_incidents.append(incident_result)
            
            # Step 3: Generate summary report
            summary = {
                "workflow_id": workflow_id,
                "timestamp": datetime.utcnow().isoformat(),
                "input_alerts": len(alerts),
                "actionable_incidents": len(processed_incidents),
                "noise_reduction": f"{correlation_result['noise_reduction_percentage']:.1f}%",
                "incidents": processed_incidents,
                "correlation_analysis": {
                    "correlated_groups": len(correlation_result["correlated_groups"]),
                    "recurring_patterns": correlation_result.get("recurring_patterns", [])
                },
                "workflow_status": "completed"
            }
            
            logger.info(f"Incident workflow {workflow_id} completed successfully")
            return summary
            
        except Exception as e:
            logger.error(f"Error in incident workflow: {str(e)}")
            return {
                "workflow_id": workflow_id,
                "status": "failed",
                "error": str(e),
                "processed_incidents": len(processed_incidents) if 'processed_incidents' in locals() else 0
            }
    
    async def _process_single_incident(
        self,
        incident_info: Dict[str, Any],
        auto_create_pr: bool = False
    ) -> Dict[str, Any]:
        """Process a single incident through the full workflow"""
        try:
            incident_id = f"INC-{datetime.utcnow().timestamp()}"
            logger.info(f"Processing incident {incident_id}: {incident_info['title']}")
            
            result = {
                "incident_id": incident_id,
                "title": incident_info["title"],
                "severity": incident_info["severity"],
                "affected_systems": incident_info["affected_systems"],
                "stages": {}
            }
            
            # Stage 1: Create incident in ServiceNow
            try:
                servicenow_incident = await self._create_servicenow_incident(incident_info)
                result["servicenow_id"] = servicenow_incident.get("sys_id")
                result["servicenow_number"] = servicenow_incident.get("number")
                result["stages"]["servicenow_creation"] = "success"
                logger.info(f"Created ServiceNow incident: {servicenow_incident.get('number')}")
            except Exception as e:
                logger.error(f"ServiceNow creation failed: {str(e)}")
                result["stages"]["servicenow_creation"] = "failed"
            
            # Stage 2: AI Triage
            try:
                incident_data = {
                    "id": incident_id,
                    "title": incident_info["title"],
                    "description": incident_info["description"],
                    "severity": incident_info["severity"],
                    "affected_systems": incident_info["affected_systems"],
                    "created_at": datetime.utcnow().isoformat()
                }
                
                triage_result = await self.ai_service.triage_incident(
                    incident_data=incident_data,
                    context_data=incident_info.get("group", {})
                )
                result["triage"] = triage_result
                result["stages"]["triage"] = "success"
                logger.info(f"Triage completed: Priority={triage_result['priority']}, Confidence={triage_result['confidence']}%")
            except Exception as e:
                logger.error(f"Triage failed: {str(e)}")
                result["stages"]["triage"] = "failed"
            
            # Stage 3: Collect telemetry data
            try:
                log_data = await self._collect_logs(incident_info["affected_systems"])
                result["log_data_collected"] = len(log_data)
                result["stages"]["log_collection"] = "success"
            except Exception as e:
                logger.error(f"Log collection failed: {str(e)}")
                log_data = []
                result["stages"]["log_collection"] = "failed"
            
            # Stage 4: Get recent commits
            try:
                incident_time = datetime.utcnow()
                commits = await self.github_service.get_recent_commits(
                    since=incident_time - timedelta(hours=settings.commit_correlation_time_window_hours),
                    until=incident_time
                )
                result["commits_analyzed"] = len(commits)
                result["stages"]["commit_collection"] = "success"
            except Exception as e:
                logger.error(f"Commit collection failed: {str(e)}")
                commits = []
                result["stages"]["commit_collection"] = "failed"
            
            # Stage 5: Commit-Telemetry Correlation
            try:
                if commits:
                    commit_correlation = await self.commit_telemetry_service.correlate_incident_with_commits(
                        incident_data=incident_data,
                        commits=commits,
                        log_data=log_data
                    )
                    result["commit_correlation"] = commit_correlation
                    result["stages"]["commit_correlation"] = "success"
                    logger.info(f"Commit correlation: {commit_correlation['high_confidence_matches']} high-confidence matches")
                else:
                    result["commit_correlation"] = {"correlated_commits": []}
                    result["stages"]["commit_correlation"] = "skipped"
            except Exception as e:
                logger.error(f"Commit correlation failed: {str(e)}")
                result["stages"]["commit_correlation"] = "failed"
            
            # Stage 6: Root Cause Analysis
            try:
                rca_result = await self.ai_service.perform_root_cause_analysis(
                    incident_data=incident_data,
                    log_data=log_data,
                    metric_data=[],
                    historical_data=result.get("triage", {}).get("similar_incidents", [])
                )
                result["root_cause_analysis"] = rca_result
                result["stages"]["rca"] = "success"
                logger.info(f"RCA completed: {rca_result['root_cause']} (Confidence: {rca_result['confidence']}%)")
            except Exception as e:
                logger.error(f"RCA failed: {str(e)}")
                result["stages"]["rca"] = "failed"
                rca_result = {"root_cause": "Unknown", "confidence": 0}
            
            # Stage 7: Generate Fix Suggestions
            try:
                fix_suggestions = await self.ai_service.generate_fix_suggestions(
                    root_cause=rca_result["root_cause"],
                    affected_systems=incident_info["affected_systems"],
                    incident_type=triage_result.get("category") if "triage_result" in locals() else None,
                    severity=incident_info["severity"]
                )
                result["fix_suggestions"] = fix_suggestions
                result["stages"]["fix_suggestions"] = "success"
                logger.info(f"Fix suggestions generated: {len(fix_suggestions.get('immediate_fixes', []))} immediate fixes")
            except Exception as e:
                logger.error(f"Fix suggestion generation failed: {str(e)}")
                result["stages"]["fix_suggestions"] = "failed"
                fix_suggestions = {}
            
            # Stage 8: Create Automated PR (if enabled)
            if auto_create_pr and fix_suggestions:
                try:
                    pr_result = await self.github_service.create_automated_fix_pr(
                        incident_id=incident_id,
                        incident_title=incident_info["title"],
                        root_cause=rca_result["root_cause"],
                        fix_suggestions=fix_suggestions,
                        affected_systems=incident_info["affected_systems"],
                        correlated_commits=result.get("commit_correlation", {}).get("correlated_commits", [])
                    )
                    result["pull_request"] = pr_result
                    result["stages"]["pr_creation"] = "success"
                    logger.info(f"Automated PR created: {pr_result['pull_request']['url']}")
                except Exception as e:
                    logger.error(f"PR creation failed: {str(e)}")
                    result["stages"]["pr_creation"] = "failed"
            
            # Stage 9: Send Notifications
            try:
                await self._send_notifications(
                    incident_info=incident_info,
                    incident_data=incident_data,
                    triage_result=result.get("triage"),
                    rca_result=result.get("root_cause_analysis"),
                    fix_suggestions=result.get("fix_suggestions"),
                    pr_info=result.get("pull_request")
                )
                result["stages"]["notifications"] = "success"
            except Exception as e:
                logger.error(f"Notification failed: {str(e)}")
                result["stages"]["notifications"] = "failed"
            
            # Stage 10: Update ServiceNow with findings
            if result.get("servicenow_id"):
                try:
                    await self._update_servicenow_with_analysis(
                        sys_id=result["servicenow_id"],
                        triage=result.get("triage"),
                        rca=result.get("root_cause_analysis"),
                        fixes=result.get("fix_suggestions"),
                        pr_info=result.get("pull_request")
                    )
                    result["stages"]["servicenow_update"] = "success"
                except Exception as e:
                    logger.error(f"ServiceNow update failed: {str(e)}")
                    result["stages"]["servicenow_update"] = "failed"
            
            result["processing_status"] = "completed"
            result["processing_time"] = datetime.utcnow().isoformat()
            
            return result
            
        except Exception as e:
            logger.error(f"Error processing incident: {str(e)}")
            return {
                "incident_id": incident_id if 'incident_id' in locals() else "unknown",
                "processing_status": "failed",
                "error": str(e)
            }
    
    async def _create_servicenow_incident(
        self,
        incident_info: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Create incident in ServiceNow"""
        incident_data = {
            "short_description": incident_info["title"],
            "description": incident_info["description"],
            "urgency": "1" if incident_info["severity"] == "critical" else "2" if incident_info["severity"] == "high" else "3",
            "impact": "1" if incident_info["severity"] == "critical" else "2" if incident_info["severity"] == "high" else "3",
            "category": "Infrastructure",
            "assignment_group": incident_info.get("assignment_group", "")
        }
        
        return await self.servicenow_service.create_incident(incident_data)
    
    async def _collect_logs(
        self,
        affected_systems: List[str],
        time_window_minutes: int = 30
    ) -> List[Dict[str, Any]]:
        """Collect logs from Splunk for affected systems"""
        try:
            system_query = " OR ".join([f'host="{system}"' for system in affected_systems])
            query = f"index=* ({system_query}) | head 100"
            
            logs = await self.splunk_service.search_logs(
                query=query,
                earliest_time=f"-{time_window_minutes}m",
                latest_time="now"
            )
            
            return logs
            
        except Exception as e:
            logger.error(f"Error collecting logs: {str(e)}")
            return []
    
    async def _send_notifications(
        self,
        incident_info: Dict[str, Any],
        incident_data: Dict[str, Any],
        triage_result: Dict[str, Any] = None,
        rca_result: Dict[str, Any] = None,
        fix_suggestions: Dict[str, Any] = None,
        pr_info: Dict[str, Any] = None
    ):
        """Send email notifications for incident"""
        try:
            # Get recipients
            recipients = settings.notification_recipients.split(",") if settings.notification_recipients else []
            
            if not recipients:
                logger.warning("No notification recipients configured")
                return
            
            # Send incident alert
            if settings.notification_on_high_severity and incident_info["severity"] in ["critical", "high"]:
                await self.email_service.send_incident_alert(
                    incident_data=incident_data,
                    recipients=recipients,
                    triage_data=triage_result
                )
            
            # Send RCA notification
            if rca_result:
                await self.email_service.send_root_cause_analysis(
                    incident_data=incident_data,
                    rca_data=rca_result,
                    recipients=recipients
                )
            
            # Send fix suggestions with PR info
            if fix_suggestions:
                await self.email_service.send_fix_suggestions(
                    incident_data=incident_data,
                    fix_data=fix_suggestions,
                    recipients=recipients,
                    pr_info=pr_info
                )
            
        except Exception as e:
            logger.error(f"Error sending notifications: {str(e)}")
    
    async def _update_servicenow_with_analysis(
        self,
        sys_id: str,
        triage: Dict[str, Any] = None,
        rca: Dict[str, Any] = None,
        fixes: Dict[str, Any] = None,
        pr_info: Dict[str, Any] = None
    ):
        """Update ServiceNow incident with AI analysis results"""
        try:
            work_notes = "=== AI Analysis Results ===\n\n"
            
            if triage:
                work_notes += f"**Triage Analysis**\n"
                work_notes += f"Priority: {triage.get('priority')}\n"
                work_notes += f"Category: {triage.get('category')}\n"
                work_notes += f"Assignment Group: {triage.get('assignment_group')}\n"
                work_notes += f"Confidence: {triage.get('confidence')}%\n\n"
            
            if rca:
                work_notes += f"**Root Cause Analysis**\n"
                work_notes += f"{rca.get('root_cause')}\n"
                work_notes += f"Confidence: {rca.get('confidence')}%\n\n"
            
            if fixes:
                work_notes += f"**Fix Suggestions**\n"
                for fix in fixes.get('immediate_fixes', [])[:3]:
                    work_notes += f"- {fix}\n"
                work_notes += "\n"
            
            if pr_info:
                work_notes += f"**Automated PR Created**\n"
                work_notes += f"PR URL: {pr_info.get('pull_request', {}).get('url')}\n"
            
            await self.servicenow_service.add_work_note(sys_id, work_notes)
            
        except Exception as e:
            logger.error(f"Error updating ServiceNow: {str(e)}")
    
    async def record_incident_feedback(
        self,
        incident_id: str,
        incident_data: Dict[str, Any],
        ai_predictions: Dict[str, Any],
        actual_outcome: Dict[str, Any],
        feedback: Dict[str, Any] = None
    ) -> Dict[str, Any]:
        """Record incident outcome for learning"""
        return await self.feedback_service.record_incident_outcome(
            incident_id=incident_id,
            incident_data=incident_data,
            ai_predictions=ai_predictions,
            actual_outcome=actual_outcome,
            feedback=feedback
        )
    
    async def get_performance_metrics(self) -> Dict[str, Any]:
        """Get performance metrics from feedback service"""
        return await self.feedback_service.get_performance_metrics()
    
    async def get_institutional_knowledge(
        self,
        incident_type: str = None,
        root_cause: str = None
    ) -> Dict[str, Any]:
        """Get institutional knowledge for incident type"""
        return await self.feedback_service.get_institutional_knowledge(
            incident_type=incident_type,
            root_cause=root_cause
        )


# Import timedelta
from datetime import timedelta

