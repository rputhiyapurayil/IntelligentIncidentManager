# Feedback Learning Service - Learn from Incident Outcomes

import asyncio
import json
import logging
from typing import Dict, List, Any, Optional
from datetime import datetime, timedelta
from collections import defaultdict
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.naive_bayes import MultinomialNB
from sklearn.metrics.pairwise import cosine_similarity
import pickle

from config import settings

logger = logging.getLogger(__name__)


class FeedbackLearningService:
    """Service for learning from incident outcomes and improving predictions"""
    
    def __init__(self):
        self.vectorizer = TfidfVectorizer(
            max_features=500,
            stop_words='english',
            ngram_range=(1, 3)
        )
        
        # Learning models
        self.severity_model = None
        self.category_model = None
        self.resolution_model = None
        
        # Knowledge base
        self.successful_fixes = []
        self.failed_fixes = []
        self.resolution_patterns = defaultdict(list)
        self.accuracy_metrics = {
            "triage_accuracy": [],
            "rca_accuracy": [],
            "fix_success_rate": []
        }
        
        # Load existing knowledge if available
        self._load_knowledge_base()
    
    async def record_incident_outcome(
        self,
        incident_id: str,
        incident_data: Dict[str, Any],
        ai_predictions: Dict[str, Any],
        actual_outcome: Dict[str, Any],
        feedback: Dict[str, Any] = None
    ) -> Dict[str, Any]:
        """Record incident outcome for learning"""
        try:
            outcome_record = {
                "incident_id": incident_id,
                "timestamp": datetime.utcnow().isoformat(),
                "incident_data": incident_data,
                "ai_predictions": ai_predictions,
                "actual_outcome": actual_outcome,
                "feedback": feedback or {},
                "learned": False
            }
            
            # Evaluate AI predictions
            evaluation = await self._evaluate_predictions(ai_predictions, actual_outcome)
            outcome_record["evaluation"] = evaluation
            
            # Extract learnings
            learnings = await self._extract_learnings(outcome_record)
            outcome_record["learnings"] = learnings
            
            # Update knowledge base
            await self._update_knowledge_base(outcome_record)
            
            # Update accuracy metrics
            self._update_accuracy_metrics(evaluation)
            
            logger.info(f"Recorded outcome for incident {incident_id}")
            
            return {
                "success": True,
                "outcome_id": incident_id,
                "evaluation": evaluation,
                "learnings": learnings,
                "knowledge_base_updated": True
            }
            
        except Exception as e:
            logger.error(f"Error recording incident outcome: {str(e)}")
            return {"success": False, "error": str(e)}
    
    async def _evaluate_predictions(
        self,
        predictions: Dict[str, Any],
        actual: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Evaluate accuracy of AI predictions"""
        evaluation = {
            "triage_accuracy": 0.0,
            "rca_accuracy": 0.0,
            "fix_effectiveness": 0.0,
            "overall_score": 0.0
        }
        
        # Evaluate triage predictions
        if "triage" in predictions:
            triage_pred = predictions["triage"]
            triage_actual = actual.get("triage", {})
            
            triage_matches = 0
            triage_total = 0
            
            # Check priority
            if triage_pred.get("priority") == triage_actual.get("priority"):
                triage_matches += 1
            triage_total += 1
            
            # Check category
            if triage_pred.get("category") == triage_actual.get("category"):
                triage_matches += 1
            triage_total += 1
            
            # Check assignment group
            if triage_pred.get("assignment_group") == triage_actual.get("assignment_group"):
                triage_matches += 1
            triage_total += 1
            
            evaluation["triage_accuracy"] = triage_matches / triage_total if triage_total > 0 else 0
        
        # Evaluate RCA predictions
        if "root_cause" in predictions and "root_cause" in actual:
            # Use text similarity for RCA evaluation
            pred_rca = predictions["root_cause"]
            actual_rca = actual["root_cause"]
            
            if pred_rca and actual_rca:
                try:
                    vectors = self.vectorizer.fit_transform([pred_rca, actual_rca])
                    similarity = cosine_similarity(vectors[0:1], vectors[1:2])[0][0]
                    evaluation["rca_accuracy"] = float(similarity)
                except:
                    evaluation["rca_accuracy"] = 0.5 if pred_rca.lower() in actual_rca.lower() else 0.0
        
        # Evaluate fix effectiveness
        if "fix_suggestions" in predictions and "resolution" in actual:
            fix_applied = actual["resolution"].get("fix_applied")
            fix_successful = actual["resolution"].get("successful", False)
            
            if fix_applied and fix_successful:
                # Check if applied fix was in our suggestions
                suggested_fixes = predictions["fix_suggestions"].get("immediate_fixes", [])
                
                for suggestion in suggested_fixes:
                    if any(word in fix_applied.lower() for word in suggestion.lower().split()):
                        evaluation["fix_effectiveness"] = 1.0
                        break
                
                if evaluation["fix_effectiveness"] == 0.0:
                    evaluation["fix_effectiveness"] = 0.5  # Fix worked but wasn't suggested
            elif fix_applied and not fix_successful:
                evaluation["fix_effectiveness"] = 0.0
        
        # Calculate overall score
        scores = [
            evaluation["triage_accuracy"],
            evaluation["rca_accuracy"],
            evaluation["fix_effectiveness"]
        ]
        evaluation["overall_score"] = sum(scores) / len(scores)
        
        return evaluation
    
    async def _extract_learnings(
        self,
        outcome_record: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Extract learnings from incident outcome"""
        learnings = {
            "patterns": [],
            "successful_approaches": [],
            "failed_approaches": [],
            "recommendations": []
        }
        
        evaluation = outcome_record["evaluation"]
        incident_data = outcome_record["incident_data"]
        actual_outcome = outcome_record["actual_outcome"]
        
        # Learn from successful resolutions
        if actual_outcome.get("resolution", {}).get("successful"):
            learnings["successful_approaches"].append({
                "incident_type": incident_data.get("category"),
                "root_cause": actual_outcome.get("root_cause"),
                "resolution": actual_outcome["resolution"].get("fix_applied"),
                "time_to_resolve": actual_outcome["resolution"].get("time_to_resolve"),
                "effectiveness_score": 1.0
            })
        
        # Learn from failed predictions
        if evaluation["overall_score"] < 0.6:
            learnings["failed_approaches"].append({
                "predicted": outcome_record["ai_predictions"],
                "actual": actual_outcome,
                "error_analysis": self._analyze_prediction_error(
                    outcome_record["ai_predictions"],
                    actual_outcome
                )
            })
        
        # Extract patterns
        patterns = self._identify_patterns(incident_data, actual_outcome)
        learnings["patterns"].extend(patterns)
        
        # Generate recommendations for improvement
        recommendations = self._generate_improvement_recommendations(evaluation, outcome_record)
        learnings["recommendations"].extend(recommendations)
        
        return learnings
    
    def _analyze_prediction_error(
        self,
        predictions: Dict[str, Any],
        actual: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Analyze why predictions were incorrect"""
        error_analysis = {
            "error_type": [],
            "potential_causes": [],
            "missing_information": []
        }
        
        # Analyze triage errors
        if "triage" in predictions and "triage" in actual:
            pred_triage = predictions["triage"]
            actual_triage = actual["triage"]
            
            if pred_triage.get("priority") != actual_triage.get("priority"):
                error_analysis["error_type"].append("priority_mismatch")
                error_analysis["potential_causes"].append(
                    "Severity assessment may need recalibration"
                )
            
            if pred_triage.get("category") != actual_triage.get("category"):
                error_analysis["error_type"].append("category_mismatch")
                error_analysis["potential_causes"].append(
                    "Category classification needs more training data"
                )
        
        # Analyze RCA errors
        if "root_cause" in predictions and "root_cause" in actual:
            if predictions["root_cause"] != actual["root_cause"]:
                error_analysis["error_type"].append("incorrect_rca")
                error_analysis["potential_causes"].append(
                    "Need more contextual data for root cause analysis"
                )
                error_analysis["missing_information"].append("historical_patterns")
        
        return error_analysis
    
    def _identify_patterns(
        self,
        incident_data: Dict[str, Any],
        outcome: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        """Identify patterns in incident and resolution"""
        patterns = []
        
        # Pattern: Category + Root Cause + Resolution
        if "category" in incident_data and "root_cause" in outcome:
            patterns.append({
                "type": "category_resolution",
                "category": incident_data["category"],
                "root_cause": outcome["root_cause"],
                "resolution": outcome.get("resolution", {}).get("fix_applied"),
                "success": outcome.get("resolution", {}).get("successful", False)
            })
        
        # Pattern: Time-based patterns
        created_at = incident_data.get("created_at")
        if isinstance(created_at, str):
            created_at = datetime.fromisoformat(created_at.replace("Z", "+00:00"))
            
            patterns.append({
                "type": "temporal",
                "hour_of_day": created_at.hour,
                "day_of_week": created_at.weekday(),
                "category": incident_data.get("category")
            })
        
        return patterns
    
    def _generate_improvement_recommendations(
        self,
        evaluation: Dict[str, Any],
        outcome_record: Dict[str, Any]
    ) -> List[str]:
        """Generate recommendations for improving predictions"""
        recommendations = []
        
        if evaluation["triage_accuracy"] < 0.7:
            recommendations.append(
                "Improve triage accuracy by collecting more labeled examples for similar incident types"
            )
        
        if evaluation["rca_accuracy"] < 0.6:
            recommendations.append(
                "Enhance root cause analysis with more historical incident data and log correlation"
            )
        
        if evaluation["fix_effectiveness"] < 0.5:
            recommendations.append(
                "Update fix suggestion database with successful resolutions from this incident type"
            )
        
        # Check if we have feedback
        feedback = outcome_record.get("feedback", {})
        if feedback.get("comments"):
            recommendations.append(
                f"User feedback: {feedback['comments']}"
            )
        
        return recommendations
    
    async def _update_knowledge_base(
        self,
        outcome_record: Dict[str, Any]
    ):
        """Update knowledge base with new learnings"""
        try:
            # Update successful fixes
            if outcome_record["actual_outcome"].get("resolution", {}).get("successful"):
                fix_record = {
                    "incident_type": outcome_record["incident_data"].get("category"),
                    "root_cause": outcome_record["actual_outcome"].get("root_cause"),
                    "fix": outcome_record["actual_outcome"]["resolution"].get("fix_applied"),
                    "timestamp": outcome_record["timestamp"],
                    "effectiveness": outcome_record["evaluation"]["fix_effectiveness"]
                }
                self.successful_fixes.append(fix_record)
                
                # Add to resolution patterns
                category = outcome_record["incident_data"].get("category", "general")
                self.resolution_patterns[category].append(fix_record)
            else:
                # Record failed fix
                if outcome_record["actual_outcome"].get("resolution"):
                    self.failed_fixes.append({
                        "incident_type": outcome_record["incident_data"].get("category"),
                        "attempted_fix": outcome_record["actual_outcome"]["resolution"].get("fix_applied"),
                        "timestamp": outcome_record["timestamp"]
                    })
            
            # Trim knowledge base to prevent unbounded growth
            max_records = 1000
            if len(self.successful_fixes) > max_records:
                self.successful_fixes = self.successful_fixes[-max_records:]
            if len(self.failed_fixes) > max_records:
                self.failed_fixes = self.failed_fixes[-max_records:]
            
            # Save knowledge base
            self._save_knowledge_base()
            
        except Exception as e:
            logger.error(f"Error updating knowledge base: {str(e)}")
    
    def _update_accuracy_metrics(self, evaluation: Dict[str, Any]):
        """Update running accuracy metrics"""
        self.accuracy_metrics["triage_accuracy"].append(evaluation["triage_accuracy"])
        self.accuracy_metrics["rca_accuracy"].append(evaluation["rca_accuracy"])
        self.accuracy_metrics["fix_success_rate"].append(evaluation["fix_effectiveness"])
        
        # Keep only recent metrics
        max_metrics = 500
        for key in self.accuracy_metrics:
            if len(self.accuracy_metrics[key]) > max_metrics:
                self.accuracy_metrics[key] = self.accuracy_metrics[key][-max_metrics:]
    
    async def get_institutional_knowledge(
        self,
        incident_type: str = None,
        root_cause: str = None,
        limit: int = 10
    ) -> Dict[str, Any]:
        """Retrieve institutional knowledge for incident handling"""
        try:
            knowledge = {
                "successful_fixes": [],
                "common_patterns": [],
                "best_practices": [],
                "warnings": []
            }
            
            # Filter successful fixes
            relevant_fixes = self.successful_fixes
            
            if incident_type:
                relevant_fixes = [
                    f for f in relevant_fixes
                    if f.get("incident_type") == incident_type
                ]
            
            if root_cause:
                relevant_fixes = [
                    f for f in relevant_fixes
                    if root_cause.lower() in f.get("root_cause", "").lower()
                ]
            
            # Sort by effectiveness and recency
            relevant_fixes.sort(
                key=lambda x: (
                    x.get("effectiveness", 0),
                    datetime.fromisoformat(x["timestamp"])
                ),
                reverse=True
            )
            
            knowledge["successful_fixes"] = relevant_fixes[:limit]
            
            # Extract common patterns
            if incident_type and incident_type in self.resolution_patterns:
                patterns = self.resolution_patterns[incident_type]
                
                # Find most common root causes
                root_cause_freq = defaultdict(int)
                for pattern in patterns:
                    rc = pattern.get("root_cause")
                    if rc:
                        root_cause_freq[rc] += 1
                
                common_causes = sorted(
                    root_cause_freq.items(),
                    key=lambda x: x[1],
                    reverse=True
                )[:5]
                
                knowledge["common_patterns"] = [
                    {
                        "root_cause": cause,
                        "frequency": count,
                        "percentage": round(count / len(patterns) * 100, 1)
                    }
                    for cause, count in common_causes
                ]
            
            # Add warnings from failed fixes
            if incident_type:
                failed = [
                    f for f in self.failed_fixes
                    if f.get("incident_type") == incident_type
                ]
                
                if failed:
                    knowledge["warnings"] = [
                        f"Avoid: {f['attempted_fix']}"
                        for f in failed[-5:]
                    ]
            
            return knowledge
            
        except Exception as e:
            logger.error(f"Error retrieving institutional knowledge: {str(e)}")
            return {"error": str(e)}
    
    async def get_performance_metrics(self) -> Dict[str, Any]:
        """Get current performance metrics"""
        try:
            metrics = {
                "triage_accuracy": 0.0,
                "rca_accuracy": 0.0,
                "fix_success_rate": 0.0,
                "total_incidents_learned": 0,
                "knowledge_base_size": 0,
                "trend": {}
            }
            
            # Calculate averages
            if self.accuracy_metrics["triage_accuracy"]:
                metrics["triage_accuracy"] = round(
                    np.mean(self.accuracy_metrics["triage_accuracy"]), 3
                )
            
            if self.accuracy_metrics["rca_accuracy"]:
                metrics["rca_accuracy"] = round(
                    np.mean(self.accuracy_metrics["rca_accuracy"]), 3
                )
            
            if self.accuracy_metrics["fix_success_rate"]:
                metrics["fix_success_rate"] = round(
                    np.mean(self.accuracy_metrics["fix_success_rate"]), 3
                )
            
            metrics["total_incidents_learned"] = len(self.successful_fixes) + len(self.failed_fixes)
            metrics["knowledge_base_size"] = len(self.successful_fixes)
            
            # Calculate trends (compare recent vs older)
            for metric_name, values in self.accuracy_metrics.items():
                if len(values) > 20:
                    recent = values[-10:]
                    older = values[-20:-10]
                    
                    recent_avg = np.mean(recent)
                    older_avg = np.mean(older)
                    
                    if recent_avg > older_avg:
                        metrics["trend"][metric_name] = "improving"
                    elif recent_avg < older_avg:
                        metrics["trend"][metric_name] = "declining"
                    else:
                        metrics["trend"][metric_name] = "stable"
            
            return metrics
            
        except Exception as e:
            logger.error(f"Error getting performance metrics: {str(e)}")
            return {"error": str(e)}
    
    def _save_knowledge_base(self):
        """Save knowledge base to disk"""
        try:
            knowledge_data = {
                "successful_fixes": self.successful_fixes,
                "failed_fixes": self.failed_fixes,
                "resolution_patterns": dict(self.resolution_patterns),
                "accuracy_metrics": self.accuracy_metrics,
                "version": "1.0",
                "last_updated": datetime.utcnow().isoformat()
            }
            
            with open("knowledge_base.json", "w") as f:
                json.dump(knowledge_data, f, indent=2)
            
            logger.info("Knowledge base saved successfully")
            
        except Exception as e:
            logger.error(f"Error saving knowledge base: {str(e)}")
    
    def _load_knowledge_base(self):
        """Load knowledge base from disk"""
        try:
            with open("knowledge_base.json", "r") as f:
                knowledge_data = json.load(f)
            
            self.successful_fixes = knowledge_data.get("successful_fixes", [])
            self.failed_fixes = knowledge_data.get("failed_fixes", [])
            self.resolution_patterns = defaultdict(
                list,
                knowledge_data.get("resolution_patterns", {})
            )
            self.accuracy_metrics = knowledge_data.get("accuracy_metrics", {
                "triage_accuracy": [],
                "rca_accuracy": [],
                "fix_success_rate": []
            })
            
            logger.info(f"Knowledge base loaded: {len(self.successful_fixes)} successful fixes")
            
        except FileNotFoundError:
            logger.info("No existing knowledge base found, starting fresh")
        except Exception as e:
            logger.error(f"Error loading knowledge base: {str(e)}")
    
    async def suggest_improvements(self) -> List[Dict[str, Any]]:
        """Suggest improvements based on learning"""
        suggestions = []
        
        metrics = await self.get_performance_metrics()
        
        # Triage improvements
        if metrics["triage_accuracy"] < 0.75:
            suggestions.append({
                "area": "triage",
                "priority": "high",
                "suggestion": "Triage accuracy is below target. Consider adding more training data and refining category definitions.",
                "current_performance": metrics["triage_accuracy"],
                "target": 0.85
            })
        
        # RCA improvements
        if metrics["rca_accuracy"] < 0.70:
            suggestions.append({
                "area": "root_cause_analysis",
                "priority": "high",
                "suggestion": "Root cause analysis needs improvement. Enhance log correlation and historical data analysis.",
                "current_performance": metrics["rca_accuracy"],
                "target": 0.80
            })
        
        # Fix suggestions improvements
        if metrics["fix_success_rate"] < 0.60:
            suggestions.append({
                "area": "fix_suggestions",
                "priority": "medium",
                "suggestion": "Fix success rate is low. Update fix database with more successful resolutions.",
                "current_performance": metrics["fix_success_rate"],
                "target": 0.75
            })
        
        # Check for declining trends
        for metric_name, trend in metrics.get("trend", {}).items():
            if trend == "declining":
                suggestions.append({
                    "area": metric_name,
                    "priority": "medium",
                    "suggestion": f"Performance for {metric_name} is declining. Review recent incidents and feedback.",
                    "trend": "declining"
                })
        
        return suggestions

