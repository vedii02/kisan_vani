"""
Call health monitoring and metrics
"""
import logging
from datetime import datetime, timedelta
from typing import Dict, List
from sqlalchemy.orm import Session
from app.models import CallHistory, Farmer

logger = logging.getLogger(__name__)

class CallHealthMonitor:
    """Monitor call health and detect anomalies"""
    
    def __init__(self):
        self.anomaly_thresholds = {
            'max_duration': 1800,  # 30 minutes
            'min_duration': 10,     # 10 seconds
            'max_repeats': 10,       # Maximum repetitions per question
            'max_total_attempts': 20  # Maximum total attempts per call
        }
    
    def check_call_health(self, call: CallHistory, farmer: Farmer) -> Dict[str, any]:
        """
        Check health of an ongoing call
        
        Returns:
            dict: Health check results with recommendations
        """
        health_status = {
            'healthy': True,
            'warnings': [],
            'recommendations': [],
            'metrics': {}
        }
        
        # Check call duration
        if call.started_at:
            duration = (datetime.utcnow() - call.started_at).total_seconds()
            health_status['metrics']['duration'] = duration
            
            if duration > self.anomaly_thresholds['max_duration']:
                health_status['healthy'] = False
                health_status['warnings'].append(f"Call too long: {duration:.2f}s")
                health_status['recommendations'].append("Consider ending call and offering expert")
            
            elif duration > 1500:  # 25 minutes
                health_status['warnings'].append(f"Long call: {duration:.2f}s")
            
            elif duration < self.anomaly_thresholds['min_duration']:
                health_status['warnings'].append(f"Short call: {duration:.2f}s")
        
        # Check repetition counts
        if hasattr(farmer, 'total_attempts'):
            health_status['metrics']['total_attempts'] = farmer.total_attempts
            
            if farmer.total_attempts > self.anomaly_thresholds['max_total_attempts']:
                health_status['healthy'] = False
                health_status['warnings'].append(f"Too many attempts: {farmer.total_attempts}")
                health_status['recommendations'].append("Move to expert offer")
        
        if hasattr(farmer, 'repeat_count'):
            health_status['metrics']['repeat_count'] = farmer.repeat_count
            
            if farmer.repeat_count > self.anomaly_thresholds['max_repeats']:
                health_status['warnings'].append(f"High repeat count: {farmer.repeat_count}")
        
        # Check conversation state
        health_status['metrics']['conversation_state'] = farmer.conversation_state
        health_status['metrics']['current_question'] = getattr(farmer, 'current_question_id', -1)
        
        return health_status
    
    def get_system_metrics(self, db: Session, hours: int = 24) -> Dict[str, any]:
        """
        Get system-wide metrics for the last N hours
        
        Returns:
            dict: System metrics and statistics
        """
        since = datetime.utcnow() - timedelta(hours=hours)
        
        # Get recent calls
        recent_calls = db.query(CallHistory).filter(
            CallHistory.started_at >= since
        ).all()
        
        metrics = {
            'total_calls': len(recent_calls),
            'completed_calls': 0,
            'failed_calls': 0,
            'avg_duration': 0,
            'max_duration': 0,
            'min_duration': float('inf'),
            'long_calls': 0,  # > 25 minutes
            'short_calls': 0,  # < 10 seconds
            'anomalies': []
        }
        
        durations = []
        
        for call in recent_calls:
            if call.status == 'completed':
                metrics['completed_calls'] += 1
            elif call.status in ['failed', 'busy', 'no-answer']:
                metrics['failed_calls'] += 1
            
            if call.started_at and call.ended_at:
                duration = (call.ended_at - call.started_at).total_seconds()
                durations.append(duration)
                
                if duration > 1500:  # 25 minutes
                    metrics['long_calls'] += 1
                    metrics['anomalies'].append(f"Long call {call.id}: {duration:.2f}s")
                
                if duration < 10:
                    metrics['short_calls'] += 1
                    metrics['anomalies'].append(f"Short call {call.id}: {duration:.2f}s")
        
        if durations:
            metrics['avg_duration'] = sum(durations) / len(durations)
            metrics['max_duration'] = max(durations)
            metrics['min_duration'] = min(durations)
        
        # Calculate success rate
        if metrics['total_calls'] > 0:
            metrics['success_rate'] = (metrics['completed_calls'] / metrics['total_calls']) * 100
        else:
            metrics['success_rate'] = 0
        
        return metrics

# Global monitor instance
health_monitor = CallHealthMonitor()
