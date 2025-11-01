#!/usr/bin/env python3
"""
Full Workflow Example - Intelligent Incident Manager

This script demonstrates the complete incident management workflow:
1. Simulate incoming alerts
2. Process through correlation
3. AI triage and analysis
4. Commit correlation
5. Automated PR creation
6. Email notifications
7. Feedback submission

Usage:
    python examples/full_workflow_example.py
"""

import asyncio
import httpx
from datetime import datetime, timedelta
from typing import List, Dict, Any
import json


class IncidentWorkflowDemo:
    """Demonstrates the complete incident workflow"""
    
    def __init__(self, base_url: str = "http://localhost:8000"):
        self.base_url = base_url
        self.client = None
    
    async def __aenter__(self):
        self.client = httpx.AsyncClient(timeout=60.0)
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        if self.client:
            await self.client.aclose()
    
    def generate_sample_alerts(self) -> List[Dict[str, Any]]:
        """Generate realistic sample alerts"""
        now = datetime.utcnow()
        
        alerts = [
            # Database alerts
            {
                "timestamp": (now - timedelta(minutes=15)).isoformat() + "Z",
                "severity": "medium",
                "title": "Database connection pool warning",
                "message": "Connection pool at 75% capacity on db-primary",
                "affected_systems": ["db-primary"],
                "source": "monitoring",
                "tags": ["database", "performance"]
            },
            {
                "timestamp": (now - timedelta(minutes=12)).isoformat() + "Z",
                "severity": "high",
                "title": "Database connection pool critical",
                "message": "Connection pool at 95% capacity on db-primary",
                "affected_systems": ["db-primary"],
                "source": "monitoring",
                "tags": ["database", "performance"]
            },
            {
                "timestamp": (now - timedelta(minutes=10)).isoformat() + "Z",
                "severity": "critical",
                "title": "Database connection timeout",
                "message": "Multiple connection timeout errors on db-primary",
                "affected_systems": ["db-primary"],
                "source": "splunk",
                "tags": ["database", "error"]
            },
            # Application alerts (caused by database issues)
            {
                "timestamp": (now - timedelta(minutes=9)).isoformat() + "Z",
                "severity": "high",
                "title": "API response time degraded",
                "message": "API response time > 5 seconds on api-server-01",
                "affected_systems": ["api-server-01"],
                "source": "monitoring",
                "tags": ["application", "performance"]
            },
            {
                "timestamp": (now - timedelta(minutes=8)).isoformat() + "Z",
                "severity": "high",
                "title": "HTTP 500 errors increasing",
                "message": "500 error rate increased to 15% on api-server-01",
                "affected_systems": ["api-server-01"],
                "source": "monitoring",
                "tags": ["application", "error"]
            },
            {
                "timestamp": (now - timedelta(minutes=7)).isoformat() + "Z",
                "severity": "critical",
                "title": "Service health check failing",
                "message": "Health check endpoint returning 503 on api-server-01",
                "affected_systems": ["api-server-01"],
                "source": "monitoring",
                "tags": ["application", "availability"]
            },
            # User impact
            {
                "timestamp": (now - timedelta(minutes=5)).isoformat() + "Z",
                "severity": "critical",
                "title": "User login failures",
                "message": "Login failure rate at 80%",
                "affected_systems": ["auth-service", "api-server-01"],
                "source": "monitoring",
                "tags": ["application", "user-impact"]
            },
            # Unrelated noise
            {
                "timestamp": (now - timedelta(minutes=20)).isoformat() + "Z",
                "severity": "low",
                "title": "Disk space warning",
                "message": "Disk usage at 70% on backup-server",
                "affected_systems": ["backup-server"],
                "source": "monitoring",
                "tags": ["infrastructure", "disk"]
            },
            {
                "timestamp": (now - timedelta(minutes=18)).isoformat() + "Z",
                "severity": "low",
                "title": "Certificate expiring soon",
                "message": "SSL certificate expires in 30 days",
                "affected_systems": ["web-server-02"],
                "source": "monitoring",
                "tags": ["infrastructure", "security"]
            }
        ]
        
        return alerts
    
    async def step1_check_health(self):
        """Step 1: Verify system health"""
        print("\n" + "="*70)
        print("STEP 1: Checking System Health")
        print("="*70)
        
        response = await self.client.get(f"{self.base_url}/api/v1/enhanced/workflow/status")
        status = response.json()
        
        print(f"\n✓ Timestamp: {status['timestamp']}")
        print("\nService Status:")
        for service, state in status['services'].items():
            icon = "✓" if state == "connected" else "✗"
            print(f"  {icon} {service.capitalize()}: {state}")
        
        if 'learning_metrics' in status and not status['learning_metrics'].get('error'):
            metrics = status['learning_metrics']
            print(f"\nLearning Metrics:")
            print(f"  • Triage Accuracy: {metrics.get('triage_accuracy', 0):.1%}")
            print(f"  • RCA Accuracy: {metrics.get('rca_accuracy', 0):.1%}")
            print(f"  • Fix Success Rate: {metrics.get('fix_success_rate', 0):.1%}")
            print(f"  • Knowledge Base: {metrics.get('knowledge_base_size', 0)} successful fixes")
        
        return status
    
    async def step2_process_alerts(self, alerts: List[Dict[str, Any]]):
        """Step 2: Process alerts through the workflow"""
        print("\n" + "="*70)
        print("STEP 2: Processing Alerts Through Full Workflow")
        print("="*70)
        
        print(f"\nInput: {len(alerts)} alerts")
        print("\nAlert Summary:")
        severity_counts = {}
        for alert in alerts:
            sev = alert['severity']
            severity_counts[sev] = severity_counts.get(sev, 0) + 1
        
        for sev, count in sorted(severity_counts.items(), 
                                 key=lambda x: ['low', 'medium', 'high', 'critical'].index(x[0]), 
                                 reverse=True):
            print(f"  • {sev.capitalize()}: {count}")
        
        print("\nProcessing through orchestrator...")
        
        response = await self.client.post(
            f"{self.base_url}/api/v1/enhanced/alerts/process",
            json={
                "alerts": alerts,
                "auto_create_pr": True,  # Enable automated PR creation
                "auto_create_incidents": True
            }
        )
        
        result = response.json()
        
        print(f"\n✓ Workflow ID: {result['workflow_id']}")
        print(f"\n📊 Results:")
        print(f"  • Input Alerts: {result['summary']['input_alerts']}")
        print(f"  • Actionable Incidents: {result['summary']['actionable_incidents']}")
        print(f"  • Noise Reduction: {result['summary']['noise_reduction']}")
        
        return result
    
    async def step3_analyze_incidents(self, workflow_result: Dict[str, Any]):
        """Step 3: Analyze created incidents"""
        print("\n" + "="*70)
        print("STEP 3: Analyzing Created Incidents")
        print("="*70)
        
        incidents = workflow_result.get('incidents', [])
        
        for i, incident in enumerate(incidents, 1):
            print(f"\n{'─'*70}")
            print(f"Incident #{i}: {incident['incident_id']}")
            print(f"{'─'*70}")
            
            print(f"\n📋 Basic Info:")
            print(f"  • Title: {incident['title']}")
            print(f"  • Severity: {incident['severity']}")
            print(f"  • Affected Systems: {', '.join(incident['affected_systems'])}")
            
            if incident.get('servicenow_number'):
                print(f"  • ServiceNow: {incident['servicenow_number']}")
            
            print(f"\n🔄 Processing Stages:")
            for stage, status in incident.get('stages', {}).items():
                icon = "✓" if status == "success" else "✗" if status == "failed" else "○"
                print(f"  {icon} {stage.replace('_', ' ').title()}: {status}")
            
            # Triage Analysis
            if 'triage' in incident:
                triage = incident['triage']
                print(f"\n🎯 Triage Analysis:")
                print(f"  • Priority: {triage.get('priority')}")
                print(f"  • Category: {triage.get('category')}")
                print(f"  • Assignment Group: {triage.get('assignment_group', 'N/A')}")
                print(f"  • Confidence: {triage.get('confidence')}%")
            
            # Root Cause Analysis
            if 'root_cause_analysis' in incident:
                rca = incident['root_cause_analysis']
                print(f"\n🔍 Root Cause Analysis:")
                print(f"  • Root Cause: {rca.get('root_cause')}")
                print(f"  • Confidence: {rca.get('confidence')}%")
                if rca.get('evidence'):
                    print(f"  • Evidence: {len(rca['evidence'])} items")
            
            # Commit Correlation
            if 'commit_correlation' in incident:
                cc = incident['commit_correlation']
                print(f"\n🔗 Commit Correlation:")
                print(f"  • Commits Analyzed: {cc.get('total_commits_analyzed', 0)}")
                print(f"  • High Confidence Matches: {cc.get('high_confidence_matches', 0)}")
                print(f"  • Correlation Confidence: {cc.get('correlation_confidence', 0):.0%}")
                
                if cc.get('correlated_commits'):
                    top_commit = cc['correlated_commits'][0]
                    commit_info = top_commit['commit']
                    print(f"\n  Top Correlated Commit:")
                    print(f"    • SHA: {commit_info['sha'][:7]}")
                    print(f"    • Author: {commit_info.get('author', 'unknown')}")
                    print(f"    • Message: {commit_info.get('message', '')[:60]}...")
                    print(f"    • Score: {top_commit['correlation_score']['total_score']}/50")
            
            # Fix Suggestions
            if 'fix_suggestions' in incident:
                fixes = incident['fix_suggestions']
                print(f"\n🔧 Fix Suggestions:")
                if fixes.get('immediate_fixes'):
                    print(f"  Immediate Fixes:")
                    for fix in fixes['immediate_fixes'][:3]:
                        print(f"    • {fix}")
                print(f"  • Risk Assessment: {fixes.get('risk_assessment')}")
                print(f"  • Success Probability: {fixes.get('success_probability')}%")
                if fixes.get('knowledge_enhanced'):
                    print(f"  ✨ Enhanced with institutional knowledge")
            
            # Pull Request
            if 'pull_request' in incident:
                pr = incident['pull_request']['pull_request']
                print(f"\n🤖 Automated Pull Request:")
                print(f"  • PR #{pr['number']}: {pr['url']}")
                print(f"  • Branch: {incident['pull_request']['branch']['branch_name']}")
                print(f"  • Status: {pr['state']}")
    
    async def step4_get_metrics(self):
        """Step 4: Get updated performance metrics"""
        print("\n" + "="*70)
        print("STEP 4: Performance Metrics")
        print("="*70)
        
        response = await self.client.get(
            f"{self.base_url}/api/v1/enhanced/feedback/metrics"
        )
        
        metrics = response.json()['metrics']
        
        print(f"\n📊 Current Performance:")
        print(f"  • Triage Accuracy: {metrics.get('triage_accuracy', 0):.1%}")
        print(f"  • RCA Accuracy: {metrics.get('rca_accuracy', 0):.1%}")
        print(f"  • Fix Success Rate: {metrics.get('fix_success_rate', 0):.1%}")
        print(f"  • Total Incidents Learned: {metrics.get('total_incidents_learned', 0)}")
        print(f"  • Knowledge Base Size: {metrics.get('knowledge_base_size', 0)}")
        
        if metrics.get('trend'):
            print(f"\n📈 Trends:")
            for metric, trend in metrics['trend'].items():
                icon = "↑" if trend == "improving" else "↓" if trend == "declining" else "→"
                print(f"  {icon} {metric.replace('_', ' ').title()}: {trend}")
    
    async def step5_submit_feedback_example(self):
        """Step 5: Show how to submit feedback"""
        print("\n" + "="*70)
        print("STEP 5: Feedback Submission (Example)")
        print("="*70)
        
        print("\n📝 After resolving an incident, submit feedback like this:")
        
        example_feedback = {
            "incident_id": "INC-EXAMPLE-001",
            "incident_data": {
                "title": "Database Connection Pool Exhaustion",
                "severity": "high",
                "category": "database"
            },
            "ai_predictions": {
                "triage": {
                    "priority": "High",
                    "category": "database"
                },
                "root_cause": "Connection pool size insufficient",
                "fix_suggestions": {
                    "immediate_fixes": ["Increase pool size", "Restart service"]
                }
            },
            "actual_outcome": {
                "triage": {
                    "priority": "High",
                    "category": "database"
                },
                "root_cause": "Connection pool size reduced in config file",
                "resolution": {
                    "successful": True,
                    "fix_applied": "Reverted config change and increased pool size",
                    "time_to_resolve": "45 minutes"
                }
            },
            "feedback": {
                "comments": "AI correctly identified the root cause. The automated PR was helpful."
            }
        }
        
        print(f"\n{json.dumps(example_feedback, indent=2)}")
        print(f"\nEndpoint: POST /api/v1/enhanced/feedback/submit")
        print(f"\nThis helps the system learn and improve over time! 🎓")


