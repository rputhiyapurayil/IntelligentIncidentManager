# Configuration for Intelligent Incident Manager

import os
from typing import Optional
from pydantic_settings import BaseSettings
from pydantic import Field


class Settings(BaseSettings):
    """Application settings"""
    
    # Application
    app_name: str = "Intelligent Incident Manager"
    app_version: str = "1.0.0"
    debug: bool = Field(default=False, env="DEBUG")
    
    # API Configuration
    api_host: str = Field(default="0.0.0.0", env="API_HOST")
    api_port: int = Field(default=8000, env="API_PORT")
    api_prefix: str = "/api/v1"
    
    # Database
    database_url: str = Field(
        default="postgresql://user:password@localhost/incident_manager",
        env="DATABASE_URL"
    )
    
    # Redis
    redis_url: str = Field(default="redis://localhost:6379", env="REDIS_URL")
    
    # Splunk Configuration
    splunk_host: str = Field(default="https://localhost:8089", env="SPLUNK_HOST")
    splunk_username: str = Field(default="admin", env="SPLUNK_USERNAME")
    splunk_password: str = Field(default="changeme", env="SPLUNK_PASSWORD")
    splunk_verify_ssl: bool = Field(default=False, env="SPLUNK_VERIFY_SSL")
    
    # ServiceNow Configuration
    servicenow_instance: str = Field(
        default="https://dev12345.service-now.com",
        env="SERVICENOW_INSTANCE"
    )
    servicenow_username: str = Field(default="admin", env="SERVICENOW_USERNAME")
    servicenow_password: str = Field(default="changeme", env="SERVICENOW_PASSWORD")
    
    # OpenAI Configuration
    openai_api_key: str = Field(default="", env="OPENAI_API_KEY")
    openai_model: str = Field(default="gpt-4", env="OPENAI_MODEL")
    openai_max_tokens: int = Field(default=2000, env="OPENAI_MAX_TOKENS")
    
    # GitHub Configuration
    github_token: str = Field(default="", env="GITHUB_TOKEN")
    github_org: str = Field(default="", env="GITHUB_ORG")
    github_repo: str = Field(default="", env="GITHUB_REPO")
    github_default_branch: str = Field(default="main", env="GITHUB_DEFAULT_BRANCH")
    
    # Email/SMTP Configuration
    smtp_host: str = Field(default="smtp.gmail.com", env="SMTP_HOST")
    smtp_port: int = Field(default=587, env="SMTP_PORT")
    smtp_username: str = Field(default="", env="SMTP_USERNAME")
    smtp_password: str = Field(default="", env="SMTP_PASSWORD")
    smtp_use_tls: bool = Field(default=True, env="SMTP_USE_TLS")
    smtp_from_email: str = Field(default="", env="SMTP_FROM_EMAIL")
    
    # Application URL (for email links)
    app_base_url: str = Field(default="http://localhost:8000", env="APP_BASE_URL")
    
    # MCP Configuration
    mcp_server_host: str = Field(default="localhost", env="MCP_SERVER_HOST")
    mcp_server_port: int = Field(default=8001, env="MCP_SERVER_PORT")
    
    # Webhook Configuration
    webhook_secret: str = Field(default="", env="WEBHOOK_SECRET")
    webhook_timeout: int = Field(default=30, env="WEBHOOK_TIMEOUT")
    
    # AI Processing Configuration
    ai_processing_timeout: int = Field(default=60, env="AI_PROCESSING_TIMEOUT")
    max_concurrent_analyses: int = Field(default=10, env="MAX_CONCURRENT_ANALYSES")
    
    # Alert Correlation Configuration
    alert_time_window_minutes: int = Field(default=15, env="ALERT_TIME_WINDOW_MINUTES")
    alert_similarity_threshold: float = Field(default=0.7, env="ALERT_SIMILARITY_THRESHOLD")
    alert_noise_reduction_enabled: bool = Field(default=True, env="ALERT_NOISE_REDUCTION_ENABLED")
    
    # Commit-Telemetry Correlation Configuration
    commit_correlation_time_window_hours: int = Field(default=48, env="COMMIT_CORRELATION_TIME_WINDOW_HOURS")
    
    # Notification Configuration
    notification_recipients: str = Field(default="", env="NOTIFICATION_RECIPIENTS")  # Comma-separated emails
    notification_on_high_severity: bool = Field(default=True, env="NOTIFICATION_ON_HIGH_SEVERITY")
    notification_on_pr_created: bool = Field(default=True, env="NOTIFICATION_ON_PR_CREATED")
    
    # Logging
    log_level: str = Field(default="INFO", env="LOG_LEVEL")
    log_format: str = Field(default="json", env="LOG_FORMAT")
    
    # Security
    secret_key: str = Field(default="your-secret-key-here", env="SECRET_KEY")
    access_token_expire_minutes: int = Field(default=30, env="ACCESS_TOKEN_EXPIRE_MINUTES")
    
    class Config:
        env_file = ".env"
        case_sensitive = False
        extra = "ignore"


# Global settings instance
settings = Settings()


# Environment-specific configurations
class DevelopmentSettings(Settings):
    debug: bool = True
    log_level: str = "DEBUG"


class ProductionSettings(Settings):
    debug: bool = False
    log_level: str = "WARNING"


class TestingSettings(Settings):
    debug: bool = True
    database_url: str = "sqlite:///./test.db"
    redis_url: str = "redis://localhost:6379/1"


def get_settings() -> Settings:
    """Get settings based on environment"""
    env = os.getenv("ENVIRONMENT", "development").lower()
    
    if env == "production":
        return ProductionSettings()
    elif env == "testing":
        return TestingSettings()
    else:
        return DevelopmentSettings()
