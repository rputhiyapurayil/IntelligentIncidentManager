# ServiceNow Integration Service

import asyncio
import json
import logging
from typing import Dict, List, Any, Optional
from datetime import datetime
import httpx
import base64

from config import settings

logger = logging.getLogger(__name__)


class ServiceNowService:
    """Service for integrating with ServiceNow"""
    
    def __init__(self):
        self.instance_url = settings.servicenow_instance
        self.username = settings.servicenow_username
        self.password = settings.servicenow_password
        
        # Create auth header
        credentials = f"{self.username}:{self.password}"
        encoded_credentials = base64.b64encode(credentials.encode()).decode()
        self.auth_header = f"Basic {encoded_credentials}"
        
        self.session = httpx.AsyncClient(
            verify=True,
            timeout=30.0
        )
    
    async def __aenter__(self):
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.session.aclose()
    
    async def create_incident(self, incident_data: Dict[str, Any]) -> Dict[str, Any]:
        """Create incident in ServiceNow"""
        try:
            url = f"{self.instance_url}/api/now/table/incident"
            headers = {
                "Authorization": self.auth_header,
                "Content-Type": "application/json"
            }
            
            payload = {
                "short_description": incident_data.get("short_description"),
                "description": incident_data.get("description"),
                "urgency": incident_data.get("urgency", "3"),
                "impact": incident_data.get("impact", "3"),
                "category": incident_data.get("category", "General"),
                "subcategory": incident_data.get("subcategory", ""),
                "assignment_group": incident_data.get("assignment_group", ""),
                "assigned_to": incident_data.get("assigned_to", ""),
                "work_notes": incident_data.get("work_notes", ""),
                "comments": incident_data.get("comments", "")
            }
            
            response = await self.session.post(url, json=payload, headers=headers)
            response.raise_for_status()
            
            result = response.json()
            logger.info(f"Created ServiceNow incident: {result.get('result', {}).get('sys_id')}")
            return result.get('result', {})
            
        except Exception as e:
            logger.error(f"Error creating ServiceNow incident: {str(e)}")
            raise
    
    async def update_incident(self, sys_id: str, update_data: Dict[str, Any]) -> Dict[str, Any]:
        """Update existing incident"""
        try:
            url = f"{self.instance_url}/api/now/table/incident/{sys_id}"
            headers = {
                "Authorization": self.auth_header,
                "Content-Type": "application/json"
            }
            
            response = await self.session.patch(url, json=update_data, headers=headers)
            response.raise_for_status()
            
            result = response.json()
            logger.info(f"Updated ServiceNow incident: {sys_id}")
            return result.get('result', {})
            
        except Exception as e:
            logger.error(f"Error updating ServiceNow incident: {str(e)}")
            raise
    
    async def get_incident(self, sys_id: str) -> Dict[str, Any]:
        """Get incident details"""
        try:
            url = f"{self.instance_url}/api/now/table/incident/{sys_id}"
            headers = {"Authorization": self.auth_header}
            
            response = await self.session.get(url, headers=headers)
            response.raise_for_status()
            
            result = response.json()
            return result.get('result', {})
            
        except Exception as e:
            logger.error(f"Error getting ServiceNow incident: {str(e)}")
            raise
    
    async def search_incidents(self, query_params: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Search incidents"""
        try:
            url = f"{self.instance_url}/api/now/table/incident"
            headers = {"Authorization": self.auth_header}
            
            response = await self.session.get(url, headers=headers, params=query_params)
            response.raise_for_status()
            
            result = response.json()
            return result.get('result', [])
            
        except Exception as e:
            logger.error(f"Error searching ServiceNow incidents: {str(e)}")
            raise
    
    async def get_incident_by_number(self, incident_number: str) -> Dict[str, Any]:
        """Get incident by number"""
        try:
            query_params = {"number": incident_number}
            incidents = await self.search_incidents(query_params)
            
            if incidents:
                return incidents[0]
            else:
                return {}
                
        except Exception as e:
            logger.error(f"Error getting incident by number: {str(e)}")
            raise
    
    async def add_work_note(self, sys_id: str, work_note: str) -> Dict[str, Any]:
        """Add work note to incident"""
        try:
            url = f"{self.instance_url}/api/now/table/incident/{sys_id}"
            headers = {
                "Authorization": self.auth_header,
                "Content-Type": "application/json"
            }
            
            payload = {"work_notes": work_note}
            
            response = await self.session.patch(url, json=payload, headers=headers)
            response.raise_for_status()
            
            result = response.json()
            logger.info(f"Added work note to incident: {sys_id}")
            return result.get('result', {})
            
        except Exception as e:
            logger.error(f"Error adding work note: {str(e)}")
            raise
    
    async def resolve_incident(self, sys_id: str, resolution_notes: str) -> Dict[str, Any]:
        """Resolve incident"""
        try:
            url = f"{self.instance_url}/api/now/table/incident/{sys_id}"
            headers = {
                "Authorization": self.auth_header,
                "Content-Type": "application/json"
            }
            
            payload = {
                "state": "6",  # Resolved
                "close_notes": resolution_notes,
                "closed_at": datetime.utcnow().isoformat()
            }
            
            response = await self.session.patch(url, json=payload, headers=headers)
            response.raise_for_status()
            
            result = response.json()
            logger.info(f"Resolved ServiceNow incident: {sys_id}")
            return result.get('result', {})
            
        except Exception as e:
            logger.error(f"Error resolving incident: {str(e)}")
            raise
    
    async def get_assignment_groups(self) -> List[Dict[str, Any]]:
        """Get available assignment groups"""
        try:
            url = f"{self.instance_url}/api/now/table/sys_user_group"
            headers = {"Authorization": self.auth_header}
            
            params = {"sysparm_fields": "sys_id,name,description"}
            
            response = await self.session.get(url, headers=headers, params=params)
            response.raise_for_status()
            
            result = response.json()
            return result.get('result', [])
            
        except Exception as e:
            logger.error(f"Error getting assignment groups: {str(e)}")
            raise
    
    async def get_users(self) -> List[Dict[str, Any]]:
        """Get available users"""
        try:
            url = f"{self.instance_url}/api/now/table/sys_user"
            headers = {"Authorization": self.auth_header}
            
            params = {
                "sysparm_fields": "sys_id,user_name,name,email",
                "active": "true"
            }
            
            response = await self.session.get(url, headers=headers, params=params)
            response.raise_for_status()
            
            result = response.json()
            return result.get('result', [])
            
        except Exception as e:
            logger.error(f"Error getting users: {str(e)}")
            raise
    
    async def get_categories(self) -> List[Dict[str, Any]]:
        """Get incident categories"""
        try:
            url = f"{self.instance_url}/api/now/table/sys_choice"
            headers = {"Authorization": self.auth_header}
            
            params = {
                "name": "incident",
                "element": "category",
                "sysparm_fields": "value,label"
            }
            
            response = await self.session.get(url, headers=headers, params=params)
            response.raise_for_status()
            
            result = response.json()
            return result.get('result', [])
            
        except Exception as e:
            logger.error(f"Error getting categories: {str(e)}")
            raise
    
    async def test_connection(self) -> bool:
        """Test connection to ServiceNow"""
        try:
            url = f"{self.instance_url}/api/now/table/incident"
            headers = {"Authorization": self.auth_header}
            
            params = {"sysparm_limit": "1"}
            
            response = await self.session.get(url, headers=headers, params=params)
            response.raise_for_status()
            
            logger.info("ServiceNow connection test successful")
            return True
            
        except Exception as e:
            logger.error(f"ServiceNow connection test failed: {str(e)}")
            return False
