"""
Threat Detection Module

Advanced threat detection algorithms for identifying suspicious patterns
in audit logs and user behavior.
"""

import json
import logging
import sqlite3
import uuid
from datetime import datetime, timedelta
from typing import Dict, List, Optional

logger = logging.getLogger(__name__)

class ThreatDetector:
    """Advanced threat detection system"""
    
    def __init__(self, db_path: str, socketio=None):
        self.db_path = db_path
        self.socketio = socketio
        
    def check_rapid_actions(self, user_id: str, action: str) -> bool:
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
            
            # Check total actions in the last 5 minutes
            cursor.execute('''
                SELECT COUNT(*) FROM audit_logs_advanced 
                WHERE performed_by = ? AND timestamp >= ?
            ''', (user_id, five_minutes_ago))
            
            total_recent_count = cursor.fetchone()[0]
            conn.close()
            
            # Define thresholds for different actions
            action_thresholds = {
                'EVIDENCE_UPLOADED': 5,      # 5 uploads in 5 minutes
                'EVIDENCE_DOWNLOADED': 10,   # 10 downloads in 5 minutes
                'EVIDENCE_VIEWED': 20,       # 20 views in 5 minutes
                'USER_LOGIN_FAILED': 3,      # 3 failed logins in 5 minutes
                'CASES_VIEWED': 15,          # 15 case views in 5 minutes
                'CASE_EVIDENCE_VIEWED': 15   # 15 case evidence views in 5 minutes
            }
            
            # Check specific action threshold
            threshold = action_thresholds.get(action, 10)  # Default: 10 actions
            if recent_count >= threshold:
                return True
                
            # Check total activity threshold (30 actions in 5 minutes is suspicious)
            if total_recent_count >= 30:
                return True
                
            return False
            
        except Exception as e:
            logger.error(f"Check rapid actions error: {e}")
            return False
    
    def is_unknown_ip(self, ip_address: str, user_id: str) -> bool:
        """Check if IP address is unknown for user"""
        try:
            if not ip_address or ip_address in ['127.0.0.1', 'localhost', '::1']:
                return False  # Local addresses are always trusted
                
            conn = sqlite3.connect(self.db_path, timeout=30.0)
            cursor = conn.cursor()
            
            # Check if this IP has been used by this user in the last 30 days
            thirty_days_ago = (datetime.now() - timedelta(days=30)).isoformat()
            
            cursor.execute('''
                SELECT COUNT(*) FROM audit_logs_advanced 
                WHERE performed_by = ? AND ip_address = ? AND timestamp >= ?
            ''', (user_id, ip_address, thirty_days_ago))
            
            ip_usage_count = cursor.fetchone()[0]
            
            # If this IP has been used by this user recently, it's not unknown
            if ip_usage_count > 0:
                conn.close()
                return False
            
            # Check if this IP has been used by this user ever (with lower threshold)
            cursor.execute('''
                SELECT COUNT(*) FROM audit_logs_advanced 
                WHERE performed_by = ? AND ip_address = ?
                LIMIT 1
            ''', (user_id, ip_address))
            
            historical_usage = cursor.fetchone()[0]
            
            # Check if this IP is being used by multiple users (potential proxy/VPN)
            cursor.execute('''
                SELECT COUNT(DISTINCT performed_by) FROM audit_logs_advanced 
                WHERE ip_address = ? AND timestamp >= ?
            ''', (ip_address, thirty_days_ago))
            
            users_from_ip = cursor.fetchone()[0]
            conn.close()
            
            # IP is suspicious if:
            # 1. Never used by this user before
            # 2. OR used by many different users (5+ users indicates proxy/VPN)
            if historical_usage == 0:
                return True
                
            if users_from_ip >= 5:
                return True
                
            return False
            
        except Exception as e:
            logger.error(f"Check unknown IP error: {e}")
            return False
    
    def check_failed_login_pattern(self, log_entry: dict) -> bool:
        """Check for suspicious failed login patterns"""
        try:
            conn = sqlite3.connect(self.db_path, timeout=30.0)
            cursor = conn.cursor()
            
            user_id = log_entry['performed_by']
            ip_address = log_entry.get('ip_address')
            
            # Check failed logins in the last 15 minutes
            fifteen_minutes_ago = (datetime.now() - timedelta(minutes=15)).isoformat()
            
            # Count failed logins from this user
            cursor.execute('''
                SELECT COUNT(*) FROM audit_logs_advanced 
                WHERE performed_by = ? AND action = 'USER_LOGIN_FAILED' AND timestamp >= ?
            ''', (user_id, fifteen_minutes_ago))
            
            user_failed_count = cursor.fetchone()[0]
            
            # Count failed logins from this IP
            if ip_address:
                cursor.execute('''
                    SELECT COUNT(*) FROM audit_logs_advanced 
                    WHERE ip_address = ? AND action = 'USER_LOGIN_FAILED' AND timestamp >= ?
                ''', (ip_address, fifteen_minutes_ago))
                
                ip_failed_count = cursor.fetchone()[0]
            else:
                ip_failed_count = 0
            
            # Check for account lockout scenario
            cursor.execute('''
                SELECT COUNT(*) FROM audit_logs_advanced 
                WHERE performed_by = ? AND action = 'USER_LOGIN_FAILED' AND timestamp >= ?
            ''', (user_id, (datetime.now() - timedelta(hours=1)).isoformat()))
            
            hourly_failed_count = cursor.fetchone()[0]
            conn.close()
            
            # Create threat alerts based on patterns
            threat_detected = False
            
            # Pattern 1: Rapid failed logins from same user (brute force)
            if user_failed_count >= 5:
                self.create_threat_alert(
                    'BRUTE_FORCE_ATTACK',
                    'HIGH',
                    f'Rapid failed login attempts detected for user {user_id}: {user_failed_count} attempts in 15 minutes',
                    user_id,
                    ip_address,
                    [log_entry['log_id']]
                )
                threat_detected = True
            
            # Pattern 2: Many failed logins from same IP (distributed attack)
            if ip_failed_count >= 8:
                self.create_threat_alert(
                    'DISTRIBUTED_BRUTE_FORCE',
                    'HIGH',
                    f'Multiple failed login attempts from IP {ip_address}: {ip_failed_count} attempts in 15 minutes',
                    user_id,
                    ip_address,
                    [log_entry['log_id']]
                )
                threat_detected = True
            
            # Pattern 3: Persistent attack over longer period
            if hourly_failed_count >= 10:
                self.create_threat_alert(
                    'PERSISTENT_ATTACK',
                    'CRITICAL',
                    f'Persistent attack detected on user {user_id}: {hourly_failed_count} failed attempts in 1 hour',
                    user_id,
                    ip_address,
                    [log_entry['log_id']]
                )
                threat_detected = True
                
            return threat_detected
            
        except Exception as e:
            logger.error(f"Check failed login pattern error: {e}")
            return False
    
    def check_upload_pattern(self, log_entry: dict) -> bool:
        """Check for suspicious upload patterns"""
        try:
            conn = sqlite3.connect(self.db_path, timeout=30.0)
            cursor = conn.cursor()
            
            user_id = log_entry['performed_by']
            ip_address = log_entry.get('ip_address')
            
            # Check uploads in the last 10 minutes
            ten_minutes_ago = (datetime.now() - timedelta(minutes=10)).isoformat()
            
            cursor.execute('''
                SELECT COUNT(*) FROM audit_logs_advanced 
                WHERE performed_by = ? AND action = 'EVIDENCE_UPLOADED' AND timestamp >= ?
            ''', (user_id, ten_minutes_ago))
            
            recent_uploads = cursor.fetchone()[0]
            
            # Check upload file sizes from metadata
            cursor.execute('''
                SELECT metadata FROM audit_logs_advanced 
                WHERE performed_by = ? AND action = 'EVIDENCE_UPLOADED' AND timestamp >= ?
            ''', (user_id, ten_minutes_ago))
            
            upload_metadata = cursor.fetchall()
            conn.close()
            
            # Analyze upload patterns
            threat_detected = False
            total_size = 0
            
            for metadata_row in upload_metadata:
                try:
                    metadata = json.loads(metadata_row[0]) if metadata_row[0] else {}
                    file_size = metadata.get('file_size', 0)
                    total_size += int(file_size) if file_size else 0
                except:
                    continue
            
            # Pattern 1: Too many uploads in short time
            if recent_uploads >= 5:
                self.create_threat_alert(
                    'SUSPICIOUS_UPLOAD_VOLUME',
                    'MEDIUM',
                    f'High volume upload activity: {recent_uploads} uploads in 10 minutes by user {user_id}',
                    user_id,
                    ip_address,
                    [log_entry['log_id']]
                )
                threat_detected = True
            
            # Pattern 2: Large data exfiltration (>100MB in 10 minutes)
            if total_size > 100 * 1024 * 1024:  # 100MB
                self.create_threat_alert(
                    'DATA_EXFILTRATION',
                    'HIGH',
                    f'Potential data exfiltration: {total_size / (1024*1024):.1f}MB uploaded in 10 minutes by user {user_id}',
                    user_id,
                    ip_address,
                    [log_entry['log_id']]
                )
                threat_detected = True
                
            return threat_detected
            
        except Exception as e:
            logger.error(f"Check upload pattern error: {e}")
            return False

    def check_access_pattern(self, log_entry: dict) -> bool:
        """Check for unusual access patterns"""
        try:
            conn = sqlite3.connect(self.db_path, timeout=30.0)
            cursor = conn.cursor()
            
            user_id = log_entry['performed_by']
            ip_address = log_entry.get('ip_address')
            action = log_entry['action']
            
            # Check access frequency in the last hour
            one_hour_ago = (datetime.now() - timedelta(hours=1)).isoformat()
            
            cursor.execute('''
                SELECT COUNT(*) FROM audit_logs_advanced 
                WHERE performed_by = ? AND action LIKE '%_VIEWED%' AND timestamp >= ?
            ''', (user_id, one_hour_ago))
            
            access_count = cursor.fetchone()[0]
            
            # Check off-hours activity (10 PM to 6 AM)
            current_hour = datetime.now().hour
            is_off_hours = current_hour >= 22 or current_hour <= 6
            
            # Check diverse evidence access (accessing many different cases/evidence)
            cursor.execute('''
                SELECT COUNT(DISTINCT evidence_id) FROM audit_logs_advanced 
                WHERE performed_by = ? AND evidence_id IS NOT NULL AND timestamp >= ?
            ''', (user_id, one_hour_ago))
            
            unique_evidence_accessed = cursor.fetchone()[0]
            conn.close()
            
            threat_detected = False
            
            # Pattern 1: Excessive access activity
            if access_count >= 50:
                self.create_threat_alert(
                    'EXCESSIVE_ACCESS_ACTIVITY',
                    'MEDIUM',
                    f'Excessive access activity: {access_count} access actions in 1 hour by user {user_id}',
                    user_id,
                    ip_address,
                    [log_entry['log_id']]
                )
                threat_detected = True
            
            # Pattern 2: Off-hours activity with high access count
            if is_off_hours and access_count >= 20:
                self.create_threat_alert(
                    'OFF_HOURS_ACTIVITY',
                    'HIGH',
                    f'Suspicious off-hours activity: {access_count} access actions during off-hours by user {user_id}',
                    user_id,
                    ip_address,
                    [log_entry['log_id']]
                )
                threat_detected = True
            
            # Pattern 3: Accessing many different pieces of evidence (potential data mining)
            if unique_evidence_accessed >= 15:
                self.create_threat_alert(
                    'DATA_MINING_ACTIVITY',
                    'MEDIUM',
                    f'Potential data mining: Accessed {unique_evidence_accessed} different pieces of evidence in 1 hour by user {user_id}',
                    user_id,
                    ip_address,
                    [log_entry['log_id']]
                )
                threat_detected = True
                
            return threat_detected
            
        except Exception as e:
            logger.error(f"Check access pattern error: {e}")
            return False

    def create_threat_alert(self, threat_type: str, severity: str, description: str, 
                           user_id: str, ip_address: str, evidence_logs: List[str]):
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
            
            # Send real-time notification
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


