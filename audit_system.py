"""
Advanced Audit System Core Module

Provides comprehensive audit logging with real-time monitoring, analytics, 
and threat detection for digital evidence management systems.
"""

import os
import json
import logging
import sqlite3
import hashlib
import uuid
import threading
from datetime import datetime, timedelta
from typing import Dict, Optional, List, Any
from collections import defaultdict
import time

# Configure logging
logger = logging.getLogger(__name__)

class AdvancedAuditSystem:
    """Advanced audit logging system with real-time monitoring, analytics, and threat detection"""
    
    def __init__(self, db_path: str, socketio=None):
        self.db_path = db_path
        self.socketio = socketio
        self.real_time_listeners = set()
        self.audit_cache = []
        self.user_patterns = defaultdict(list)
        self.threat_patterns = {
            'multiple_failed_logins': {'threshold': 5, 'timeframe': 300},  # 5 failures in 5 minutes
            'suspicious_upload_pattern': {'threshold': 10, 'timeframe': 300},  # 10 uploads in 5 minutes
            'unusual_access_pattern': {'threshold': 20, 'timeframe': 600},  # 20 accesses in 10 minutes
            'off_hours_activity': {'start': 22, 'end': 6},  # Activity between 10 PM and 6 AM
            'geographic_anomaly': {'enabled': True}
        }
        
        # Initialize enhanced audit database
        self.init_advanced_audit_tables()
        
        # Start background monitoring thread
        self.monitoring_thread = threading.Thread(target=self._background_monitor, daemon=True)
        self.monitoring_thread.start()
        
        logger.info("Advanced Audit System initialized")
    
    def init_advanced_audit_tables(self):
        """Initialize advanced audit tables"""
        conn = None
        try:
            conn = sqlite3.connect(self.db_path, timeout=30.0)
            cursor = conn.cursor()
            
            # Enhanced audit logs with additional fields
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS audit_logs_advanced (
                    log_id TEXT PRIMARY KEY,
                    action TEXT NOT NULL,
                    performed_by TEXT NOT NULL,
                    timestamp TEXT NOT NULL,
                    details TEXT NOT NULL,
                    evidence_id TEXT,
                    case_id TEXT,
                    user_agent TEXT,
                    ip_address TEXT,
                    session_id TEXT,
                    success BOOLEAN NOT NULL,
                    error_message TEXT,
                    blockchain_tx_hash TEXT,
                    metadata TEXT,
                    risk_score INTEGER DEFAULT 0,
                    threat_level TEXT DEFAULT 'LOW',
                    geographic_location TEXT,
                    device_fingerprint TEXT,
                    correlation_id TEXT,
                    parent_log_id TEXT,
                    compliance_category TEXT,
                    data_classification TEXT,
                    retention_period INTEGER DEFAULT 2557,  -- 7 years in days
                    archived BOOLEAN DEFAULT 0,
                    integrity_hash TEXT,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                    updated_at TEXT DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            # Audit analytics and patterns
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS audit_analytics (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    metric_name TEXT NOT NULL,
                    metric_value REAL NOT NULL,
                    metric_type TEXT NOT NULL,
                    timestamp TEXT NOT NULL,
                    user_id TEXT,
                    action_type TEXT,
                    additional_data TEXT
                )
            ''')
            
            # Threat detection alerts
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS threat_alerts (
                    alert_id TEXT PRIMARY KEY,
                    threat_type TEXT NOT NULL,
                    severity TEXT NOT NULL,
                    description TEXT NOT NULL,
                    user_id TEXT,
                    ip_address TEXT,
                    evidence_logs TEXT,
                    detected_at TEXT NOT NULL,
                    status TEXT DEFAULT 'ACTIVE',
                    resolved_at TEXT,
                    resolved_by TEXT,
                    false_positive BOOLEAN DEFAULT 0,
                    mitigation_actions TEXT
                )
            ''')
            
            # Compliance reports
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS compliance_reports (
                    report_id TEXT PRIMARY KEY,
                    report_type TEXT NOT NULL,
                    report_period_start TEXT NOT NULL,
                    report_period_end TEXT NOT NULL,
                    generated_by TEXT NOT NULL,
                    generated_at TEXT NOT NULL,
                    report_data TEXT NOT NULL,
                    report_format TEXT NOT NULL,
                    file_path TEXT,
                    status TEXT DEFAULT 'GENERATED'
                )
            ''')
            
            # Create indexes for performance
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_audit_advanced_timestamp ON audit_logs_advanced(timestamp)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_audit_advanced_action ON audit_logs_advanced(action)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_audit_advanced_user ON audit_logs_advanced(performed_by)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_audit_advanced_ip ON audit_logs_advanced(ip_address)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_threat_alerts_user ON threat_alerts(user_id)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_threat_alerts_detected ON threat_alerts(detected_at)')
            
            conn.commit()
            logger.info("Advanced audit tables initialized successfully")
            
        except Exception as e:
            logger.error(f"Advanced audit table initialization error: {e}")
            raise
        finally:
            if conn:
                conn.close()
    
    def create_advanced_audit_log(self, action: str, details: str, **kwargs):
        """Create enhanced audit log entry with threat detection and analytics"""
        conn = None
        try:
            conn = sqlite3.connect(self.db_path, timeout=30.0)
            cursor = conn.cursor()
            
            # Basic log entry
            performed_by = kwargs.get('performed_by', 'system')
            
            log_id = str(uuid.uuid4())
            correlation_id = kwargs.get('correlation_id', str(uuid.uuid4()))
            
            # Calculate risk score and threat level
            risk_score = self._calculate_risk_score(action, performed_by, kwargs)
            threat_level = self._determine_threat_level(risk_score)
            
            # Generate integrity hash
            integrity_data = f"{log_id}{action}{performed_by}{datetime.now().isoformat()}{details}"
            integrity_hash = hashlib.sha256(integrity_data.encode()).hexdigest()
            
            log_entry = {
                'log_id': log_id,
                'action': action,
                'performed_by': performed_by,
                'timestamp': datetime.now().isoformat(),
                'details': details,
                'evidence_id': kwargs.get('evidence_id'),
                'case_id': kwargs.get('case_id'),
                'user_agent': kwargs.get('user_agent'),
                'ip_address': kwargs.get('ip_address'),
                'session_id': kwargs.get('session_id', str(uuid.uuid4())),
                'success': kwargs.get('success', True),
                'error_message': kwargs.get('error_message'),
                'blockchain_tx_hash': kwargs.get('blockchain_tx_hash'),
                'metadata': json.dumps(kwargs.get('metadata', {})),
                'risk_score': risk_score,
                'threat_level': threat_level,
                'geographic_location': kwargs.get('geographic_location'),
                'device_fingerprint': kwargs.get('device_fingerprint'),
                'correlation_id': correlation_id,
                'parent_log_id': kwargs.get('parent_log_id'),
                'compliance_category': kwargs.get('compliance_category', 'GENERAL'),
                'data_classification': kwargs.get('data_classification', 'INTERNAL'),
                'retention_period': kwargs.get('retention_period', 2557),
                'archived': 0,
                'integrity_hash': integrity_hash,
                'created_at': datetime.now().isoformat(),
                'updated_at': datetime.now().isoformat()
            }
            
            cursor.execute('''
                INSERT INTO audit_logs_advanced (log_id, action, performed_by, timestamp, details, 
                                               evidence_id, case_id, user_agent, ip_address, session_id, 
                                               success, error_message, blockchain_tx_hash, metadata,
                                               risk_score, threat_level, geographic_location, device_fingerprint,
                                               correlation_id, parent_log_id, compliance_category, data_classification,
                                               retention_period, archived, integrity_hash, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', tuple(log_entry.values()))
            
            conn.commit()
            
            # Real-time notification
            self._notify_real_time_listeners(log_entry)
            
            # Threat detection
            self._detect_threats(log_entry)
            
            # Update analytics
            self._update_analytics(log_entry)
            
            logger.info(f"Advanced audit log created: {action} - Risk: {risk_score} - Threat: {threat_level}")
            
        except Exception as e:
            logger.error(f"Advanced audit log creation error: {e}")
        finally:
            if conn:
                conn.close()
    
    def _calculate_risk_score(self, action: str, user_id: str, kwargs: dict) -> int:
        """Calculate risk score based on action and context"""
        risk_score = 0
        
        # Base risk by action type
        high_risk_actions = ['DELETE_EVIDENCE', 'MODIFY_EVIDENCE', 'ADMIN_ACCESS', 'SYSTEM_CONFIGURATION', 'EVIDENCE_DELETED']
        medium_risk_actions = ['EVIDENCE_UPLOAD', 'CASE_CREATION', 'USER_CREATION', 'EVIDENCE_VERIFIED', 'EVIDENCE_UPLOADED']
        
        if action in high_risk_actions:
            risk_score += 50
        elif action in medium_risk_actions:
            risk_score += 25
        else:
            risk_score += 10
        
        # Failed actions increase risk
        if not kwargs.get('success', True):
            risk_score += 30
        
        # Off-hours activity
        current_hour = datetime.now().hour
        if current_hour >= 22 or current_hour <= 6:
            risk_score += 20
        
        # Multiple rapid actions
        if self._check_rapid_actions(user_id, action):
            risk_score += 25
        
        # Unknown IP address
        if kwargs.get('ip_address') and self._is_unknown_ip(kwargs['ip_address'], user_id):
            risk_score += 15
        
        return min(risk_score, 100)
    
    def _determine_threat_level(self, risk_score: int) -> str:
        """Determine threat level based on risk score"""
        if risk_score >= 80:
            return 'CRITICAL'
        elif risk_score >= 60:
            return 'HIGH'
        elif risk_score >= 40:
            return 'MEDIUM'
        else:
            return 'LOW'
    
    def _check_rapid_actions(self, user_id: str, action: str) -> bool:
        """Check if user is performing rapid actions"""
        try:
            conn = sqlite3.connect(self.db_path, timeout=30.0)
            cursor = conn.cursor()
            
            # Check actions in the last 5 minutes
            five_minutes_ago = (datetime.now() - timedelta(minutes=5)).isoformat()
            
            cursor.execute('''
                SELECT COUNT(*) FROM audit_logs_advanced 
                WHERE performed_by = ? AND timestamp >= ? AND action = ?
            ''', (user_id, five_minutes_ago, action))
            
            recent_count = cursor.fetchone()[0]
            conn.close()
            
            # Define thresholds for different actions
            action_thresholds = {
                'EVIDENCE_UPLOADED': 5, 'EVIDENCE_DOWNLOADED': 10, 'EVIDENCE_VIEWED': 20,
                'USER_LOGIN_FAILED': 3, 'CASES_VIEWED': 15, 'CASE_EVIDENCE_VIEWED': 15
            }
            
            threshold = action_thresholds.get(action, 10)
            return recent_count >= threshold
            
        except Exception as e:
            logger.error(f"Check rapid actions error: {e}")
            return False
    
    def _is_unknown_ip(self, ip_address: str, user_id: str) -> bool:
        """Check if IP address is unknown for user"""
        try:
            if not ip_address or ip_address in ['127.0.0.1', 'localhost', '::1']:
                return False
                
            conn = sqlite3.connect(self.db_path, timeout=30.0)
            cursor = conn.cursor()
            
            thirty_days_ago = (datetime.now() - timedelta(days=30)).isoformat()
            
            cursor.execute('''
                SELECT COUNT(*) FROM audit_logs_advanced 
                WHERE performed_by = ? AND ip_address = ? AND timestamp >= ?
            ''', (user_id, ip_address, thirty_days_ago))
            
            ip_usage_count = cursor.fetchone()[0]
            conn.close()
            
            return ip_usage_count == 0
            
        except Exception as e:
            logger.error(f"Check unknown IP error: {e}")
            return False
    
    def _check_failed_login_pattern(self, log_entry: dict):
        """Check for suspicious failed login patterns"""
        try:
            conn = sqlite3.connect(self.db_path, timeout=30.0)
            cursor = conn.cursor()
            
            user_id = log_entry['performed_by']
            fifteen_minutes_ago = (datetime.now() - timedelta(minutes=15)).isoformat()
            
            cursor.execute('''
                SELECT COUNT(*) FROM audit_logs_advanced 
                WHERE performed_by = ? AND action = 'USER_LOGIN_FAILED' AND timestamp >= ?
            ''', (user_id, fifteen_minutes_ago))
            
            failed_count = cursor.fetchone()[0]
            conn.close()
            
            if failed_count >= 5:
                self._create_threat_alert('BRUTE_FORCE_ATTACK', 'HIGH', 
                    f'Multiple failed logins: {failed_count} attempts', user_id, 
                    log_entry.get('ip_address'), [log_entry['log_id']])
            
        except Exception as e:
            logger.error(f"Check failed login pattern error: {e}")
    
    def _check_upload_pattern(self, log_entry: dict):
        """Check for suspicious upload patterns"""
        try:
            conn = sqlite3.connect(self.db_path, timeout=30.0)
            cursor = conn.cursor()
            
            user_id = log_entry['performed_by']
            ten_minutes_ago = (datetime.now() - timedelta(minutes=10)).isoformat()
            
            cursor.execute('''
                SELECT COUNT(*) FROM audit_logs_advanced 
                WHERE performed_by = ? AND action = 'EVIDENCE_UPLOADED' AND timestamp >= ?
            ''', (user_id, ten_minutes_ago))
            
            upload_count = cursor.fetchone()[0]
            conn.close()
            
            if upload_count >= 5:
                self._create_threat_alert('SUSPICIOUS_UPLOAD_VOLUME', 'MEDIUM',
                    f'High upload activity: {upload_count} uploads', user_id,
                    log_entry.get('ip_address'), [log_entry['log_id']])
            
        except Exception as e:
            logger.error(f"Check upload pattern error: {e}")
    
    def _check_access_pattern(self, log_entry: dict):
        """Check for unusual access patterns"""
        try:
            conn = sqlite3.connect(self.db_path, timeout=30.0)
            cursor = conn.cursor()
            
            user_id = log_entry['performed_by']
            one_hour_ago = (datetime.now() - timedelta(hours=1)).isoformat()
            
            cursor.execute('''
                SELECT COUNT(*) FROM audit_logs_advanced 
                WHERE performed_by = ? AND action LIKE '%_VIEWED%' AND timestamp >= ?
            ''', (user_id, one_hour_ago))
            
            access_count = cursor.fetchone()[0]
            conn.close()
            
            if access_count >= 50:
                self._create_threat_alert('EXCESSIVE_ACCESS_ACTIVITY', 'MEDIUM',
                    f'Excessive access: {access_count} actions', user_id,
                    log_entry.get('ip_address'), [log_entry['log_id']])
            
        except Exception as e:
            logger.error(f"Check access pattern error: {e}")
    
    def _create_threat_alert(self, threat_type: str, severity: str, description: str, 
                           user_id: str, ip_address: str, evidence_logs: list):
        """Create a threat alert in the database"""
        try:
            conn = sqlite3.connect(self.db_path, timeout=30.0)
            cursor = conn.cursor()
            
            alert_id = str(uuid.uuid4())
            cursor.execute('''
                INSERT INTO threat_alerts 
                (alert_id, threat_type, severity, description, user_id, ip_address, 
                 evidence_logs, detected_at, status)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'ACTIVE')
            ''', (alert_id, threat_type, severity, description, user_id, ip_address,
                  json.dumps(evidence_logs), datetime.now().isoformat()))
            
            conn.commit()
            conn.close()
            
            if self.socketio:
                self.socketio.emit('threat_alert', {
                    'alert_id': alert_id,
                    'threat_type': threat_type,
                    'severity': severity,
                    'description': description,
                    'detected_at': datetime.now().isoformat()
                }, room='audit_monitoring')
            
            logger.warning(f"🚨 THREAT ALERT: {threat_type} - {severity} - {description}")
            
        except Exception as e:
            logger.error(f"Create threat alert error: {e}")
    
    def _notify_real_time_listeners(self, log_entry: dict):
        """Notify real-time listeners of new audit log"""
        try:
            if self.socketio:
                self.socketio.emit('audit_log_created', {
                    'log_id': log_entry['log_id'],
                    'action': log_entry['action'],
                    'performed_by': log_entry['performed_by'],
                    'timestamp': log_entry['timestamp'],
                    'details': log_entry['details'],
                    'risk_score': log_entry['risk_score'],
                    'threat_level': log_entry['threat_level'],
                    'success': log_entry['success']
                }, room='audit_monitoring')
        except Exception as e:
            logger.error(f"Real-time notification error: {e}")
    
    def _detect_threats(self, log_entry: dict):
        """Detect threats based on audit log patterns"""
        try:
            # Check for multiple failed login attempts
            if log_entry['action'] == 'USER_LOGIN_FAILED':
                self._check_failed_login_pattern(log_entry)
            
            # Check for suspicious upload patterns
            if log_entry['action'] == 'EVIDENCE_UPLOADED':
                self._check_upload_pattern(log_entry)
            
            # Check for unusual access patterns
            if 'ACCESS' in log_entry['action'] or '_VIEWED' in log_entry['action']:
                self._check_access_pattern(log_entry)
            
        except Exception as e:
            logger.error(f"Threat detection error: {e}")
    
    def _update_analytics(self, log_entry: dict):
        """Update audit analytics and metrics"""
        try:
            conn = sqlite3.connect(self.db_path, timeout=30.0)
            cursor = conn.cursor()
            
            # Update various metrics
            metrics = [
                {
                    'metric_name': 'daily_actions',
                    'metric_value': 1,
                    'metric_type': 'counter',
                    'timestamp': datetime.now().isoformat(),
                    'user_id': log_entry['performed_by'],
                    'action_type': log_entry['action']
                },
                {
                    'metric_name': 'risk_score_avg',
                    'metric_value': log_entry['risk_score'],
                    'metric_type': 'gauge',
                    'timestamp': datetime.now().isoformat(),
                    'user_id': log_entry['performed_by'],
                    'action_type': log_entry['action']
                }
            ]
            
            for metric in metrics:
                cursor.execute('''
                    INSERT INTO audit_analytics (metric_name, metric_value, metric_type, timestamp, user_id, action_type)
                    VALUES (?, ?, ?, ?, ?, ?)
                ''', (metric['metric_name'], metric['metric_value'], metric['metric_type'], 
                      metric['timestamp'], metric['user_id'], metric['action_type']))
            
            conn.commit()
            conn.close()
            
        except Exception as e:
            logger.error(f"Analytics update error: {e}")
    
    def _background_monitor(self):
        """Background monitoring thread for system health and cleanup"""
        while True:
            try:
                time.sleep(300)  # Run every 5 minutes
                
                # Periodic threat detection
                self._periodic_threat_detection()
                
                # Cleanup old logs
                self._cleanup_old_logs()
                
                # Update analytics summaries
                self._update_analytics_summaries()
                
            except Exception as e:
                logger.error(f"Background monitor error: {e}")
    
    def _periodic_threat_detection(self):
        """Run periodic threat detection checks"""
        # Implementation for periodic checks
        pass
    
    def _cleanup_old_logs(self):
        """Clean up old audit logs based on retention policy"""
        # Implementation for log cleanup
        pass
    
    def _update_analytics_summaries(self):
        """Update analytics summary tables"""
        # Implementation for analytics updates
        pass
    
    # Additional methods for analytics, reporting, etc. would go here
    def get_recent_logs(self, limit: int = 10) -> List[dict]:
        """Get recent audit logs"""
        try:
            conn = sqlite3.connect(self.db_path, timeout=30.0)
            cursor = conn.cursor()
            
            cursor.execute('''
                SELECT * FROM audit_logs_advanced 
                ORDER BY timestamp DESC 
                LIMIT ?
            ''', (limit,))
            
            rows = cursor.fetchall()
            columns = [description[0] for description in cursor.description]
            conn.close()
            
            return [dict(zip(columns, row)) for row in rows]
            
        except Exception as e:
            logger.error(f"Get recent logs error: {e}")
            return [] 