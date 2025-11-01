# Data models for Intelligent Incident Manager

from datetime import datetime
from typing import List, Optional, Dict, Any
from enum import Enum
from pydantic import BaseModel, Field
from sqlalchemy import Column, Integer, String, DateTime, Text, JSON, Float, Boolean, ForeignKey
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship

Base = declarative_base()


class IncidentSeverity(str, Enum):
    """Incident severity levels"""
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class IncidentStatus(str, Enum):
    """Incident status"""
    NEW = "new"
    ASSIGNED = "assigned"
    IN_PROGRESS = "in_progress"
    RESOLVED = "resolved"
    CLOSED = "closed"
    CANCELLED = "cancelled"


class IncidentCategory(str, Enum):
    """Incident categories"""
    APPLICATION = "application"
    INFRASTRUCTURE = "infrastructure"
    NETWORK = "network"
    SECURITY = "security"
    DATABASE = "database"
    PERFORMANCE = "performance"
    AVAILABILITY = "availability"


class SourceSystem(str, Enum):
    """Source systems"""
    SPLUNK = "splunk"
    APPDYNAMICS = "appdynamics"
    SERVICENOW = "servicenow"
    MANUAL = "manual"


# SQLAlchemy Models
class Incident(Base):
    """Incident database model"""
    __tablename__ = "incidents"
    
    id = Column(Integer, primary_key=True, index=True)
    sys_id = Column(String(50), unique=True, index=True)  # ServiceNow sys_id
    title = Column(String(500), nullable=False)
    description = Column(Text)
    severity = Column(String(20), nullable=False)
    status = Column(String(20), default=IncidentStatus.NEW)
    category = Column(String(50))
    subcategory = Column(String(50))
    source_system = Column(String(50), nullable=False)
    source_id = Column(String(100))  # ID from source system
    
    # Assignment
    assignment_group = Column(String(100))
    assigned_to = Column(String(100))
    
    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    resolved_at = Column(DateTime)
    
    # AI Analysis
    ai_analyzed = Column(Boolean, default=False)
    ai_confidence = Column(Float)
    root_cause = Column(Text)
    fix_suggestions = Column(Text)
    
    # Raw data from source systems
    raw_data = Column(JSON)
    
    # Relationships
    analyses = relationship("IncidentAnalysis", back_populates="incident")
    correlations = relationship("IncidentCorrelation", back_populates="incident")


class IncidentAnalysis(Base):
    """AI analysis results for incidents"""
    __tablename__ = "incident_analyses"
    
    id = Column(Integer, primary_key=True, index=True)
    incident_id = Column(Integer, ForeignKey("incidents.id"))
    
    analysis_type = Column(String(50), nullable=False)  # triage, rca, fix_suggestion
    analysis_data = Column(JSON, nullable=False)
    confidence_score = Column(Float)
    model_used = Column(String(100))
    
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Relationships
    incident = relationship("Incident", back_populates="analyses")


class IncidentCorrelation(Base):
    """Correlations between incidents"""
    __tablename__ = "incident_correlations"
    
    id = Column(Integer, primary_key=True, index=True)
    incident_id = Column(Integer, ForeignKey("incidents.id"))
    correlated_incident_id = Column(Integer, ForeignKey("incidents.id"))
    correlation_type = Column(String(50))  # similar, related, duplicate
    correlation_score = Column(Float)
    
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Relationships
    incident = relationship("Incident", foreign_keys=[incident_id], back_populates="correlations")


# Pydantic Models for API
class IncidentBase(BaseModel):
    """Base incident model"""
    title: str = Field(..., max_length=500)
    description: Optional[str] = None
    severity: IncidentSeverity
    category: Optional[IncidentCategory] = None
    subcategory: Optional[str] = None
    source_system: SourceSystem
    source_id: Optional[str] = None
    assignment_group: Optional[str] = None
    assigned_to: Optional[str] = None
    raw_data: Optional[Dict[str, Any]] = None


class IncidentCreate(IncidentBase):
    """Model for creating incidents"""
    pass


class IncidentUpdate(BaseModel):
    """Model for updating incidents"""
    title: Optional[str] = Field(None, max_length=500)
    description: Optional[str] = None
    severity: Optional[IncidentSeverity] = None
    status: Optional[IncidentStatus] = None
    category: Optional[IncidentCategory] = None
    subcategory: Optional[str] = None
    assignment_group: Optional[str] = None
    assigned_to: Optional[str] = None
    root_cause: Optional[str] = None
    fix_suggestions: Optional[str] = None


class IncidentResponse(IncidentBase):
    """Model for incident responses"""
    id: int
    sys_id: Optional[str]
    status: IncidentStatus
    ai_analyzed: bool
    ai_confidence: Optional[float]
    root_cause: Optional[str]
    fix_suggestions: Optional[str]
    created_at: datetime
    updated_at: datetime
    resolved_at: Optional[datetime]
    
    class Config:
        from_attributes = True


class RootCauseAnalysis(BaseModel):
    """Root cause analysis model"""
    incident_id: int
    probable_causes: List[str]
    confidence_scores: List[float]
    evidence: List[str]
    analysis_method: str
    model_used: str
    created_at: datetime


class FixSuggestion(BaseModel):
    """Fix suggestion model"""
    incident_id: int
    suggested_actions: List[str]
    automation_level: str  # manual, semi_automated, automated
    success_probability: float
    implementation_steps: List[str]
    risk_assessment: str
    created_at: datetime


class IncidentTriage(BaseModel):
    """Incident triage model"""
    incident_id: int
    urgency: str
    impact: str
    priority: str
    category: str
    subcategory: str
    assignment_group: str
    confidence: float
    reasoning: str
    created_at: datetime


class WebhookPayload(BaseModel):
    """Generic webhook payload"""
    source: str
    event_type: str
    timestamp: datetime
    data: Dict[str, Any]


class SplunkWebhookPayload(WebhookPayload):
    """Splunk webhook payload"""
    search_name: str
    results: List[Dict[str, Any]]




class ServiceNowWebhookPayload(WebhookPayload):
    """ServiceNow webhook payload"""
    sys_id: str
    number: str
    state: str
    priority: str
    category: str


class MCPSearchRequest(BaseModel):
    """MCP search request"""
    query: str
    time_range: str = "-1h"
    index: str = "*"
    limit: int = 100




class MCPIncidentRequest(BaseModel):
    """MCP incident request"""
    short_description: str
    description: str
    urgency: str = "3"
    impact: str = "3"
    category: str = "General"
    subcategory: str = ""
    assignment_group: str = ""


class MCPAnalysisRequest(BaseModel):
    """MCP analysis request"""
    incident_data: Dict[str, Any]
    log_data: List[Dict[str, Any]] = []
    metric_data: List[Dict[str, Any]] = []
    historical_data: List[Dict[str, Any]] = []


class MCPFixRequest(BaseModel):
    """MCP fix request"""
    root_cause: str
    affected_systems: List[str]
    incident_type: str
    severity: str
    historical_fixes: List[Dict[str, Any]] = []
