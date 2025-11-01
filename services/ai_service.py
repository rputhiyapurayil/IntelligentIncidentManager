# AI Triage and Root Cause Analysis Service

import asyncio
import json
import logging
from typing import Dict, List, Any, Optional, Tuple
from datetime import datetime
import re
from openai import AsyncOpenAI
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
import numpy as np

from config import settings

logger = logging.getLogger(__name__)


class AITriageService:
    """AI-powered incident triage and root cause analysis service"""
    
    def __init__(self, feedback_service=None):
        self.openai_client = AsyncOpenAI(api_key=settings.openai_api_key)
        self.model = settings.openai_model
        self.max_tokens = settings.openai_max_tokens
        
        # Initialize ML components
        self.vectorizer = TfidfVectorizer(
            max_features=1000,
            stop_words='english',
            ngram_range=(1, 2)
        )
        
        # Historical data for learning
        self.historical_incidents = []
        self.historical_fixes = []
        
        # Feedback learning integration
        self.feedback_service = feedback_service
    
    async def triage_incident(
        self,
        incident_data: Dict[str, Any],
        context_data: Dict[str, Any] = None
    ) -> Dict[str, Any]:
        """AI-powered incident triage and classification"""
        try:
            # Prepare context for AI analysis
            context = self._prepare_triage_context(incident_data, context_data)
            
            # Use LLM for triage analysis
            triage_prompt = f"""
            Analyze this incident and provide triage recommendations:
            
            Incident Data:
            {json.dumps(incident_data, indent=2)}
            
            Context Data:
            {json.dumps(context_data or {}, indent=2)}
            
            Please provide:
            1. Urgency level (1-5, where 5 is critical)
            2. Impact level (1-5, where 5 is high impact)
            3. Priority (Critical, High, Medium, Low)
            4. Category (Application, Infrastructure, Network, Security, Database, Performance, Availability)
            5. Subcategory (be specific)
            6. Recommended assignment group
            7. Confidence score (0-100%)
            8. Reasoning for your decisions
            
            Respond in JSON format.
            """
            
            response = await self.openai_client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": "You are an expert incident triage specialist. Analyze incidents systematically and provide accurate triage recommendations."},
                    {"role": "user", "content": triage_prompt}
                ],
                max_tokens=self.max_tokens,
                temperature=0.3
            )
            
            triage_result = json.loads(response.choices[0].message.content)
            
            # Enhance with ML-based similarity analysis
            similarity_analysis = await self._analyze_similar_incidents(incident_data)
            
            return {
                "urgency": triage_result.get("urgency", "3"),
                "impact": triage_result.get("impact", "3"),
                "priority": triage_result.get("priority", "Medium"),
                "category": triage_result.get("category", "General"),
                "subcategory": triage_result.get("subcategory", ""),
                "assignment_group": triage_result.get("assignment_group", ""),
                "confidence": triage_result.get("confidence", 75),
                "reasoning": triage_result.get("reasoning", ""),
                "similar_incidents": similarity_analysis,
                "timestamp": datetime.utcnow().isoformat()
            }
            
        except Exception as e:
            logger.error(f"Error in incident triage: {str(e)}")
            # Fallback to basic triage
            return self._fallback_triage(incident_data)
    
    async def perform_root_cause_analysis(
        self,
        incident_data: Dict[str, Any],
        log_data: List[Dict[str, Any]] = None,
        metric_data: List[Dict[str, Any]] = None,
        historical_data: List[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """AI-powered root cause analysis"""
        try:
            # Prepare analysis context
            analysis_context = self._prepare_rca_context(
                incident_data, log_data, metric_data, historical_data
            )
            
            # Use LLM for root cause analysis
            rca_prompt = f"""
            Perform root cause analysis for this incident:
            
            Incident Data:
            {json.dumps(incident_data, indent=2)}
            
            Log Data (recent entries):
            {json.dumps(log_data[:10] if log_data else [], indent=2)}
            
            Metric Data:
            {json.dumps(metric_data[:5] if metric_data else [], indent=2)}
            
            Historical Similar Incidents:
            {json.dumps(historical_data[:3] if historical_data else [], indent=2)}
            
            Please provide:
            1. Probable root cause (be specific)
            2. Supporting evidence (list key evidence)
            3. Confidence level (0-100%)
            4. Timeline of events leading to the incident
            5. Contributing factors
            6. Analysis method used
            
            Respond in JSON format.
            """
            
            response = await self.openai_client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": "You are an expert root cause analyst. Analyze incidents systematically using evidence-based reasoning."},
                    {"role": "user", "content": rca_prompt}
                ],
                max_tokens=self.max_tokens,
                temperature=0.2
            )
            
            rca_result = json.loads(response.choices[0].message.content)
            
            # Enhance with pattern analysis
            pattern_analysis = await self._analyze_patterns(log_data, metric_data)
            
            return {
                "root_cause": rca_result.get("root_cause", "Unknown"),
                "evidence": rca_result.get("evidence", []),
                "confidence": rca_result.get("confidence", 70),
                "timeline": rca_result.get("timeline", []),
                "contributing_factors": rca_result.get("contributing_factors", []),
                "analysis_method": rca_result.get("analysis_method", "AI Analysis"),
                "pattern_analysis": pattern_analysis,
                "timestamp": datetime.utcnow().isoformat()
            }
            
        except Exception as e:
            logger.error(f"Error in root cause analysis: {str(e)}")
            return self._fallback_rca(incident_data)
    
    async def generate_fix_suggestions(
        self,
        root_cause: str,
        affected_systems: List[str],
        incident_type: str = None,
        severity: str = None,
        historical_fixes: List[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """AI-powered fix suggestion generation with institutional knowledge"""
        try:
            # Get institutional knowledge from feedback service
            institutional_knowledge = {}
            if self.feedback_service:
                try:
                    institutional_knowledge = await self.feedback_service.get_institutional_knowledge(
                        incident_type=incident_type,
                        root_cause=root_cause,
                        limit=5
                    )
                except Exception as e:
                    logger.warning(f"Could not retrieve institutional knowledge: {str(e)}")
            
            # Prepare fix context
            fix_context = self._prepare_fix_context(
                root_cause, affected_systems, incident_type, severity, historical_fixes
            )
            
            # Build enhanced prompt with institutional knowledge
            knowledge_context = ""
            if institutional_knowledge.get("successful_fixes"):
                knowledge_context += "\nInstitutional Knowledge - Proven Successful Fixes:\n"
                for fix in institutional_knowledge["successful_fixes"][:3]:
                    knowledge_context += f"- {fix.get('fix')} (Effectiveness: {fix.get('effectiveness', 0):.0%})\n"
            
            if institutional_knowledge.get("warnings"):
                knowledge_context += "\nWarnings - Previously Failed Approaches:\n"
                for warning in institutional_knowledge["warnings"]:
                    knowledge_context += f"- {warning}\n"
            
            # Use LLM for fix suggestions
            fix_prompt = f"""
            Generate fix suggestions for this incident:
            
            Root Cause: {root_cause}
            Affected Systems: {', '.join(affected_systems)}
            Incident Type: {incident_type or 'Unknown'}
            Severity: {severity or 'Medium'}
            
            Historical Fixes:
            {json.dumps(historical_fixes[:5] if historical_fixes else [], indent=2)}
            
            {knowledge_context}
            
            Please provide:
            1. Immediate fixes (urgent actions) - prioritize proven successful fixes
            2. Long-term solutions
            3. Preventive measures
            4. Implementation steps for each suggestion
            5. Risk assessment for each suggestion
            6. Automation possibilities
            7. Success probability (0-100%) - consider institutional knowledge
            
            Respond in JSON format.
            """
            
            response = await self.openai_client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": "You are an expert system administrator. Provide practical, actionable fix suggestions based on root cause analysis."},
                    {"role": "user", "content": fix_prompt}
                ],
                max_tokens=self.max_tokens,
                temperature=0.3
            )
            
            fix_result = json.loads(response.choices[0].message.content)
            
            # Enhance with historical fix matching
            historical_match = await self._match_historical_fixes(root_cause, affected_systems)
            
            return {
                "immediate_fixes": fix_result.get("immediate_fixes", []),
                "long_term_solutions": fix_result.get("long_term_solutions", []),
                "preventive_measures": fix_result.get("preventive_measures", []),
                "implementation_steps": fix_result.get("implementation_steps", []),
                "risk_assessment": fix_result.get("risk_assessment", "Medium"),
                "automation_possible": fix_result.get("automation_possible", False),
                "success_probability": fix_result.get("success_probability", 75),
                "historical_match": historical_match,
                "institutional_knowledge": institutional_knowledge,
                "knowledge_enhanced": bool(institutional_knowledge.get("successful_fixes")),
                "timestamp": datetime.utcnow().isoformat()
            }
            
        except Exception as e:
            logger.error(f"Error generating fix suggestions: {str(e)}")
            return self._fallback_fixes(root_cause, affected_systems)
    
    def _prepare_triage_context(self, incident_data: Dict[str, Any], context_data: Dict[str, Any]) -> str:
        """Prepare context for triage analysis"""
        context_parts = []
        
        # Extract key information
        title = incident_data.get('title', '')
        description = incident_data.get('description', '')
        source_system = incident_data.get('source_system', '')
        
        context_parts.append(f"Title: {title}")
        context_parts.append(f"Description: {description}")
        context_parts.append(f"Source System: {source_system}")
        
        if context_data:
            context_parts.append(f"Additional Context: {json.dumps(context_data)}")
        
        return "\n".join(context_parts)
    
    def _prepare_rca_context(
        self,
        incident_data: Dict[str, Any],
        log_data: List[Dict[str, Any]],
        metric_data: List[Dict[str, Any]],
        historical_data: List[Dict[str, Any]]
    ) -> str:
        """Prepare context for root cause analysis"""
        context_parts = []
        
        # Incident information
        context_parts.append(f"Incident: {incident_data.get('title', '')}")
        context_parts.append(f"Description: {incident_data.get('description', '')}")
        
        # Log analysis
        if log_data:
            error_logs = [log for log in log_data if 'error' in log.get('_raw', '').lower()]
            context_parts.append(f"Error Logs Found: {len(error_logs)}")
            if error_logs:
                context_parts.append(f"Sample Error: {error_logs[0].get('_raw', '')[:200]}...")
        
        # Metric analysis
        if metric_data:
            context_parts.append(f"Metrics Available: {len(metric_data)}")
        
        # Historical context
        if historical_data:
            context_parts.append(f"Similar Historical Incidents: {len(historical_data)}")
        
        return "\n".join(context_parts)
    
    def _prepare_fix_context(
        self,
        root_cause: str,
        affected_systems: List[str],
        incident_type: str,
        severity: str,
        historical_fixes: List[Dict[str, Any]]
    ) -> str:
        """Prepare context for fix suggestions"""
        context_parts = []
        
        context_parts.append(f"Root Cause: {root_cause}")
        context_parts.append(f"Affected Systems: {', '.join(affected_systems)}")
        context_parts.append(f"Incident Type: {incident_type}")
        context_parts.append(f"Severity: {severity}")
        
        if historical_fixes:
            context_parts.append(f"Historical Fixes Available: {len(historical_fixes)}")
        
        return "\n".join(context_parts)
    
    async def _analyze_similar_incidents(self, incident_data: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Find similar historical incidents using ML"""
        try:
            if not self.historical_incidents:
                return []
            
            # Prepare text for similarity analysis
            incident_text = f"{incident_data.get('title', '')} {incident_data.get('description', '')}"
            
            # Vectorize historical incidents
            historical_texts = [
                f"{inc.get('title', '')} {inc.get('description', '')}"
                for inc in self.historical_incidents
            ]
            
            if not historical_texts:
                return []
            
            # Fit vectorizer and transform
            all_texts = historical_texts + [incident_text]
            vectors = self.vectorizer.fit_transform(all_texts)
            
            # Calculate similarities
            incident_vector = vectors[-1]
            historical_vectors = vectors[:-1]
            
            similarities = cosine_similarity(incident_vector, historical_vectors)[0]
            
            # Get top similar incidents
            similar_indices = np.argsort(similarities)[::-1][:5]
            similar_incidents = []
            
            for idx in similar_indices:
                if similarities[idx] > 0.3:  # Threshold for similarity
                    similar_incidents.append({
                        "incident": self.historical_incidents[idx],
                        "similarity_score": float(similarities[idx])
                    })
            
            return similar_incidents
            
        except Exception as e:
            logger.error(f"Error analyzing similar incidents: {str(e)}")
            return []
    
    async def _analyze_patterns(
        self,
        log_data: List[Dict[str, Any]],
        metric_data: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """Analyze patterns in logs and metrics"""
        try:
            patterns = {
                "error_patterns": [],
                "performance_patterns": [],
                "timing_patterns": []
            }
            
            # Analyze log patterns
            if log_data:
                error_messages = [log.get('_raw', '') for log in log_data if 'error' in log.get('_raw', '').lower()]
                
                # Extract common error patterns
                error_patterns = {}
                for error in error_messages:
                    # Simple pattern extraction
                    if 'timeout' in error.lower():
                        error_patterns['timeout'] = error_patterns.get('timeout', 0) + 1
                    if 'connection' in error.lower():
                        error_patterns['connection'] = error_patterns.get('connection', 0) + 1
                    if 'memory' in error.lower():
                        error_patterns['memory'] = error_patterns.get('memory', 0) + 1
                
                patterns["error_patterns"] = error_patterns
            
            # Analyze metric patterns
            if metric_data:
                # Simple metric analysis
                patterns["performance_patterns"] = {
                    "metrics_analyzed": len(metric_data),
                    "anomalies_detected": len([m for m in metric_data if m.get('value', 0) > 1000])
                }
            
            return patterns
            
        except Exception as e:
            logger.error(f"Error analyzing patterns: {str(e)}")
            return {}
    
    async def _match_historical_fixes(
        self,
        root_cause: str,
        affected_systems: List[str]
    ) -> List[Dict[str, Any]]:
        """Match with historical fixes"""
        try:
            if not self.historical_fixes:
                return []
            
            # Simple keyword matching for now
            matched_fixes = []
            root_cause_lower = root_cause.lower()
            
            for fix in self.historical_fixes:
                fix_description = fix.get('description', '').lower()
                if any(keyword in fix_description for keyword in root_cause_lower.split()):
                    matched_fixes.append(fix)
            
            return matched_fixes[:3]  # Return top 3 matches
            
        except Exception as e:
            logger.error(f"Error matching historical fixes: {str(e)}")
            return []
    
    def _fallback_triage(self, incident_data: Dict[str, Any]) -> Dict[str, Any]:
        """Fallback triage when AI fails"""
        return {
            "urgency": "3",
            "impact": "3",
            "priority": "Medium",
            "category": "General",
            "subcategory": "",
            "assignment_group": "",
            "confidence": 50,
            "reasoning": "Fallback triage - AI analysis failed",
            "similar_incidents": [],
            "timestamp": datetime.utcnow().isoformat()
        }
    
    def _fallback_rca(self, incident_data: Dict[str, Any]) -> Dict[str, Any]:
        """Fallback RCA when AI fails"""
        return {
            "root_cause": "Unable to determine root cause - AI analysis failed",
            "evidence": [],
            "confidence": 30,
            "timeline": [],
            "contributing_factors": [],
            "analysis_method": "Fallback Analysis",
            "pattern_analysis": {},
            "timestamp": datetime.utcnow().isoformat()
        }
    
    def _fallback_fixes(self, root_cause: str, affected_systems: List[str]) -> Dict[str, Any]:
        """Fallback fixes when AI fails"""
        return {
            "immediate_fixes": ["Check system logs", "Verify system status"],
            "long_term_solutions": ["Implement monitoring", "Review system configuration"],
            "preventive_measures": ["Regular maintenance", "Capacity planning"],
            "implementation_steps": ["Manual investigation required"],
            "risk_assessment": "High",
            "automation_possible": False,
            "success_probability": 50,
            "historical_match": [],
            "timestamp": datetime.utcnow().isoformat()
        }
