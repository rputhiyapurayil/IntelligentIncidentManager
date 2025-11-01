# Alert Correlation Service - Convert Noisy Alerts into Actionable Insights

import asyncio
import logging
from typing import Dict, List, Any, Optional, Tuple
from datetime import datetime, timedelta
from collections import defaultdict
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from sklearn.cluster import DBSCAN

from config import settings

logger = logging.getLogger(__name__)


class AlertCorrelationService:
    """Service for correlating and deduplicating alerts"""
    
    def __init__(self):
        self.vectorizer = TfidfVectorizer(
            max_features=500,
            stop_words='english',
            ngram_range=(1, 2)
        )
        
        # Alert suppression rules
        self.suppression_rules = {}
        
        # Alert history for pattern detection
        self.alert_history = []
        self.max_history_size = 10000
    
    async def correlate_alerts(
        self,
        alerts: List[Dict[str, Any]],
        time_window_minutes: int = 15,
        similarity_threshold: float = 0.7
    ) -> Dict[str, Any]:
        """Correlate multiple alerts to identify patterns and relationships"""
        try:
            if not alerts:
                return {
                    "correlated_groups": [],
                    "total_alerts": 0,
                    "actionable_incidents": []
                }
            
            # Add to history
            self._add_to_history(alerts)
            
            # Group alerts by time proximity
            time_groups = self._group_by_time(alerts, time_window_minutes)
            
            # Analyze each time group
            correlated_groups = []
            actionable_incidents = []
            
            for time_group in time_groups:
                # Deduplicate similar alerts
                deduplicated = await self._deduplicate_alerts(time_group, similarity_threshold)
                
                # Find causal relationships
                causal_chains = await self._identify_causal_chains(deduplicated)
                
                # Determine if this is an actionable incident
                incident_analysis = await self._analyze_incident_significance(
                    deduplicated, causal_chains
                )
                
                group_info = {
                    "time_window": {
                        "start": min(a["timestamp"] for a in time_group),
                        "end": max(a["timestamp"] for a in time_group)
                    },
                    "original_alert_count": len(time_group),
                    "unique_alerts": len(deduplicated),
                    "noise_reduction": (1 - len(deduplicated) / len(time_group)) * 100,
                    "alerts": deduplicated,
                    "causal_chains": causal_chains,
                    "incident_analysis": incident_analysis
                }
                
                correlated_groups.append(group_info)
                
                # If actionable, create incident
                if incident_analysis["is_actionable"]:
                    actionable_incidents.append({
                        "group": group_info,
                        "severity": incident_analysis["severity"],
                        "priority": incident_analysis["priority"],
                        "title": incident_analysis["suggested_title"],
                        "description": incident_analysis["description"],
                        "affected_systems": incident_analysis["affected_systems"],
                        "root_alert": incident_analysis["root_alert"]
                    })
            
            # Detect recurring patterns
            patterns = await self._detect_recurring_patterns(self.alert_history)
            
            return {
                "correlated_groups": correlated_groups,
                "total_alerts": len(alerts),
                "unique_incidents": len(actionable_incidents),
                "noise_reduction_percentage": self._calculate_overall_noise_reduction(
                    len(alerts), len(actionable_incidents)
                ),
                "actionable_incidents": actionable_incidents,
                "recurring_patterns": patterns,
                "analysis_timestamp": datetime.utcnow().isoformat()
            }
            
        except Exception as e:
            logger.error(f"Error correlating alerts: {str(e)}")
            return {
                "error": str(e),
                "correlated_groups": [],
                "total_alerts": len(alerts),
                "actionable_incidents": []
            }
    
    async def _deduplicate_alerts(
        self,
        alerts: List[Dict[str, Any]],
        similarity_threshold: float = 0.7
    ) -> List[Dict[str, Any]]:
        """Deduplicate similar alerts"""
        try:
            if len(alerts) <= 1:
                return alerts
            
            # Extract text features
            alert_texts = [
                f"{a.get('title', '')} {a.get('message', '')} {a.get('source', '')}"
                for a in alerts
            ]
            
            # Vectorize
            vectors = self.vectorizer.fit_transform(alert_texts)
            
            # Calculate similarity matrix
            similarity_matrix = cosine_similarity(vectors)
            
            # Use DBSCAN clustering to group similar alerts
            clustering = DBSCAN(
                eps=1 - similarity_threshold,
                min_samples=1,
                metric='precomputed'
            )
            
            # Convert similarity to distance
            distance_matrix = 1 - similarity_matrix
            clusters = clustering.fit_predict(distance_matrix)
            
            # Keep representative from each cluster
            unique_alerts = []
            cluster_map = defaultdict(list)
            
            for idx, cluster_id in enumerate(clusters):
                cluster_map[cluster_id].append(idx)
            
            for cluster_id, indices in cluster_map.items():
                if len(indices) == 1:
                    # Single alert, keep as is
                    unique_alerts.append(alerts[indices[0]])
                else:
                    # Multiple similar alerts, merge them
                    merged_alert = self._merge_alerts([alerts[i] for i in indices])
                    unique_alerts.append(merged_alert)
            
            logger.info(f"Deduplicated {len(alerts)} alerts to {len(unique_alerts)} unique alerts")
            return unique_alerts
            
        except Exception as e:
            logger.error(f"Error deduplicating alerts: {str(e)}")
            return alerts
    
    def _merge_alerts(self, alerts: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Merge multiple similar alerts into one"""
        if not alerts:
            return {}
        
        # Use first alert as base
        merged = alerts[0].copy()
        merged["duplicate_count"] = len(alerts)
        merged["merged_from"] = [a.get("id") for a in alerts]
        
        # Aggregate severities (take highest)
        severities = ["critical", "high", "medium", "low"]
        highest_severity = "low"
        for alert in alerts:
            alert_severity = alert.get("severity", "low").lower()
            if alert_severity in severities:
                if severities.index(alert_severity) < severities.index(highest_severity):
                    highest_severity = alert_severity
        
        merged["severity"] = highest_severity
        
        # Combine affected systems
        all_systems = set()
        for alert in alerts:
            systems = alert.get("affected_systems", [])
            if isinstance(systems, list):
                all_systems.update(systems)
            elif isinstance(systems, str):
                all_systems.add(systems)
        
        merged["affected_systems"] = list(all_systems)
        
        # Add occurrence times
        merged["occurrences"] = [
            {
                "timestamp": a.get("timestamp"),
                "source": a.get("source")
            }
            for a in alerts
        ]
        
        return merged
    
    def _group_by_time(
        self,
        alerts: List[Dict[str, Any]],
        time_window_minutes: int
    ) -> List[List[Dict[str, Any]]]:
        """Group alerts by time proximity"""
        if not alerts:
            return []
        
        # Sort by timestamp
        sorted_alerts = sorted(
            alerts,
            key=lambda x: datetime.fromisoformat(
                x["timestamp"].replace("Z", "+00:00")
            ) if isinstance(x["timestamp"], str) else x["timestamp"]
        )
        
        groups = []
        current_group = [sorted_alerts[0]]
        
        for alert in sorted_alerts[1:]:
            # Get timestamps
            current_time = datetime.fromisoformat(
                alert["timestamp"].replace("Z", "+00:00")
            ) if isinstance(alert["timestamp"], str) else alert["timestamp"]
            
            group_start = datetime.fromisoformat(
                current_group[0]["timestamp"].replace("Z", "+00:00")
            ) if isinstance(current_group[0]["timestamp"], str) else current_group[0]["timestamp"]
            
            # Check if within time window
            time_diff = (current_time - group_start).total_seconds() / 60
            
            if time_diff <= time_window_minutes:
                current_group.append(alert)
            else:
                groups.append(current_group)
                current_group = [alert]
        
        if current_group:
            groups.append(current_group)
        
        return groups
    
    async def _identify_causal_chains(
        self,
        alerts: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """Identify causal relationships between alerts"""
        try:
            causal_chains = []
            
            # Sort by timestamp
            sorted_alerts = sorted(
                alerts,
                key=lambda x: datetime.fromisoformat(
                    x["timestamp"].replace("Z", "+00:00")
                ) if isinstance(x["timestamp"], str) else x["timestamp"]
            )
            
            # Define causal patterns
            causal_patterns = [
                {
                    "cause_keywords": ["disk", "storage", "full"],
                    "effect_keywords": ["memory", "performance", "slow"],
                    "relationship": "disk_full_causes_performance"
                },
                {
                    "cause_keywords": ["network", "connection", "timeout"],
                    "effect_keywords": ["api", "service", "unavailable"],
                    "relationship": "network_causes_service_failure"
                },
                {
                    "cause_keywords": ["database", "connection", "pool"],
                    "effect_keywords": ["application", "error", "500"],
                    "relationship": "db_causes_app_error"
                },
                {
                    "cause_keywords": ["cpu", "high", "load"],
                    "effect_keywords": ["timeout", "slow", "latency"],
                    "relationship": "cpu_causes_timeout"
                }
            ]
            
            # Look for causal patterns
            for i, cause_alert in enumerate(sorted_alerts[:-1]):
                for effect_alert in sorted_alerts[i+1:]:
                    # Check time proximity (effect should follow cause within 10 minutes)
                    cause_time = datetime.fromisoformat(
                        cause_alert["timestamp"].replace("Z", "+00:00")
                    ) if isinstance(cause_alert["timestamp"], str) else cause_alert["timestamp"]
                    
                    effect_time = datetime.fromisoformat(
                        effect_alert["timestamp"].replace("Z", "+00:00")
                    ) if isinstance(effect_alert["timestamp"], str) else effect_alert["timestamp"]
                    
                    time_diff = (effect_time - cause_time).total_seconds() / 60
                    
                    if 0 < time_diff <= 10:
                        # Check for causal patterns
                        cause_text = f"{cause_alert.get('title', '')} {cause_alert.get('message', '')}".lower()
                        effect_text = f"{effect_alert.get('title', '')} {effect_alert.get('message', '')}".lower()
                        
                        for pattern in causal_patterns:
                            cause_match = any(kw in cause_text for kw in pattern["cause_keywords"])
                            effect_match = any(kw in effect_text for kw in pattern["effect_keywords"])
                            
                            if cause_match and effect_match:
                                causal_chains.append({
                                    "cause_alert_id": cause_alert.get("id"),
                                    "effect_alert_id": effect_alert.get("id"),
                                    "relationship_type": pattern["relationship"],
                                    "time_difference_minutes": round(time_diff, 2),
                                    "confidence": 0.8
                                })
            
            return causal_chains
            
        except Exception as e:
            logger.error(f"Error identifying causal chains: {str(e)}")
            return []
    
    async def _analyze_incident_significance(
        self,
        alerts: List[Dict[str, Any]],
        causal_chains: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """Determine if alerts constitute an actionable incident"""
        try:
            if not alerts:
                return {"is_actionable": False}
            
            # Analyze severity distribution
            severity_counts = defaultdict(int)
            for alert in alerts:
                severity = alert.get("severity", "low").lower()
                severity_counts[severity] += 1
            
            # Determine overall severity
            if severity_counts["critical"] > 0:
                overall_severity = "critical"
            elif severity_counts["high"] > 1:
                overall_severity = "high"
            elif severity_counts["high"] > 0 or severity_counts["medium"] > 2:
                overall_severity = "medium"
            else:
                overall_severity = "low"
            
            # Collect affected systems
            affected_systems = set()
            for alert in alerts:
                systems = alert.get("affected_systems", [])
                if isinstance(systems, list):
                    affected_systems.update(systems)
                elif isinstance(systems, str) and systems:
                    affected_systems.add(systems)
            
            # Determine if actionable
            is_actionable = (
                overall_severity in ["critical", "high"] or
                len(affected_systems) > 2 or
                len(causal_chains) > 0 or
                len(alerts) > 3
            )
            
            # Generate title and description
            if causal_chains:
                root_alert = next(
                    (a for a in alerts if a.get("id") == causal_chains[0]["cause_alert_id"]),
                    alerts[0]
                )
                suggested_title = f"Cascading Issue: {root_alert.get('title', 'Multiple Alerts')}"
                description = f"Root cause alert triggered {len(causal_chains)} downstream effects. "
            else:
                root_alert = max(alerts, key=lambda a: {
                    "critical": 4, "high": 3, "medium": 2, "low": 1
                }.get(a.get("severity", "low").lower(), 0))
                suggested_title = root_alert.get("title", "Multiple Correlated Alerts")
                description = f"Correlated {len(alerts)} alerts across affected systems. "
            
            description += f"Affected systems: {', '.join(list(affected_systems)[:5])}"
            
            # Determine priority
            priority_map = {
                "critical": "Critical",
                "high": "High",
                "medium": "Medium",
                "low": "Low"
            }
            
            return {
                "is_actionable": is_actionable,
                "severity": overall_severity,
                "priority": priority_map.get(overall_severity, "Medium"),
                "confidence": 0.85 if causal_chains else 0.7,
                "affected_systems": list(affected_systems),
                "suggested_title": suggested_title,
                "description": description,
                "root_alert": root_alert,
                "alert_count": len(alerts),
                "has_causal_chain": len(causal_chains) > 0
            }
            
        except Exception as e:
            logger.error(f"Error analyzing incident significance: {str(e)}")
            return {"is_actionable": False, "error": str(e)}
    
    async def _detect_recurring_patterns(
        self,
        alert_history: List[Dict[str, Any]],
        lookback_hours: int = 24
    ) -> List[Dict[str, Any]]:
        """Detect recurring alert patterns"""
        try:
            if len(alert_history) < 10:
                return []
            
            # Filter to recent history
            cutoff_time = datetime.utcnow() - timedelta(hours=lookback_hours)
            recent_alerts = [
                a for a in alert_history
                if datetime.fromisoformat(
                    a["timestamp"].replace("Z", "+00:00")
                ) > cutoff_time
            ]
            
            if not recent_alerts:
                return []
            
            # Group by alert signature (title + severity)
            signature_groups = defaultdict(list)
            for alert in recent_alerts:
                signature = f"{alert.get('title', 'unknown')}_{alert.get('severity', 'low')}"
                signature_groups[signature].append(alert)
            
            # Identify patterns
            patterns = []
            for signature, alerts in signature_groups.items():
                if len(alerts) >= 3:  # At least 3 occurrences
                    # Calculate frequency
                    timestamps = [
                        datetime.fromisoformat(a["timestamp"].replace("Z", "+00:00"))
                        for a in alerts
                    ]
                    timestamps.sort()
                    
                    intervals = [
                        (timestamps[i+1] - timestamps[i]).total_seconds() / 60
                        for i in range(len(timestamps) - 1)
                    ]
                    
                    avg_interval = np.mean(intervals) if intervals else 0
                    
                    patterns.append({
                        "signature": signature,
                        "occurrences": len(alerts),
                        "average_interval_minutes": round(avg_interval, 2),
                        "first_occurrence": timestamps[0].isoformat(),
                        "last_occurrence": timestamps[-1].isoformat(),
                        "severity": alerts[0].get("severity"),
                        "is_frequent": len(alerts) > 5,
                        "is_periodic": avg_interval > 0 and np.std(intervals) < avg_interval * 0.3
                    })
            
            # Sort by occurrences
            patterns.sort(key=lambda x: x["occurrences"], reverse=True)
            
            return patterns[:10]  # Return top 10 patterns
            
        except Exception as e:
            logger.error(f"Error detecting recurring patterns: {str(e)}")
            return []
    
    def _add_to_history(self, alerts: List[Dict[str, Any]]):
        """Add alerts to history"""
        self.alert_history.extend(alerts)
        
        # Keep only recent history
        if len(self.alert_history) > self.max_history_size:
            # Sort by timestamp and keep most recent
            self.alert_history.sort(
                key=lambda x: datetime.fromisoformat(
                    x["timestamp"].replace("Z", "+00:00")
                ) if isinstance(x["timestamp"], str) else x["timestamp"],
                reverse=True
            )
            self.alert_history = self.alert_history[:self.max_history_size]
    
    def _calculate_overall_noise_reduction(
        self,
        total_alerts: int,
        actionable_incidents: int
    ) -> float:
        """Calculate overall noise reduction percentage"""
        if total_alerts == 0:
            return 0.0
        
        return round((1 - actionable_incidents / total_alerts) * 100, 2)
    
    async def create_suppression_rule(
        self,
        rule_name: str,
        conditions: Dict[str, Any],
        duration_minutes: int = 60
    ) -> Dict[str, Any]:
        """Create alert suppression rule"""
        try:
            rule = {
                "name": rule_name,
                "conditions": conditions,
                "duration_minutes": duration_minutes,
                "created_at": datetime.utcnow().isoformat(),
                "expires_at": (datetime.utcnow() + timedelta(minutes=duration_minutes)).isoformat(),
                "suppressed_count": 0
            }
            
            self.suppression_rules[rule_name] = rule
            logger.info(f"Created suppression rule: {rule_name}")
            
            return rule
            
        except Exception as e:
            logger.error(f"Error creating suppression rule: {str(e)}")
            raise
    
    async def should_suppress_alert(
        self,
        alert: Dict[str, Any]
    ) -> Tuple[bool, Optional[str]]:
        """Check if alert should be suppressed"""
        try:
            current_time = datetime.utcnow()
            
            for rule_name, rule in self.suppression_rules.items():
                # Check if rule is expired
                expires_at = datetime.fromisoformat(rule["expires_at"])
                if current_time > expires_at:
                    continue
                
                # Check if alert matches conditions
                conditions = rule["conditions"]
                matches = True
                
                for key, value in conditions.items():
                    if alert.get(key) != value:
                        matches = False
                        break
                
                if matches:
                    rule["suppressed_count"] += 1
                    return True, rule_name
            
            return False, None
            
        except Exception as e:
            logger.error(f"Error checking suppression: {str(e)}")
            return False, None

