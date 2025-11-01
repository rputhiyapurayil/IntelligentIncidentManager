# Commit-Telemetry Correlation Service

import asyncio
import logging
from typing import Dict, List, Any, Optional
from datetime import datetime, timedelta
import re
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from config import settings

logger = logging.getLogger(__name__)


class CommitTelemetryCorrelationService:
    """Service for correlating code commits with telemetry data (logs, metrics, alerts)"""
    
    def __init__(self):
        self.vectorizer = TfidfVectorizer(
            max_features=300,
            stop_words='english',
            ngram_range=(1, 2)
        )
    
    async def correlate_incident_with_commits(
        self,
        incident_data: Dict[str, Any],
        commits: List[Dict[str, Any]],
        log_data: List[Dict[str, Any]] = None,
        time_window_hours: int = 48
    ) -> Dict[str, Any]:
        """Correlate an incident with recent commits"""
        try:
            incident_time = incident_data.get("created_at")
            if isinstance(incident_time, str):
                incident_time = datetime.fromisoformat(incident_time.replace("Z", "+00:00"))
            
            # Filter commits within time window
            relevant_commits = []
            for commit in commits:
                commit_time = commit.get("date")
                if isinstance(commit_time, str):
                    commit_time = datetime.fromisoformat(commit_time.replace("Z", "+00:00"))
                
                time_diff = (incident_time - commit_time).total_seconds() / 3600
                if 0 <= time_diff <= time_window_hours:
                    relevant_commits.append(commit)
            
            if not relevant_commits:
                return {
                    "correlated_commits": [],
                    "correlation_confidence": 0,
                    "analysis": "No commits found in time window"
                }
            
            # Analyze correlations
            correlations = []
            
            for commit in relevant_commits:
                correlation_score = await self._calculate_correlation_score(
                    incident_data, commit, log_data
                )
                
                if correlation_score["total_score"] > 0:
                    correlations.append({
                        "commit": commit,
                        "correlation_score": correlation_score,
                        "time_before_incident_hours": round(
                            (incident_time - datetime.fromisoformat(
                                commit.get("date").replace("Z", "+00:00")
                            )).total_seconds() / 3600,
                            2
                        )
                    })
            
            # Sort by correlation score
            correlations.sort(key=lambda x: x["correlation_score"]["total_score"], reverse=True)
            
            # Analyze top correlations for patterns
            analysis = await self._analyze_correlation_patterns(correlations, incident_data)
            
            return {
                "correlated_commits": correlations[:10],
                "total_commits_analyzed": len(relevant_commits),
                "high_confidence_matches": len([c for c in correlations if c["correlation_score"]["total_score"] > 7]),
                "correlation_confidence": self._calculate_overall_confidence(correlations),
                "analysis": analysis,
                "timestamp": datetime.utcnow().isoformat()
            }
            
        except Exception as e:
            logger.error(f"Error correlating commits: {str(e)}")
            return {
                "error": str(e),
                "correlated_commits": []
            }
    
    async def _calculate_correlation_score(
        self,
        incident_data: Dict[str, Any],
        commit: Dict[str, Any],
        log_data: List[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """Calculate correlation score between incident and commit"""
        try:
            score_breakdown = {
                "keyword_match": 0,
                "file_relevance": 0,
                "commit_pattern": 0,
                "log_correlation": 0,
                "system_match": 0,
                "total_score": 0
            }
            
            incident_title = incident_data.get("title", "").lower()
            incident_description = incident_data.get("description", "").lower()
            commit_message = commit.get("message", "").lower()
            
            # 1. Keyword matching
            incident_keywords = self._extract_keywords(f"{incident_title} {incident_description}")
            commit_keywords = self._extract_keywords(commit_message)
            
            keyword_overlap = len(incident_keywords & commit_keywords)
            score_breakdown["keyword_match"] = min(keyword_overlap * 2, 10)
            
            # 2. File relevance analysis
            affected_systems = incident_data.get("affected_systems", [])
            if isinstance(affected_systems, str):
                affected_systems = [affected_systems]
            
            files_changed = commit.get("files_changed", [])
            for file in files_changed:
                filename = file.get("filename", "").lower()
                for system in affected_systems:
                    if system.lower() in filename:
                        score_breakdown["file_relevance"] += 2
            
            score_breakdown["file_relevance"] = min(score_breakdown["file_relevance"], 10)
            
            # 3. Commit pattern analysis
            risky_patterns = [
                r'\bfix\b', r'\bhot.*fix\b', r'\bbug\b', r'\berror\b',
                r'\bcrash\b', r'\bissue\b', r'\brollback\b', r'\brevert\b'
            ]
            
            for pattern in risky_patterns:
                if re.search(pattern, commit_message, re.IGNORECASE):
                    score_breakdown["commit_pattern"] += 1
            
            # Check for emergency commits (large changes or config changes)
            total_changes = sum(f.get("changes", 0) for f in files_changed)
            if total_changes > 200:
                score_breakdown["commit_pattern"] += 2
            
            config_changes = any(
                "config" in f.get("filename", "").lower() or
                ".env" in f.get("filename", "").lower()
                for f in files_changed
            )
            if config_changes:
                score_breakdown["commit_pattern"] += 3
            
            score_breakdown["commit_pattern"] = min(score_breakdown["commit_pattern"], 10)
            
            # 4. Log correlation
            if log_data:
                log_mentions = 0
                commit_sha_short = commit.get("sha", "")[:7]
                
                for log in log_data[:100]:  # Check recent logs
                    log_text = log.get("_raw", "").lower()
                    
                    # Check if commit SHA is mentioned
                    if commit_sha_short.lower() in log_text:
                        log_mentions += 5
                    
                    # Check if commit files are mentioned
                    for file in files_changed:
                        filename = file.get("filename", "").lower()
                        if filename in log_text:
                            log_mentions += 1
                
                score_breakdown["log_correlation"] = min(log_mentions, 10)
            
            # 5. System matching
            commit_systems = self._extract_systems_from_commit(commit)
            system_overlap = len(set(affected_systems) & set(commit_systems))
            score_breakdown["system_match"] = min(system_overlap * 3, 10)
            
            # Calculate total score
            score_breakdown["total_score"] = sum([
                score_breakdown["keyword_match"],
                score_breakdown["file_relevance"],
                score_breakdown["commit_pattern"],
                score_breakdown["log_correlation"],
                score_breakdown["system_match"]
            ])
            
            return score_breakdown
            
        except Exception as e:
            logger.error(f"Error calculating correlation score: {str(e)}")
            return {"total_score": 0}
    
    def _extract_keywords(self, text: str) -> set:
        """Extract relevant keywords from text"""
        # Common technical keywords
        tech_keywords = {
            "api", "database", "db", "server", "service", "error", "exception",
            "timeout", "connection", "memory", "cpu", "disk", "network",
            "authentication", "auth", "cache", "queue", "deployment", "config",
            "performance", "latency", "crash", "failure", "outage"
        }
        
        words = re.findall(r'\b\w+\b', text.lower())
        return set(words) & tech_keywords
    
    def _extract_systems_from_commit(self, commit: Dict[str, Any]) -> List[str]:
        """Extract system names from commit"""
        systems = set()
        
        files_changed = commit.get("files_changed", [])
        for file in files_changed:
            filename = file.get("filename", "")
            
            # Extract from path (e.g., "services/api/auth.py" -> "api", "auth")
            parts = filename.split("/")
            for part in parts:
                if part and not part.startswith("."):
                    systems.add(part.replace(".py", "").replace(".js", "").replace(".go", ""))
        
        return list(systems)
    
    async def _analyze_correlation_patterns(
        self,
        correlations: List[Dict[str, Any]],
        incident_data: Dict[str, Any]
    ) -> str:
        """Analyze patterns in correlations"""
        try:
            if not correlations:
                return "No significant correlations found between commits and incident."
            
            top_correlation = correlations[0]
            score = top_correlation["correlation_score"]
            commit = top_correlation["commit"]
            
            analysis_parts = []
            
            # Overall assessment
            total_score = score["total_score"]
            if total_score > 15:
                confidence = "high"
                analysis_parts.append(
                    f"High confidence correlation detected (score: {total_score}/50). "
                    f"Commit {commit.get('sha', 'unknown')[:7]} is likely related to this incident."
                )
            elif total_score > 8:
                confidence = "medium"
                analysis_parts.append(
                    f"Moderate correlation detected (score: {total_score}/50). "
                    f"Commit {commit.get('sha', 'unknown')[:7]} may be related to this incident."
                )
            else:
                confidence = "low"
                analysis_parts.append(
                    f"Low correlation detected (score: {total_score}/50). "
                    "No strong evidence linking commits to this incident."
                )
            
            # Specific findings
            if score["file_relevance"] > 5:
                analysis_parts.append(
                    "The commit modified files directly related to affected systems."
                )
            
            if score["commit_pattern"] > 5:
                analysis_parts.append(
                    "The commit shows patterns typical of emergency fixes or risky changes."
                )
            
            if score["log_correlation"] > 5:
                analysis_parts.append(
                    "The commit is referenced in incident-related logs."
                )
            
            # Time analysis
            time_diff = top_correlation["time_before_incident_hours"]
            if time_diff < 1:
                analysis_parts.append(
                    f"The commit was made only {round(time_diff * 60)} minutes before the incident."
                )
            elif time_diff < 24:
                analysis_parts.append(
                    f"The commit was made {round(time_diff, 1)} hours before the incident."
                )
            
            # Multiple correlations
            if len(correlations) > 3:
                high_scores = [c for c in correlations if c["correlation_score"]["total_score"] > 8]
                if high_scores:
                    analysis_parts.append(
                        f"Found {len(high_scores)} commits with significant correlation scores. "
                        "This incident may be related to multiple recent changes."
                    )
            
            return " ".join(analysis_parts)
            
        except Exception as e:
            logger.error(f"Error analyzing correlation patterns: {str(e)}")
            return "Unable to analyze correlation patterns."
    
    def _calculate_overall_confidence(self, correlations: List[Dict[str, Any]]) -> float:
        """Calculate overall confidence in correlations"""
        if not correlations:
            return 0.0
        
        # Use top correlation score as basis
        top_score = correlations[0]["correlation_score"]["total_score"]
        
        # Normalize to 0-1 scale
        confidence = min(top_score / 30, 1.0)
        
        # Boost if multiple high correlations
        high_confidence_count = len([
            c for c in correlations
            if c["correlation_score"]["total_score"] > 10
        ])
        
        if high_confidence_count > 1:
            confidence = min(confidence + 0.1, 1.0)
        
        return round(confidence, 2)
    
    async def analyze_deployment_impact(
        self,
        deployment_time: datetime,
        incidents: List[Dict[str, Any]],
        commits: List[Dict[str, Any]],
        time_window_hours: int = 24
    ) -> Dict[str, Any]:
        """Analyze impact of a deployment on incidents"""
        try:
            # Find incidents after deployment
            post_deployment_incidents = []
            
            for incident in incidents:
                incident_time = incident.get("created_at")
                if isinstance(incident_time, str):
                    incident_time = datetime.fromisoformat(incident_time.replace("Z", "+00:00"))
                
                time_diff = (incident_time - deployment_time).total_seconds() / 3600
                if 0 <= time_diff <= time_window_hours:
                    post_deployment_incidents.append({
                        "incident": incident,
                        "hours_after_deployment": round(time_diff, 2)
                    })
            
            # Correlate with commits in deployment
            impact_analysis = {
                "deployment_time": deployment_time.isoformat(),
                "incidents_after_deployment": len(post_deployment_incidents),
                "commits_in_deployment": len(commits),
                "high_risk_commits": [],
                "incident_correlations": []
            }
            
            # Identify high-risk commits
            for commit in commits:
                risk_score = await self._calculate_commit_risk_score(commit)
                if risk_score["total_risk"] > 5:
                    impact_analysis["high_risk_commits"].append({
                        "commit": commit,
                        "risk_score": risk_score
                    })
            
            # Correlate incidents with commits
            for incident_info in post_deployment_incidents:
                incident = incident_info["incident"]
                correlations = await self.correlate_incident_with_commits(
                    incident, commits, time_window_hours=time_window_hours
                )
                
                if correlations["correlated_commits"]:
                    impact_analysis["incident_correlations"].append({
                        "incident_id": incident.get("id"),
                        "incident_title": incident.get("title"),
                        "hours_after_deployment": incident_info["hours_after_deployment"],
                        "top_correlated_commit": correlations["correlated_commits"][0]
                    })
            
            # Overall assessment
            if len(post_deployment_incidents) > 3:
                impact_analysis["assessment"] = "High impact deployment - multiple incidents detected"
                impact_analysis["recommendation"] = "Consider rollback or immediate investigation"
            elif len(post_deployment_incidents) > 0 and impact_analysis["high_risk_commits"]:
                impact_analysis["assessment"] = "Moderate impact - incidents may be related to deployment"
                impact_analysis["recommendation"] = "Investigate correlated commits"
            else:
                impact_analysis["assessment"] = "Low impact - no significant incidents detected"
                impact_analysis["recommendation"] = "Continue monitoring"
            
            return impact_analysis
            
        except Exception as e:
            logger.error(f"Error analyzing deployment impact: {str(e)}")
            return {"error": str(e)}
    
    async def _calculate_commit_risk_score(
        self,
        commit: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Calculate risk score for a commit"""
        risk_score = {
            "size_risk": 0,
            "file_risk": 0,
            "pattern_risk": 0,
            "total_risk": 0
        }
        
        # Size risk
        files_changed = commit.get("files_changed", [])
        total_changes = sum(f.get("changes", 0) for f in files_changed)
        
        if total_changes > 500:
            risk_score["size_risk"] = 5
        elif total_changes > 200:
            risk_score["size_risk"] = 3
        elif total_changes > 100:
            risk_score["size_risk"] = 1
        
        # File risk
        risky_files = ["config", "database", "migration", "deploy", "docker", ".env"]
        for file in files_changed:
            filename = file.get("filename", "").lower()
            if any(risky in filename for risky in risky_files):
                risk_score["file_risk"] += 2
        
        risk_score["file_risk"] = min(risk_score["file_risk"], 5)
        
        # Pattern risk
        message = commit.get("message", "").lower()
        risky_patterns = ["hotfix", "emergency", "urgent", "critical", "revert"]
        
        for pattern in risky_patterns:
            if pattern in message:
                risk_score["pattern_risk"] += 1
        
        risk_score["pattern_risk"] = min(risk_score["pattern_risk"], 5)
        
        # Total risk
        risk_score["total_risk"] = (
            risk_score["size_risk"] +
            risk_score["file_risk"] +
            risk_score["pattern_risk"]
        )
        
        return risk_score
    
    async def generate_commit_impact_report(
        self,
        incident_data: Dict[str, Any],
        correlation_data: Dict[str, Any]
    ) -> str:
        """Generate human-readable report of commit impact"""
        try:
            report = f"""
# Commit-Telemetry Correlation Report

## Incident Summary
- **ID**: {incident_data.get('id')}
- **Title**: {incident_data.get('title')}
- **Severity**: {incident_data.get('severity')}
- **Created**: {incident_data.get('created_at')}

## Correlation Analysis
- **Commits Analyzed**: {correlation_data.get('total_commits_analyzed', 0)}
- **High Confidence Matches**: {correlation_data.get('high_confidence_matches', 0)}
- **Overall Confidence**: {correlation_data.get('correlation_confidence', 0) * 100:.0f}%

## Analysis
{correlation_data.get('analysis', 'No analysis available')}

## Top Correlated Commits
"""
            
            for i, corr in enumerate(correlation_data.get('correlated_commits', [])[:5], 1):
                commit = corr['commit']
                score = corr['correlation_score']
                
                report += f"""
### {i}. Commit {commit.get('sha', 'unknown')[:7]}
- **Author**: {commit.get('author', 'unknown')}
- **Message**: {commit.get('message', 'No message')[:100]}
- **Time Before Incident**: {corr['time_before_incident_hours']:.2f} hours
- **Correlation Score**: {score['total_score']}/50
  - Keyword Match: {score['keyword_match']}/10
  - File Relevance: {score['file_relevance']}/10
  - Commit Pattern: {score['commit_pattern']}/10
  - Log Correlation: {score['log_correlation']}/10
  - System Match: {score['system_match']}/10
"""
            
            return report
            
        except Exception as e:
            logger.error(f"Error generating report: {str(e)}")
            return "Error generating report"

