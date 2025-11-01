# Main Application for Intelligent Incident Manager

import asyncio
import logging
import sys
from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import JSONResponse
import uvicorn

from config import settings, get_settings
from api import api_router
from api_enhanced import enhanced_api_router
from webhooks import webhook_router
from models import Base
from services.splunk_service import SplunkService
from services.servicenow_service import ServiceNowService
from services.ai_service import AITriageService

# Configure logging
logging.basicConfig(
    level=getattr(logging, settings.log_level.upper()),
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler('incident_manager.log')
    ]
)

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Application lifespan manager"""
    # Startup
    logger.info("Starting Intelligent Incident Manager...")
    
    # Initialize services
    app.state.splunk_service = SplunkService()
    app.state.servicenow_service = ServiceNowService()
    app.state.ai_service = AITriageService()
    
    # Test connections
    try:
        splunk_status = await app.state.splunk_service.test_connection()
        servicenow_status = await app.state.servicenow_service.test_connection()
        
        logger.info(f"Service connections - Splunk: {splunk_status}, ServiceNow: {servicenow_status}")
    except Exception as e:
        logger.warning(f"Some service connections failed: {str(e)}")
    
    logger.info("Intelligent Incident Manager started successfully")
    
    yield
    
    # Shutdown
    logger.info("Shutting down Intelligent Incident Manager...")
    
    # Close service connections
    try:
        await app.state.splunk_service.session.aclose()
        await app.state.servicenow_service.session.aclose()
    except Exception as e:
        logger.warning(f"Error closing service connections: {str(e)}")
    
    logger.info("Intelligent Incident Manager shutdown complete")


# Create FastAPI application
app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="AI-driven incident triage system with root cause analysis and fix suggestions",
    lifespan=lifespan,
    docs_url="/docs" if settings.debug else None,
    redoc_url="/redoc" if settings.debug else None
)

# Add middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"] if settings.debug else ["https://yourdomain.com"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

if not settings.debug:
    app.add_middleware(
        TrustedHostMiddleware,
        allowed_hosts=["yourdomain.com", "*.yourdomain.com"]
    )


# Global exception handler
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """Global exception handler"""
    logger.error(f"Unhandled exception: {str(exc)}", exc_info=True)
    return JSONResponse(
        status_code=500,
        content={
            "error": "Internal server error",
            "message": "An unexpected error occurred",
            "timestamp": asyncio.get_event_loop().time()
        }
    )


# Include routers
app.include_router(api_router)
app.include_router(enhanced_api_router)
app.include_router(webhook_router)


# Root endpoint
@app.get("/")
async def root() -> dict:
    """Root endpoint"""
    return {
        "name": settings.app_name,
        "version": settings.app_version,
        "status": "running",
        "docs": "/docs" if settings.debug else "disabled",
        "api": "/api/v1",
        "webhooks": "/webhooks"
    }


# Health check endpoint
@app.get("/health")
async def health_check() -> dict:
    """Health check endpoint"""
    try:
        # Test service connections
        splunk_status = await app.state.splunk_service.test_connection()
        servicenow_status = await app.state.servicenow_service.test_connection()
        
        overall_status = "healthy" if all([splunk_status, servicenow_status]) else "degraded"
        
        return {
            "status": overall_status,
            "timestamp": asyncio.get_event_loop().time(),
            "services": {
                "splunk": "connected" if splunk_status else "disconnected",
                "servicenow": "connected" if servicenow_status else "disconnected"
            },
            "version": settings.app_version
        }
    except Exception as e:
        logger.error(f"Health check error: {str(e)}")
        return {
            "status": "unhealthy",
            "error": str(e),
            "timestamp": asyncio.get_event_loop().time()
        }


# Metrics endpoint
@app.get("/metrics")
async def metrics() -> dict:
    """Basic metrics endpoint"""
    try:
        # Get basic metrics
        servicenow_service = app.state.servicenow_service
        incidents = await servicenow_service.search_incidents({"sysparm_limit": 1000})
        
        total_incidents = len(incidents)
        open_incidents = len([i for i in incidents if i.get("state") != "6"])
        resolved_incidents = total_incidents - open_incidents
        
        return {
            "incidents": {
                "total": total_incidents,
                "open": open_incidents,
                "resolved": resolved_incidents,
                "resolution_rate": (resolved_incidents / total_incidents * 100) if total_incidents > 0 else 0
            },
            "timestamp": asyncio.get_event_loop().time()
        }
    except Exception as e:
        logger.error(f"Metrics error: {str(e)}")
        return {"error": str(e)}


def main():
    """Main function to run the application"""
    logger.info(f"Starting {settings.app_name} v{settings.app_version}")
    logger.info(f"Debug mode: {settings.debug}")
    logger.info(f"API host: {settings.api_host}:{settings.api_port}")
    
    uvicorn.run(
        "main:app",
        host=settings.api_host,
        port=settings.api_port,
        reload=settings.debug,
        log_level=settings.log_level.lower(),
        access_log=True
    )


if __name__ == "__main__":
    main()
