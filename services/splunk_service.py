# Splunk Integration Service

import asyncio
import json
import logging
from typing import Dict, List, Any, Optional
from datetime import datetime, timedelta
import httpx
import base64

from config import settings

logger = logging.getLogger(__name__)


class SplunkService:
    """Service for integrating with Splunk"""
    
    def __init__(self):
        self.host = settings.splunk_host
        self.username = settings.splunk_username
        self.password = settings.splunk_password
        self.verify_ssl = settings.splunk_verify_ssl
        
        # Create auth header
        credentials = f"{self.username}:{self.password}"
        encoded_credentials = base64.b64encode(credentials.encode()).decode()
        self.auth_header = f"Basic {encoded_credentials}"
        
        self.session = httpx.AsyncClient(
            verify=self.verify_ssl,
            timeout=30.0
        )
    
    async def __aenter__(self):
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.session.aclose()
    
    async def search_logs(
        self,
        query: str,
        earliest_time: str = "-1h",
        latest_time: str = "now",
        index: str = "*",
        limit: int = 100
    ) -> List[Dict[str, Any]]:
        """Search Splunk logs using SPL queries"""
        try:
            # Create search job
            search_payload = {
                "search": query,
                "earliest_time": earliest_time,
                "latest_time": latest_time,
                "index": index,
                "output_mode": "json"
            }
            
            # Start search job
            search_url = f"{self.host}/servicesNS/admin/search/search/jobs/export"
            headers = {
                "Authorization": self.auth_header,
                "Content-Type": "application/x-www-form-urlencoded"
            }
            
            response = await self.session.post(
                search_url,
                data=search_payload,
                headers=headers
            )
            response.raise_for_status()
            
            # Parse results
            results = []
            for line in response.text.strip().split('\n'):
                if line.strip():
                    try:
                        result = json.loads(line)
                        results.append(result)
                        if len(results) >= limit:
                            break
                    except json.JSONDecodeError:
                        continue
            
            logger.info(f"Splunk search completed: {len(results)} results")
            return results
            
        except Exception as e:
            logger.error(f"Splunk search error: {str(e)}")
            raise
    
    async def get_alerts(self, app: str = "search") -> List[Dict[str, Any]]:
        """Get Splunk alerts"""
        try:
            url = f"{self.host}/servicesNS/admin/{app}/alerts/alert_actions"
            headers = {"Authorization": self.auth_header}
            
            response = await self.session.get(url, headers=headers)
            response.raise_for_status()
            
            return response.json()
            
        except Exception as e:
            logger.error(f"Error getting Splunk alerts: {str(e)}")
            raise
    
    async def create_webhook_alert(
        self,
        alert_name: str,
        webhook_url: str,
        search_query: str,
        cron_schedule: str = "*/5 * * * *"
    ) -> Dict[str, Any]:
        """Create webhook alert in Splunk"""
        try:
            url = f"{self.host}/servicesNS/admin/search/saved/searches"
            headers = {
                "Authorization": self.auth_header,
                "Content-Type": "application/json"
            }
            
            payload = {
                "name": alert_name,
                "search": search_query,
                "cron_schedule": cron_schedule,
                "alert_type": "always",
                "action.webhook": "1",
                "action.webhook.param.url": webhook_url,
                "action.webhook.param.payload": json.dumps({
                    "search_name": "$name$",
                    "search_id": "$sid$",
                    "result": "$result$",
                    "trigger_time": "$trigger_time$"
                }),
                "action.webhook.param.send_results": "1"
            }
            
            response = await self.session.post(url, json=payload, headers=headers)
            response.raise_for_status()
            
            logger.info(f"Created Splunk webhook alert: {alert_name}")
            return response.json()
            
        except Exception as e:
            logger.error(f"Error creating Splunk webhook alert: {str(e)}")
            raise
    
    async def get_saved_searches(self) -> List[Dict[str, Any]]:
        """Get saved searches from Splunk"""
        try:
            url = f"{self.host}/servicesNS/admin/search/saved/searches"
            headers = {"Authorization": self.auth_header}
            
            response = await self.session.get(url, headers=headers)
            response.raise_for_status()
            
            return response.json()
            
        except Exception as e:
            logger.error(f"Error getting saved searches: {str(e)}")
            raise
    
    async def get_indexes(self) -> List[Dict[str, Any]]:
        """Get available indexes from Splunk"""
        try:
            url = f"{self.host}/services/data/indexes"
            headers = {"Authorization": self.auth_header}
            
            response = await self.session.get(url, headers=headers)
            response.raise_for_status()
            
            return response.json()
            
        except Exception as e:
            logger.error(f"Error getting indexes: {str(e)}")
            raise
    
    async def search_related_logs(
        self,
        affected_systems: List[str],
        timestamp: datetime,
        time_window_minutes: int = 30
    ) -> List[Dict[str, Any]]:
        """Search for logs related to affected systems around incident time"""
        try:
            # Build query for affected systems
            system_query = " OR ".join([f'host="{system}"' for system in affected_systems])
            
            # Calculate time range
            start_time = timestamp - timedelta(minutes=time_window_minutes)
            end_time = timestamp + timedelta(minutes=time_window_minutes)
            
            query = f"""
            index=* ({system_query})
            | eval time=strftime(_time, "%Y-%m-%d %H:%M:%S")
            | where time >= "{start_time.strftime('%Y-%m-%d %H:%M:%S')}" 
            AND time <= "{end_time.strftime('%Y-%m-%d %H:%M:%S')}"
            | sort _time
            """
            
            results = await self.search_logs(
                query=query,
                earliest_time=f"-{time_window_minutes}m",
                latest_time="now",
                limit=500
            )
            
            return results
            
        except Exception as e:
            logger.error(f"Error searching related logs: {str(e)}")
            raise
    
    async def search_error_patterns(
        self,
        time_range: str = "-1h",
        error_patterns: List[str] = None
    ) -> List[Dict[str, Any]]:
        """Search for common error patterns"""
        if error_patterns is None:
            error_patterns = [
                "error", "exception", "failure", "timeout",
                "connection refused", "out of memory", "disk full"
            ]
        
        try:
            pattern_query = " OR ".join([f'"{pattern}"' for pattern in error_patterns])
            query = f"index=* ({pattern_query}) | head 100"
            
            results = await self.search_logs(
                query=query,
                earliest_time=time_range,
                latest_time="now"
            )
            
            return results
            
        except Exception as e:
            logger.error(f"Error searching error patterns: {str(e)}")
            raise
    
    async def get_system_health(
        self,
        systems: List[str],
        time_range: str = "-1h"
    ) -> Dict[str, Any]:
        """Get health status of systems from Splunk"""
        try:
            health_data = {}
            
            for system in systems:
                # Search for system logs
                query = f'index=* host="{system}" | stats count by sourcetype'
                
                results = await self.search_logs(
                    query=query,
                    earliest_time=time_range,
                    latest_time="now"
                )
                
                # Analyze log patterns for health indicators
                error_count = 0
                warning_count = 0
                info_count = 0
                
                for result in results:
                    sourcetype = result.get('sourcetype', '')
                    count = int(result.get('count', 0))
                    
                    if 'error' in sourcetype.lower():
                        error_count += count
                    elif 'warn' in sourcetype.lower():
                        warning_count += count
                    else:
                        info_count += count
                
                # Determine health status
                total_logs = error_count + warning_count + info_count
                if total_logs == 0:
                    health_status = "unknown"
                elif error_count > total_logs * 0.1:  # More than 10% errors
                    health_status = "critical"
                elif error_count > total_logs * 0.05:  # More than 5% errors
                    health_status = "warning"
                else:
                    health_status = "healthy"
                
                health_data[system] = {
                    "status": health_status,
                    "error_count": error_count,
                    "warning_count": warning_count,
                    "info_count": info_count,
                    "total_logs": total_logs
                }
            
            return health_data
            
        except Exception as e:
            logger.error(f"Error getting system health: {str(e)}")
            raise
    
    async def correlate_events(
        self,
        event_patterns: List[str],
        time_range: str = "-1h",
        correlation_window: int = 5
    ) -> List[Dict[str, Any]]:
        """Correlate events across systems"""
        try:
            # Build correlation query
            pattern_query = " OR ".join([f'"{pattern}"' for pattern in event_patterns])
            
            query = f"""
            index=* ({pattern_query})
            | eval time=strftime(_time, "%Y-%m-%d %H:%M:%S")
            | sort _time
            | streamstats window={correlation_window} current=f global=f 
            count as event_count by host
            | where event_count > 1
            """
            
            results = await self.search_logs(
                query=query,
                earliest_time=time_range,
                latest_time="now",
                limit=200
            )
            
            return results
            
        except Exception as e:
            logger.error(f"Error correlating events: {str(e)}")
            raise
    
    async def test_connection(self) -> bool:
        """Test connection to Splunk"""
        try:
            url = f"{self.host}/services/server/info"
            headers = {"Authorization": self.auth_header}
            
            response = await self.session.get(url, headers=headers)
            response.raise_for_status()
            
            logger.info("Splunk connection test successful")
            return True
            
        except Exception as e:
            logger.error(f"Splunk connection test failed: {str(e)}")
            return False
