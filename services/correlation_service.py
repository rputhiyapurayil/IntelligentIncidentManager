# Correlation Service for Incident Analysis

import asyncio
import logging
from typing import Dict, List, Any, Optional
from datetime import datetime, timedelta
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from config import settings

logger = logging.getLogger(__name__)


class CorrelationService:
    """Service for finding correlations between incidents"""
    
    def __init__(self):
        self.vectorizer = TfidfVectorizer(
            max_features=1000,
            stop_words='english',
            ngram_range=(1, 2)
        )
    
    async def find_correlations(
        self,
        incident_id: int,
        time_window_hours: int = 24,
        similarity_threshold: float = 0.7
    ) -> List[Dict[str, Any]]:
        """Find correlated incidents"""
        try:
            # This would typically query a database
            # For now, return empty correlations
            logger.info(f"Finding correlations for incident {incident_id}")
            
            # Placeholder implementation
            correlations = []
            
            return correlations
            
        except Exception as e:
            logger.error(f"Error finding correlations: {str(e)}")
            return []
    
    async def analyze_patterns(self, incidents: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Analyze patterns across incidents"""
        try:
            if not incidents:
                return {}
            
            # Extract text features
            incident_texts = [
                f"{inc.get('title', '')} {inc.get('description', '')}"
                for inc in incidents
            ]
            
            # Vectorize and find similarities
            vectors = self.vectorizer.fit_transform(incident_texts)
            similarity_matrix = cosine_similarity(vectors)
            
            # Find clusters
            clusters = self._find_clusters(similarity_matrix, threshold=0.5)
            
            # Analyze temporal patterns
            temporal_patterns = self._analyze_temporal_patterns(incidents)
            
            return {
                "clusters": clusters,
                "temporal_patterns": temporal_patterns,
                "similarity_matrix": similarity_matrix.tolist(),
                "analysis_timestamp": datetime.utcnow().isoformat()
            }
            
        except Exception as e:
            logger.error(f"Error analyzing patterns: {str(e)}")
            return {}
    
    def _find_clusters(self, similarity_matrix: np.ndarray, threshold: float = 0.5) -> List[List[int]]:
        """Find clusters of similar incidents"""
        clusters = []
        visited = set()
        
        for i in range(len(similarity_matrix)):
            if i in visited:
                continue
            
            cluster = [i]
            visited.add(i)
            
            for j in range(i + 1, len(similarity_matrix)):
                if j not in visited and similarity_matrix[i][j] > threshold:
                    cluster.append(j)
                    visited.add(j)
            
            if len(cluster) > 1:
                clusters.append(cluster)
        
        return clusters
    
    def _analyze_temporal_patterns(self, incidents: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Analyze temporal patterns in incidents"""
        try:
            if not incidents:
                return {}
            
            # Extract timestamps
            timestamps = []
            for incident in incidents:
                created_at = incident.get('created_at')
                if isinstance(created_at, str):
                    timestamps.append(datetime.fromisoformat(created_at))
                elif isinstance(created_at, datetime):
                    timestamps.append(created_at)
            
            if not timestamps:
                return {}
            
            # Sort timestamps
            timestamps.sort()
            
            # Calculate intervals
            intervals = []
            for i in range(1, len(timestamps)):
                interval = (timestamps[i] - timestamps[i-1]).total_seconds() / 60  # minutes
                intervals.append(interval)
            
            # Analyze patterns
            patterns = {
                "total_incidents": len(incidents),
                "time_span_hours": (timestamps[-1] - timestamps[0]).total_seconds() / 3600,
                "average_interval_minutes": np.mean(intervals) if intervals else 0,
                "median_interval_minutes": np.median(intervals) if intervals else 0,
                "burst_detected": self._detect_bursts(intervals),
                "peak_hours": self._find_peak_hours(timestamps)
            }
            
            return patterns
            
        except Exception as e:
            logger.error(f"Error analyzing temporal patterns: {str(e)}")
            return {}
    
    def _detect_bursts(self, intervals: List[float], threshold: float = 5.0) -> bool:
        """Detect if there are bursts of incidents"""
        if not intervals:
            return False
        
        # Count intervals shorter than threshold
        short_intervals = [i for i in intervals if i < threshold]
        burst_ratio = len(short_intervals) / len(intervals)
        
        return burst_ratio > 0.3  # More than 30% are short intervals
    
    def _find_peak_hours(self, timestamps: List[datetime]) -> List[int]:
        """Find peak hours for incidents"""
        hour_counts = {}
        
        for timestamp in timestamps:
            hour = timestamp.hour
            hour_counts[hour] = hour_counts.get(hour, 0) + 1
        
        # Find hours with above-average counts
        if not hour_counts:
            return []
        
        avg_count = sum(hour_counts.values()) / len(hour_counts)
        peak_hours = [hour for hour, count in hour_counts.items() if count > avg_count]
        
        return sorted(peak_hours)