# Functions to be imported by AdvancedAuditSystem
def _check_rapid_actions(self, user_id: str, action: str) -> bool:
    """Wrapper for ThreatDetector.check_rapid_actions"""
    detector = ThreatDetector(self.db_path, self.socketio)
    return detector.check_rapid_actions(user_id, action)

def _is_unknown_ip(self, ip_address: str, user_id: str) -> bool:
    """Wrapper for ThreatDetector.is_unknown_ip"""
    detector = ThreatDetector(self.db_path, self.socketio)
    return detector.is_unknown_ip(ip_address, user_id)

def _check_failed_login_pattern(self, log_entry: dict):
    """Wrapper for ThreatDetector.check_failed_login_pattern"""
    detector = ThreatDetector(self.db_path, self.socketio)
    return detector.check_failed_login_pattern(log_entry)

def _check_upload_pattern(self, log_entry: dict):
    """Wrapper for ThreatDetector.check_upload_pattern"""
    detector = ThreatDetector(self.db_path, self.socketio)
    return detector.check_upload_pattern(log_entry)

def _check_access_pattern(self, log_entry: dict):
    """Wrapper for ThreatDetector.check_access_pattern"""
    detector = ThreatDetector(self.db_path, self.socketio)
    return detector.check_access_pattern(log_entry)

def _create_threat_alert(self, threat_type: str, severity: str, description: str, 
                        user_id: str, ip_address: str, evidence_logs: list):
    """Wrapper for ThreatDetector.create_threat_alert"""
    detector = ThreatDetector(self.db_path, self.socketio)
    return detector.create_threat_alert(threat_type, severity, description, user_id, ip_address, evidence_logs) 