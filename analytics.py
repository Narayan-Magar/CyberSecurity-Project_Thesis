"""
Audit Analytics Module

Provides comprehensive analytics, reporting, and metrics for audit logs.
"""

import json
import logging
import sqlite3
from datetime import datetime, timedelta
from typing import Dict, List, Optional
import statistics

logger = logging.getLogger(__name__)

class AuditAnalytics:
    """Advanced audit analytics and reporting system"""
    
    def __init__(self, db_path: str):
        self.db_path = db_path
    
    def get_audit_analytics(self, time_range: str = '7d') -> dict:
        """Get comprehensive audit analytics for specified time range"""
        try:
            conn = sqlite3.connect(self.db_path, timeout=30.0)
            cursor = conn.cursor()
            
            # Calculate time range
            if time_range == '1d':
                start_time = datetime.now() - timedelta(days=1)
            elif time_range == '7d':
                start_time = datetime.now() - timedelta(days=7)
            elif time_range == '30d':
                start_time = datetime.now() - timedelta(days=30)
            else:
                start_time = datetime.now() - timedelta(days=7)
            
            # Get action counts
            cursor.execute('''
                SELECT action, COUNT(*) as count
                FROM audit_logs_advanced
                WHERE timestamp >= ?
                GROUP BY action
                ORDER BY count DESC
            ''', (start_time.isoformat(),))
            action_counts = dict(cursor.fetchall())
            
            # Get risk score distribution
            cursor.execute('''
                SELECT 
                    CASE 
                        WHEN risk_score >= 80 THEN 'CRITICAL'
                        WHEN risk_score >= 60 THEN 'HIGH'
                        WHEN risk_score >= 40 THEN 'MEDIUM'
                        ELSE 'LOW'
                    END as risk_level,
                    COUNT(*) as count
                FROM audit_logs_advanced
                WHERE timestamp >= ?
                GROUP BY risk_level
            ''', (start_time.isoformat(),))
            risk_distribution = dict(cursor.fetchall())
            
            # Get user activity
            cursor.execute('''
                SELECT performed_by, COUNT(*) as count
                FROM audit_logs_advanced
                WHERE timestamp >= ?
                GROUP BY performed_by
                ORDER BY count DESC
                LIMIT 10
            ''', (start_time.isoformat(),))
            top_users = dict(cursor.fetchall())
            
            # Get failure rates
            cursor.execute('''
                SELECT 
                    SUM(CASE WHEN success = 1 THEN 1 ELSE 0 END) as successful,
                    SUM(CASE WHEN success = 0 THEN 1 ELSE 0 END) as failed
                FROM audit_logs_advanced
                WHERE timestamp >= ?
            ''', (start_time.isoformat(),))
            success_stats = cursor.fetchone()
            
            conn.close()
            
            # Calculate metrics
            total_actions = sum(action_counts.values())
            success_rate = (success_stats[0] / total_actions * 100) if total_actions > 0 else 0
            
            return {
                'time_range': time_range,
                'total_actions': total_actions,
                'success_rate': round(success_rate, 2),
                'action_counts': action_counts,
                'risk_distribution': risk_distribution,
                'top_users': top_users,
                'generated_at': datetime.now().isoformat()
            }
            
        except Exception as e:
            logger.error(f"Get audit analytics error: {e}")
            return {}
    
    def get_security_metrics(self, time_range: str = '7d') -> dict:
        """Get security-specific metrics"""
        try:
            conn = sqlite3.connect(self.db_path, timeout=30.0)
            cursor = conn.cursor()
            
            # Calculate time range
            if time_range == '1d':
                start_time = datetime.now() - timedelta(days=1)
            elif time_range == '7d':
                start_time = datetime.now() - timedelta(days=7)
            elif time_range == '30d':
                start_time = datetime.now() - timedelta(days=30)
            else:
                start_time = datetime.now() - timedelta(days=7)
            
            # Get threat alerts
            cursor.execute('''
                SELECT severity, COUNT(*) as count
                FROM threat_alerts
                WHERE detected_at >= ?
                GROUP BY severity
            ''', (start_time.isoformat(),))
            threat_alerts = dict(cursor.fetchall())
            
            # Get failed login attempts
            cursor.execute('''
                SELECT COUNT(*) FROM audit_logs_advanced
                WHERE action = 'USER_LOGIN_FAILED' AND timestamp >= ?
            ''', (start_time.isoformat(),))
            failed_logins = cursor.fetchone()[0]
            
            # Get high-risk actions
            cursor.execute('''
                SELECT COUNT(*) FROM audit_logs_advanced
                WHERE risk_score >= 60 AND timestamp >= ?
            ''', (start_time.isoformat(),))
            high_risk_actions = cursor.fetchone()[0]
            
            conn.close()
            
            return {
                'threat_alerts': threat_alerts,
                'failed_logins': failed_logins,
                'high_risk_actions': high_risk_actions,
                'generated_at': datetime.now().isoformat()
            }
            
        except Exception as e:
            logger.error(f"Get security metrics error: {e}")
            return {} 