"""
Compliance Monitoring Module

Provides compliance monitoring, reporting, and regulatory compliance features.
"""

import json
import logging
import sqlite3
import uuid
from datetime import datetime, timedelta
from typing import Dict, List, Optional

logger = logging.getLogger(__name__)

class ComplianceManager:
    """Compliance monitoring and reporting system"""
    
    def __init__(self, db_path: str):
        self.db_path = db_path
        
        # Compliance frameworks supported
        self.frameworks = {
            'GDPR': {
                'name': 'General Data Protection Regulation',
                'required_logs': ['USER_LOGIN', 'DATA_ACCESS', 'DATA_EXPORT', 'DATA_DELETION'],
                'retention_period': 2557  # 7 years in days
            },
            'HIPAA': {
                'name': 'Health Insurance Portability and Accountability Act',
                'required_logs': ['EVIDENCE_VIEWED', 'EVIDENCE_DOWNLOADED', 'USER_LOGIN'],
                'retention_period': 2192  # 6 years in days
            },
            'SOX': {
                'name': 'Sarbanes-Oxley Act',
                'required_logs': ['EVIDENCE_MODIFIED', 'EVIDENCE_DELETED', 'ADMIN_ACCESS'],
                'retention_period': 2557  # 7 years in days
            }
        }
    
    def get_compliance_metrics(self, time_range: str = '7d') -> dict:
        """Get compliance-specific metrics"""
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
            
            # Get compliance-relevant actions
            cursor.execute('''
                SELECT compliance_category, COUNT(*) as count
                FROM audit_logs_advanced
                WHERE timestamp >= ?
                GROUP BY compliance_category
            ''', (start_time.isoformat(),))
            compliance_actions = dict(cursor.fetchall())
            
            # Get data classification breakdown
            cursor.execute('''
                SELECT data_classification, COUNT(*) as count
                FROM audit_logs_advanced
                WHERE timestamp >= ?
                GROUP BY data_classification
            ''', (start_time.isoformat(),))
            data_classification = dict(cursor.fetchall())
            
            # Get retention compliance
            cursor.execute('''
                SELECT 
                    COUNT(*) as total_logs,
                    AVG(retention_period) as avg_retention,
                    MIN(retention_period) as min_retention,
                    MAX(retention_period) as max_retention
                FROM audit_logs_advanced
                WHERE timestamp >= ?
            ''', (start_time.isoformat(),))
            retention_stats = cursor.fetchone()
            
            conn.close()
            
            return {
                'compliance_actions': compliance_actions,
                'data_classification': data_classification,
                'retention_stats': {
                    'total_logs': retention_stats[0],
                    'avg_retention_days': round(retention_stats[1], 2) if retention_stats[1] else 0,
                    'min_retention_days': retention_stats[2],
                    'max_retention_days': retention_stats[3]
                },
                'frameworks_supported': list(self.frameworks.keys()),
                'generated_at': datetime.now().isoformat()
            }
            
        except Exception as e:
            logger.error(f"Get compliance metrics error: {e}")
            return {}
    
    def generate_compliance_report(self, report_type: str, start_date: str, end_date: str) -> str:
        """Generate compliance report for regulatory frameworks"""
        try:
            conn = sqlite3.connect(self.db_path, timeout=30.0)
            cursor = conn.cursor()
            
            # Get relevant audit logs
            cursor.execute('''
                SELECT * FROM audit_logs_advanced
                WHERE timestamp >= ? AND timestamp <= ?
                AND compliance_category = ?
                ORDER BY timestamp DESC
            ''', (start_date, end_date, report_type))
            
            logs = cursor.fetchall()
            columns = [description[0] for description in cursor.description]
            
            # Generate report
            report_id = str(uuid.uuid4())
            report_data = {
                'report_id': report_id,
                'report_type': report_type,
                'framework': self.frameworks.get(report_type, {}),
                'period': {'start': start_date, 'end': end_date},
                'total_logs': len(logs),
                'logs': [dict(zip(columns, log)) for log in logs],
                'generated_at': datetime.now().isoformat(),
                'compliance_status': self._assess_compliance(report_type, logs)
            }
            
            # Store report
            cursor.execute('''
                INSERT INTO compliance_reports 
                (report_id, report_type, report_period_start, report_period_end, 
                 generated_by, generated_at, report_data, report_format)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ''', (report_id, report_type, start_date, end_date, 'system',
                  datetime.now().isoformat(), json.dumps(report_data), 'JSON'))
            
            conn.commit()
            conn.close()
            
            return report_id
            
        except Exception as e:
            logger.error(f"Generate compliance report error: {e}")
            return ""
    
    def _assess_compliance(self, framework: str, logs: list) -> dict:
        """Assess compliance status for a framework"""
        try:
            framework_config = self.frameworks.get(framework, {})
            required_logs = framework_config.get('required_logs', [])
            
            # Check if all required log types are present
            log_types_present = set(log[1] for log in logs)  # action is at index 1
            missing_logs = set(required_logs) - log_types_present
            
            compliance_score = (len(required_logs) - len(missing_logs)) / len(required_logs) * 100 if required_logs else 100
            
            return {
                'framework': framework,
                'compliance_score': round(compliance_score, 2),
                'required_logs': required_logs,
                'missing_logs': list(missing_logs),
                'compliant': len(missing_logs) == 0,
                'assessment_date': datetime.now().isoformat()
            }
            
        except Exception as e:
            logger.error(f"Assess compliance error: {e}")
            return {} 