# Email Notification Service

import asyncio
import logging
from typing import Dict, List, Any, Optional
from datetime import datetime
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.base import MIMEBase
from email import encoders
import aiosmtplib

from config import settings

logger = logging.getLogger(__name__)


class EmailService:
    """Service for sending email notifications"""
    
    def __init__(self):
        self.smtp_host = settings.smtp_host
        self.smtp_port = settings.smtp_port
        self.smtp_username = settings.smtp_username
        self.smtp_password = settings.smtp_password
        self.smtp_use_tls = settings.smtp_use_tls
        self.from_email = settings.smtp_from_email
    
    async def send_email(
        self,
        to_emails: List[str],
        subject: str,
        body: str,
        html_body: str = None,
        cc_emails: List[str] = None,
        attachments: List[Dict[str, Any]] = None
    ) -> bool:
        """Send email notification"""
        try:
            # Create message
            message = MIMEMultipart("alternative")
            message["From"] = self.from_email
            message["To"] = ", ".join(to_emails)
            message["Subject"] = subject
            
            if cc_emails:
                message["Cc"] = ", ".join(cc_emails)
            
            # Add body
            text_part = MIMEText(body, "plain")
            message.attach(text_part)
            
            if html_body:
                html_part = MIMEText(html_body, "html")
                message.attach(html_part)
            
            # Add attachments if provided
            if attachments:
                for attachment in attachments:
                    part = MIMEBase("application", "octet-stream")
                    part.set_payload(attachment.get("content", b""))
                    encoders.encode_base64(part)
                    part.add_header(
                        "Content-Disposition",
                        f"attachment; filename= {attachment.get('filename', 'attachment')}"
                    )
                    message.attach(part)
            
            # Send email
            all_recipients = to_emails + (cc_emails or [])
            
            if self.smtp_use_tls:
                await aiosmtplib.send(
                    message,
                    hostname=self.smtp_host,
                    port=self.smtp_port,
                    username=self.smtp_username,
                    password=self.smtp_password,
                    use_tls=True
                )
            else:
                await aiosmtplib.send(
                    message,
                    hostname=self.smtp_host,
                    port=self.smtp_port,
                    username=self.smtp_username,
                    password=self.smtp_password
                )
            
            logger.info(f"Email sent successfully to {', '.join(to_emails)}")
            return True
            
        except Exception as e:
            logger.error(f"Error sending email: {str(e)}")
            return False
    
    async def send_incident_alert(
        self,
        incident_data: Dict[str, Any],
        recipients: List[str],
        triage_data: Dict[str, Any] = None
    ) -> bool:
        """Send incident alert notification"""
        try:
            incident_id = incident_data.get("id", "Unknown")
            title = incident_data.get("title", "Untitled Incident")
            severity = incident_data.get("severity", "medium")
            
            subject = f"🚨 [{severity.upper()}] Incident Alert: {title}"
            
            # Plain text body
            body = f"""
Incident Alert
==============

Incident ID: {incident_id}
Title: {title}
Severity: {severity}
Status: {incident_data.get('status', 'new')}
Created: {incident_data.get('created_at', 'Unknown')}

Description:
{incident_data.get('description', 'No description provided')}
"""
            
            if triage_data:
                body += f"""
AI Triage Analysis:
-------------------
Priority: {triage_data.get('priority', 'Unknown')}
Urgency: {triage_data.get('urgency', 'Unknown')}
Impact: {triage_data.get('impact', 'Unknown')}
Category: {triage_data.get('category', 'Unknown')}
Assignment Group: {triage_data.get('assignment_group', 'Unassigned')}
Confidence: {triage_data.get('confidence', 0)}%

Reasoning:
{triage_data.get('reasoning', 'No reasoning provided')}
"""
            
            body += f"""

View incident: {settings.app_base_url}/incidents/{incident_id}

---
This is an automated notification from Intelligent Incident Manager
"""
            
            # HTML body
            severity_color = {
                "critical": "#dc3545",
                "high": "#fd7e14",
                "medium": "#ffc107",
                "low": "#28a745"
            }.get(severity.lower(), "#6c757d")
            
            html_body = f"""
<!DOCTYPE html>
<html>
<head>
    <style>
        body {{ font-family: Arial, sans-serif; line-height: 1.6; color: #333; }}
        .header {{ background-color: {severity_color}; color: white; padding: 20px; border-radius: 5px; }}
        .content {{ padding: 20px; background-color: #f8f9fa; margin: 20px 0; border-radius: 5px; }}
        .field {{ margin: 10px 0; }}
        .label {{ font-weight: bold; color: #495057; }}
        .value {{ color: #212529; }}
        .triage {{ background-color: #e7f3ff; padding: 15px; border-left: 4px solid #0066cc; margin: 15px 0; }}
        .button {{ 
            display: inline-block; 
            padding: 10px 20px; 
            background-color: #007bff; 
            color: white; 
            text-decoration: none; 
            border-radius: 5px; 
            margin-top: 15px;
        }}
        .footer {{ color: #6c757d; font-size: 12px; margin-top: 20px; }}
    </style>
</head>
<body>
    <div class="header">
        <h2>🚨 Incident Alert: {title}</h2>
        <p>Severity: {severity.upper()}</p>
    </div>
    
    <div class="content">
        <div class="field">
            <span class="label">Incident ID:</span> 
            <span class="value">{incident_id}</span>
        </div>
        <div class="field">
            <span class="label">Status:</span> 
            <span class="value">{incident_data.get('status', 'new')}</span>
        </div>
        <div class="field">
            <span class="label">Created:</span> 
            <span class="value">{incident_data.get('created_at', 'Unknown')}</span>
        </div>
        <div class="field">
            <span class="label">Description:</span><br>
            <span class="value">{incident_data.get('description', 'No description provided')}</span>
        </div>
"""
            
            if triage_data:
                html_body += f"""
        <div class="triage">
            <h3>AI Triage Analysis</h3>
            <div class="field">
                <span class="label">Priority:</span> {triage_data.get('priority', 'Unknown')}
            </div>
            <div class="field">
                <span class="label">Category:</span> {triage_data.get('category', 'Unknown')}
            </div>
            <div class="field">
                <span class="label">Assignment Group:</span> {triage_data.get('assignment_group', 'Unassigned')}
            </div>
            <div class="field">
                <span class="label">Confidence:</span> {triage_data.get('confidence', 0)}%
            </div>
        </div>
"""
            
            html_body += f"""
        <a href="{settings.app_base_url}/incidents/{incident_id}" class="button">View Incident Details</a>
    </div>
    
    <div class="footer">
        <p>This is an automated notification from Intelligent Incident Manager</p>
    </div>
</body>
</html>
"""
            
            return await self.send_email(
                to_emails=recipients,
                subject=subject,
                body=body,
                html_body=html_body
            )
            
        except Exception as e:
            logger.error(f"Error sending incident alert: {str(e)}")
            return False
    
    async def send_root_cause_analysis(
        self,
        incident_data: Dict[str, Any],
        rca_data: Dict[str, Any],
        recipients: List[str]
    ) -> bool:
        """Send root cause analysis notification"""
        try:
            incident_id = incident_data.get("id", "Unknown")
            title = incident_data.get("title", "Untitled Incident")
            
            subject = f"🔍 Root Cause Analysis: {title}"
            
            body = f"""
Root Cause Analysis
===================

Incident ID: {incident_id}
Title: {title}

Root Cause:
-----------
{rca_data.get('root_cause', 'Unknown')}

Confidence Level: {rca_data.get('confidence', 0)}%

Supporting Evidence:
--------------------
"""
            for evidence in rca_data.get('evidence', []):
                body += f"• {evidence}\n"
            
            body += f"""
Contributing Factors:
---------------------
"""
            for factor in rca_data.get('contributing_factors', []):
                body += f"• {factor}\n"
            
            body += f"""
Timeline:
---------
"""
            for event in rca_data.get('timeline', []):
                body += f"• {event}\n"
            
            body += f"""

View full analysis: {settings.app_base_url}/incidents/{incident_id}/analysis

---
This is an automated notification from Intelligent Incident Manager
"""
            
            # HTML version
            html_body = f"""
<!DOCTYPE html>
<html>
<head>
    <style>
        body {{ font-family: Arial, sans-serif; line-height: 1.6; color: #333; }}
        .header {{ background-color: #17a2b8; color: white; padding: 20px; border-radius: 5px; }}
        .section {{ margin: 20px 0; padding: 15px; background-color: #f8f9fa; border-radius: 5px; }}
        .section h3 {{ color: #17a2b8; margin-top: 0; }}
        ul {{ padding-left: 20px; }}
        .confidence {{ 
            display: inline-block; 
            padding: 5px 10px; 
            background-color: #28a745; 
            color: white; 
            border-radius: 3px; 
        }}
        .button {{ 
            display: inline-block; 
            padding: 10px 20px; 
            background-color: #007bff; 
            color: white; 
            text-decoration: none; 
            border-radius: 5px; 
            margin-top: 15px;
        }}
    </style>
</head>
<body>
    <div class="header">
        <h2>🔍 Root Cause Analysis</h2>
        <p>{title}</p>
    </div>
    
    <div class="section">
        <h3>Root Cause</h3>
        <p>{rca_data.get('root_cause', 'Unknown')}</p>
        <p><span class="confidence">Confidence: {rca_data.get('confidence', 0)}%</span></p>
    </div>
    
    <div class="section">
        <h3>Supporting Evidence</h3>
        <ul>
"""
            for evidence in rca_data.get('evidence', []):
                html_body += f"<li>{evidence}</li>\n"
            
            html_body += """
        </ul>
    </div>
    
    <div class="section">
        <h3>Contributing Factors</h3>
        <ul>
"""
            for factor in rca_data.get('contributing_factors', []):
                html_body += f"<li>{factor}</li>\n"
            
            html_body += f"""
        </ul>
    </div>
    
    <a href="{settings.app_base_url}/incidents/{incident_id}/analysis" class="button">View Full Analysis</a>
    
    <div style="color: #6c757d; font-size: 12px; margin-top: 20px;">
        <p>This is an automated notification from Intelligent Incident Manager</p>
    </div>
</body>
</html>
"""
            
            return await self.send_email(
                to_emails=recipients,
                subject=subject,
                body=body,
                html_body=html_body
            )
            
        except Exception as e:
            logger.error(f"Error sending RCA notification: {str(e)}")
            return False
    
    async def send_fix_suggestions(
        self,
        incident_data: Dict[str, Any],
        fix_data: Dict[str, Any],
        recipients: List[str],
        pr_info: Dict[str, Any] = None
    ) -> bool:
        """Send fix suggestions notification"""
        try:
            incident_id = incident_data.get("id", "Unknown")
            title = incident_data.get("title", "Untitled Incident")
            
            subject = f"🔧 Fix Suggestions: {title}"
            
            body = f"""
Fix Suggestions
===============

Incident ID: {incident_id}
Title: {title}

Immediate Fixes:
----------------
"""
            for fix in fix_data.get('immediate_fixes', []):
                body += f"• {fix}\n"
            
            body += """
Long-term Solutions:
--------------------
"""
            for solution in fix_data.get('long_term_solutions', []):
                body += f"• {solution}\n"
            
            body += """
Preventive Measures:
--------------------
"""
            for measure in fix_data.get('preventive_measures', []):
                body += f"• {measure}\n"
            
            body += f"""
Risk Assessment: {fix_data.get('risk_assessment', 'Medium')}
Success Probability: {fix_data.get('success_probability', 75)}%
"""
            
            if pr_info:
                body += f"""
Automated PR Created:
---------------------
PR #{pr_info.get('pr_number')}: {pr_info.get('url')}
Branch: {pr_info.get('branch', {}).get('branch_name')}
"""
            
            body += f"""

View details: {settings.app_base_url}/incidents/{incident_id}/fixes

---
This is an automated notification from Intelligent Incident Manager
"""
            
            # HTML version
            html_body = f"""
<!DOCTYPE html>
<html>
<head>
    <style>
        body {{ font-family: Arial, sans-serif; line-height: 1.6; color: #333; }}
        .header {{ background-color: #28a745; color: white; padding: 20px; border-radius: 5px; }}
        .section {{ margin: 20px 0; padding: 15px; background-color: #f8f9fa; border-radius: 5px; }}
        .section h3 {{ color: #28a745; margin-top: 0; }}
        ul {{ padding-left: 20px; }}
        .metrics {{ display: flex; gap: 20px; margin: 15px 0; }}
        .metric {{ background-color: white; padding: 10px; border-radius: 5px; flex: 1; text-align: center; }}
        .pr-box {{ background-color: #d1ecf1; padding: 15px; border-left: 4px solid #0c5460; margin: 15px 0; }}
        .button {{ 
            display: inline-block; 
            padding: 10px 20px; 
            background-color: #007bff; 
            color: white; 
            text-decoration: none; 
            border-radius: 5px; 
            margin-top: 15px;
        }}
    </style>
</head>
<body>
    <div class="header">
        <h2>🔧 Fix Suggestions Available</h2>
        <p>{title}</p>
    </div>
    
    <div class="metrics">
        <div class="metric">
            <strong>Risk</strong><br>
            {fix_data.get('risk_assessment', 'Medium')}
        </div>
        <div class="metric">
            <strong>Success Rate</strong><br>
            {fix_data.get('success_probability', 75)}%
        </div>
    </div>
    
    <div class="section">
        <h3>Immediate Fixes</h3>
        <ul>
"""
            for fix in fix_data.get('immediate_fixes', []):
                html_body += f"<li>{fix}</li>\n"
            
            html_body += """
        </ul>
    </div>
    
    <div class="section">
        <h3>Long-term Solutions</h3>
        <ul>
"""
            for solution in fix_data.get('long_term_solutions', []):
                html_body += f"<li>{solution}</li>\n"
            
            html_body += """
        </ul>
    </div>
"""
            
            if pr_info:
                html_body += f"""
    <div class="pr-box">
        <h3>Automated Pull Request Created</h3>
        <p><strong>PR #{pr_info.get('pr_number')}</strong></p>
        <p>Branch: {pr_info.get('branch', {}).get('branch_name')}</p>
        <a href="{pr_info.get('url')}" class="button">View Pull Request</a>
    </div>
"""
            
            html_body += f"""
    <a href="{settings.app_base_url}/incidents/{incident_id}/fixes" class="button">View All Fix Details</a>
    
    <div style="color: #6c757d; font-size: 12px; margin-top: 20px;">
        <p>This is an automated notification from Intelligent Incident Manager</p>
    </div>
</body>
</html>
"""
            
            return await self.send_email(
                to_emails=recipients,
                subject=subject,
                body=body,
                html_body=html_body
            )
            
        except Exception as e:
            logger.error(f"Error sending fix suggestions: {str(e)}")
            return False
    
    async def send_incident_resolved(
        self,
        incident_data: Dict[str, Any],
        resolution_notes: str,
        recipients: List[str],
        metrics: Dict[str, Any] = None
    ) -> bool:
        """Send incident resolved notification"""
        try:
            incident_id = incident_data.get("id", "Unknown")
            title = incident_data.get("title", "Untitled Incident")
            
            subject = f"✅ Incident Resolved: {title}"
            
            body = f"""
Incident Resolved
=================

Incident ID: {incident_id}
Title: {title}
Severity: {incident_data.get('severity', 'unknown')}

Created: {incident_data.get('created_at', 'Unknown')}
Resolved: {incident_data.get('resolved_at', datetime.utcnow().isoformat())}

Resolution Notes:
-----------------
{resolution_notes}
"""
            
            if metrics:
                body += f"""
Metrics:
--------
Time to Resolve: {metrics.get('resolution_time', 'Unknown')}
MTTR: {metrics.get('mttr', 'Unknown')}
"""
            
            body += f"""

View incident: {settings.app_base_url}/incidents/{incident_id}

---
This is an automated notification from Intelligent Incident Manager
"""
            
            html_body = f"""
<!DOCTYPE html>
<html>
<head>
    <style>
        body {{ font-family: Arial, sans-serif; line-height: 1.6; color: #333; }}
        .header {{ background-color: #28a745; color: white; padding: 20px; border-radius: 5px; }}
        .content {{ padding: 20px; background-color: #f8f9fa; margin: 20px 0; border-radius: 5px; }}
    </style>
</head>
<body>
    <div class="header">
        <h2>✅ Incident Resolved</h2>
        <p>{title}</p>
    </div>
    
    <div class="content">
        <p><strong>Resolution Notes:</strong></p>
        <p>{resolution_notes}</p>
    </div>
</body>
</html>
"""
            
            return await self.send_email(
                to_emails=recipients,
                subject=subject,
                body=body,
                html_body=html_body
            )
            
        except Exception as e:
            logger.error(f"Error sending resolution notification: {str(e)}")
            return False
    
    async def test_connection(self) -> bool:
        """Test email connection"""
        try:
            # Simple connection test
            if self.smtp_use_tls:
                async with aiosmtplib.SMTP(
                    hostname=self.smtp_host,
                    port=self.smtp_port,
                    use_tls=True
                ) as smtp:
                    await smtp.login(self.smtp_username, self.smtp_password)
            else:
                async with aiosmtplib.SMTP(
                    hostname=self.smtp_host,
                    port=self.smtp_port
                ) as smtp:
                    await smtp.login(self.smtp_username, self.smtp_password)
            
            logger.info("Email connection test successful")
            return True
            
        except Exception as e:
            logger.error(f"Email connection test failed: {str(e)}")
            return False

