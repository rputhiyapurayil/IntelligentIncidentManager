# GitHub Integration Service

import asyncio
import json
import logging
from typing import Dict, List, Any, Optional
from datetime import datetime, timedelta
import httpx
import base64

from config import settings

logger = logging.getLogger(__name__)


class GitHubService:
    """Service for integrating with GitHub API"""
    
    def __init__(self):
        self.token = settings.github_token
        self.org = settings.github_org
        self.repo = settings.github_repo
        self.base_url = "https://api.github.com"
        
        self.session = httpx.AsyncClient(
            headers={
                "Authorization": f"token {self.token}",
                "Accept": "application/vnd.github.v3+json"
            },
            timeout=30.0
        )
    
    async def __aenter__(self):
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.session.aclose()
    
    async def get_recent_commits(
        self,
        repo: str = None,
        since: datetime = None,
        until: datetime = None,
        branch: str = "main",
        limit: int = 100
    ) -> List[Dict[str, Any]]:
        """Get recent commits from repository"""
        try:
            repo_name = repo or self.repo
            url = f"{self.base_url}/repos/{self.org}/{repo_name}/commits"
            
            params = {
                "sha": branch,
                "per_page": limit
            }
            
            if since:
                params["since"] = since.isoformat()
            if until:
                params["until"] = until.isoformat()
            
            response = await self.session.get(url, params=params)
            response.raise_for_status()
            
            commits = response.json()
            logger.info(f"Retrieved {len(commits)} commits from {repo_name}")
            return commits
            
        except Exception as e:
            logger.error(f"Error getting recent commits: {str(e)}")
            raise
    
    async def analyze_commit_for_incident(
        self,
        commit_sha: str,
        repo: str = None
    ) -> Dict[str, Any]:
        """Analyze a specific commit for incident-related changes"""
        try:
            repo_name = repo or self.repo
            url = f"{self.base_url}/repos/{self.org}/{repo_name}/commits/{commit_sha}"
            
            response = await self.session.get(url)
            response.raise_for_status()
            
            commit_data = response.json()
            
            # Analyze the commit
            analysis = {
                "sha": commit_sha,
                "message": commit_data.get("commit", {}).get("message", ""),
                "author": commit_data.get("commit", {}).get("author", {}).get("name", ""),
                "date": commit_data.get("commit", {}).get("author", {}).get("date", ""),
                "files_changed": [],
                "risk_score": 0,
                "categories": []
            }
            
            # Analyze changed files
            files = commit_data.get("files", [])
            for file in files:
                file_info = {
                    "filename": file.get("filename", ""),
                    "status": file.get("status", ""),
                    "additions": file.get("additions", 0),
                    "deletions": file.get("deletions", 0),
                    "changes": file.get("changes", 0),
                    "patch": file.get("patch", "")
                }
                analysis["files_changed"].append(file_info)
                
                # Calculate risk score
                if file_info["changes"] > 100:
                    analysis["risk_score"] += 3
                elif file_info["changes"] > 50:
                    analysis["risk_score"] += 2
                elif file_info["changes"] > 10:
                    analysis["risk_score"] += 1
                
                # Categorize changes
                filename = file_info["filename"].lower()
                if "config" in filename or ".env" in filename:
                    analysis["categories"].append("configuration")
                if "database" in filename or "migration" in filename:
                    analysis["categories"].append("database")
                if "api" in filename or "endpoint" in filename:
                    analysis["categories"].append("api")
                if "deploy" in filename or "docker" in filename:
                    analysis["categories"].append("deployment")
            
            # Deduplicate categories
            analysis["categories"] = list(set(analysis["categories"]))
            
            return analysis
            
        except Exception as e:
            logger.error(f"Error analyzing commit: {str(e)}")
            raise
    
    async def correlate_commits_with_incident(
        self,
        incident_time: datetime,
        affected_systems: List[str],
        time_window_hours: int = 24
    ) -> List[Dict[str, Any]]:
        """Correlate commits with incident timeline"""
        try:
            # Get commits in the time window before incident
            since = incident_time - timedelta(hours=time_window_hours)
            until = incident_time
            
            commits = await self.get_recent_commits(since=since, until=until)
            
            correlated_commits = []
            
            for commit in commits:
                commit_analysis = await self.analyze_commit_for_incident(commit["sha"])
                
                # Check if commit might be related to affected systems
                relevance_score = 0
                for system in affected_systems:
                    for file in commit_analysis["files_changed"]:
                        if system.lower() in file["filename"].lower():
                            relevance_score += 3
                
                # Check commit message for keywords
                message = commit_analysis["message"].lower()
                incident_keywords = ["fix", "bug", "issue", "error", "crash", "hotfix"]
                for keyword in incident_keywords:
                    if keyword in message:
                        relevance_score += 1
                
                if relevance_score > 0:
                    commit_analysis["relevance_score"] = relevance_score
                    commit_analysis["time_before_incident_hours"] = (
                        incident_time - datetime.fromisoformat(
                            commit_analysis["date"].replace("Z", "+00:00")
                        )
                    ).total_seconds() / 3600
                    correlated_commits.append(commit_analysis)
            
            # Sort by relevance
            correlated_commits.sort(key=lambda x: x["relevance_score"], reverse=True)
            
            logger.info(f"Found {len(correlated_commits)} correlated commits")
            return correlated_commits
            
        except Exception as e:
            logger.error(f"Error correlating commits: {str(e)}")
            return []
    
    async def create_fix_branch(
        self,
        incident_id: str,
        base_branch: str = "main",
        repo: str = None
    ) -> Dict[str, Any]:
        """Create a new branch for incident fix"""
        try:
            repo_name = repo or self.repo
            branch_name = f"fix/incident-{incident_id}"
            
            # Get base branch reference
            base_url = f"{self.base_url}/repos/{self.org}/{repo_name}/git/ref/heads/{base_branch}"
            response = await self.session.get(base_url)
            response.raise_for_status()
            
            base_sha = response.json()["object"]["sha"]
            
            # Create new branch
            create_url = f"{self.base_url}/repos/{self.org}/{repo_name}/git/refs"
            payload = {
                "ref": f"refs/heads/{branch_name}",
                "sha": base_sha
            }
            
            response = await self.session.post(create_url, json=payload)
            response.raise_for_status()
            
            logger.info(f"Created fix branch: {branch_name}")
            return {
                "branch_name": branch_name,
                "sha": base_sha,
                "url": f"https://github.com/{self.org}/{repo_name}/tree/{branch_name}"
            }
            
        except Exception as e:
            logger.error(f"Error creating fix branch: {str(e)}")
            raise
    
    async def create_pull_request(
        self,
        title: str,
        body: str,
        head_branch: str,
        base_branch: str = "main",
        repo: str = None,
        labels: List[str] = None,
        assignees: List[str] = None
    ) -> Dict[str, Any]:
        """Create a pull request for the fix"""
        try:
            repo_name = repo or self.repo
            url = f"{self.base_url}/repos/{self.org}/{repo_name}/pulls"
            
            payload = {
                "title": title,
                "body": body,
                "head": head_branch,
                "base": base_branch
            }
            
            response = await self.session.post(url, json=payload)
            response.raise_for_status()
            
            pr_data = response.json()
            pr_number = pr_data["number"]
            
            # Add labels if provided
            if labels:
                labels_url = f"{self.base_url}/repos/{self.org}/{repo_name}/issues/{pr_number}/labels"
                await self.session.post(labels_url, json={"labels": labels})
            
            # Add assignees if provided
            if assignees:
                assignees_url = f"{self.base_url}/repos/{self.org}/{repo_name}/issues/{pr_number}/assignees"
                await self.session.post(assignees_url, json={"assignees": assignees})
            
            logger.info(f"Created pull request #{pr_number}: {title}")
            return {
                "pr_number": pr_number,
                "url": pr_data["html_url"],
                "state": pr_data["state"],
                "created_at": pr_data["created_at"]
            }
            
        except Exception as e:
            logger.error(f"Error creating pull request: {str(e)}")
            raise
    
    async def create_automated_fix_pr(
        self,
        incident_id: str,
        incident_title: str,
        root_cause: str,
        fix_suggestions: Dict[str, Any],
        affected_systems: List[str],
        correlated_commits: List[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """Create an automated PR with fix suggestions"""
        try:
            # Create fix branch
            branch_info = await self.create_fix_branch(incident_id)
            
            # Prepare PR description
            pr_body = f"""## Incident Fix: {incident_title}

**Incident ID:** {incident_id}

### Root Cause
{root_cause}

### Affected Systems
{', '.join(affected_systems)}

### Suggested Fixes

#### Immediate Actions
"""
            for fix in fix_suggestions.get("immediate_fixes", []):
                pr_body += f"- {fix}\n"
            
            pr_body += "\n#### Long-term Solutions\n"
            for solution in fix_suggestions.get("long_term_solutions", []):
                pr_body += f"- {solution}\n"
            
            pr_body += "\n#### Preventive Measures\n"
            for measure in fix_suggestions.get("preventive_measures", []):
                pr_body += f"- {measure}\n"
            
            # Add correlated commits if available
            if correlated_commits:
                pr_body += "\n### Potentially Related Commits\n"
                for commit in correlated_commits[:3]:
                    pr_body += f"- [{commit['sha'][:7]}] {commit['message']} (Relevance: {commit.get('relevance_score', 0)})\n"
            
            pr_body += f"""
### Implementation Steps
"""
            for step in fix_suggestions.get("implementation_steps", []):
                pr_body += f"1. {step}\n"
            
            pr_body += f"""
### Risk Assessment
{fix_suggestions.get("risk_assessment", "Medium")}

**Success Probability:** {fix_suggestions.get("success_probability", 75)}%

---
*This PR was automatically generated by the Intelligent Incident Manager*
"""
            
            # Create PR
            pr_title = f"[INCIDENT-{incident_id}] Fix: {incident_title}"
            pr_info = await self.create_pull_request(
                title=pr_title,
                body=pr_body,
                head_branch=branch_info["branch_name"],
                labels=["incident-fix", "automated"],
                assignees=None  # Can be configured based on incident assignment
            )
            
            return {
                "branch": branch_info,
                "pull_request": pr_info,
                "status": "created",
                "timestamp": datetime.utcnow().isoformat()
            }
            
        except Exception as e:
            logger.error(f"Error creating automated fix PR: {str(e)}")
            raise
    
    async def get_pull_request_status(
        self,
        pr_number: int,
        repo: str = None
    ) -> Dict[str, Any]:
        """Get status of a pull request"""
        try:
            repo_name = repo or self.repo
            url = f"{self.base_url}/repos/{self.org}/{repo_name}/pulls/{pr_number}"
            
            response = await self.session.get(url)
            response.raise_for_status()
            
            pr_data = response.json()
            
            return {
                "number": pr_number,
                "state": pr_data["state"],
                "merged": pr_data["merged"],
                "mergeable": pr_data["mergeable"],
                "mergeable_state": pr_data["mergeable_state"],
                "comments": pr_data["comments"],
                "review_comments": pr_data["review_comments"],
                "commits": pr_data["commits"],
                "additions": pr_data["additions"],
                "deletions": pr_data["deletions"],
                "changed_files": pr_data["changed_files"]
            }
            
        except Exception as e:
            logger.error(f"Error getting PR status: {str(e)}")
            raise
    
    async def search_issues(
        self,
        query: str,
        repo: str = None,
        state: str = "all"
    ) -> List[Dict[str, Any]]:
        """Search GitHub issues"""
        try:
            repo_name = repo or self.repo
            search_query = f"{query} repo:{self.org}/{repo_name} is:issue state:{state}"
            
            url = f"{self.base_url}/search/issues"
            params = {"q": search_query}
            
            response = await self.session.get(url, params=params)
            response.raise_for_status()
            
            return response.json().get("items", [])
            
        except Exception as e:
            logger.error(f"Error searching issues: {str(e)}")
            raise
    
    async def create_issue(
        self,
        title: str,
        body: str,
        labels: List[str] = None,
        assignees: List[str] = None,
        repo: str = None
    ) -> Dict[str, Any]:
        """Create a GitHub issue"""
        try:
            repo_name = repo or self.repo
            url = f"{self.base_url}/repos/{self.org}/{repo_name}/issues"
            
            payload = {
                "title": title,
                "body": body
            }
            
            if labels:
                payload["labels"] = labels
            if assignees:
                payload["assignees"] = assignees
            
            response = await self.session.post(url, json=payload)
            response.raise_for_status()
            
            issue_data = response.json()
            logger.info(f"Created GitHub issue #{issue_data['number']}: {title}")
            
            return {
                "number": issue_data["number"],
                "url": issue_data["html_url"],
                "state": issue_data["state"],
                "created_at": issue_data["created_at"]
            }
            
        except Exception as e:
            logger.error(f"Error creating issue: {str(e)}")
            raise
    
    async def test_connection(self) -> bool:
        """Test connection to GitHub API"""
        try:
            url = f"{self.base_url}/user"
            response = await self.session.get(url)
            response.raise_for_status()
            
            logger.info("GitHub connection test successful")
            return True
            
        except Exception as e:
            logger.error(f"GitHub connection test failed: {str(e)}")
            return False