async def main():
    """Run the complete workflow demonstration"""
    
    print("\n")
    print("="*70)
    print("  INTELLIGENT INCIDENT MANAGER - Full Workflow Demo")
    print("="*70)
    print("\nThis demo showcases the complete incident management workflow:")
    print("  1. System health check")
    print("  2. Alert processing & correlation")
    print("  3. AI triage & root cause analysis")
    print("  4. Commit correlation")
    print("  5. Automated PR creation")
    print("  6. Performance metrics")
    print("  7. Feedback mechanism")
    
    async with IncidentWorkflowDemo() as demo:
        try:
            # Step 1: Health check
            await demo.step1_check_health()
            
            # Step 2: Generate and process alerts
            alerts = demo.generate_sample_alerts()
            result = await demo.step2_process_alerts(alerts)
            
            # Step 3: Analyze incidents
            await demo.step3_analyze_incidents(result)
            
            # Step 4: Get metrics
            await demo.step4_get_metrics()
            
            # Step 5: Feedback example
            await demo.step5_submit_feedback_example()
            
            # Summary
            print("\n" + "="*70)
            print("WORKFLOW COMPLETE! ✅")
            print("="*70)
            print("\n🎉 Key Achievements:")
            print(f"  • Reduced {result['summary']['input_alerts']} alerts")
            print(f"  • To {result['summary']['actionable_incidents']} actionable incidents")
            print(f"  • Noise reduction: {result['summary']['noise_reduction']}")
            print(f"  • Automated root cause analysis")
            print(f"  • Generated fix suggestions")
            print(f"  • Created automated pull requests")
            
            print("\n💡 Next Steps:")
            print("  1. Review ServiceNow incidents")
            print("  2. Check GitHub pull requests")
            print("  3. Verify email notifications")
            print("  4. Submit feedback after resolution")
            print("  5. Monitor learning metrics")
            
            print("\n📖 Documentation:")
            print("  • Full Guide: INTEGRATION_GUIDE.md")
            print("  • Quick Start: QUICKSTART.md")
            print("  • API Docs: http://localhost:8000/docs")
            
            print("\n")
            
        except httpx.ConnectError:
            print("\n❌ Error: Could not connect to the API server")
            print("Please ensure the server is running: python main.py")
        except Exception as e:
            print(f"\n❌ Error: {str(e)}")
            print("Check the logs for more details")


if __name__ == "__main__":
    asyncio.run(main())

