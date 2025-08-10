#!/usr/bin/env python3
"""
Script to create initial audit logs for testing the advanced audit system
"""

import sqlite3
import uuid
from datetime import datetime, timedelta
import json
import random

DATABASE_PATH = "evidence.db"

def create_initial_audit_logs():
    """Create some sample audit logs for testing"""
    try:
        conn = sqlite3.connect(DATABASE_PATH, timeout=30.0)
        cursor = conn.cursor()
        
        # Sample actions and details
        sample_logs = [
            {
                'action': 'USER_LOGIN',
                'performed_by': 'admin',
                'details': 'Administrator logged in successfully',
                'success': True,
                'risk_score': 15,
                'threat_level': 'LOW'
            },
            {
                'action': 'CASE_CREATED',
                'performed_by': 'investigator',
                'details': 'New cybercrime case created: Case-2025-001',
                'success': True,
                'risk_score': 25,
                'threat_level': 'LOW'
            },
            {
                'action': 'EVIDENCE_UPLOADED',
                'performed_by': 'investigator',
                'details': 'Digital evidence uploaded: smartphone_data.img',
                'success': True,
                'risk_score': 30,
                'threat_level': 'MEDIUM'
            },
            {
                'action': 'USER_LOGIN_FAILED',
                'performed_by': 'unknown',
                'details': 'Failed login attempt from IP 192.168.1.100',
                'success': False,
                'risk_score': 75,
                'threat_level': 'HIGH'
            },
            {
                'action': 'EVIDENCE_ACCESSED',
                'performed_by': 'admin',
                'details': 'Evidence file accessed for review: KV-2025-0001',
                'success': True,
                'risk_score': 40,
                'threat_level': 'MEDIUM'
            },
            {
                'action': 'AUDIT_LOGS_VIEWED',
                'performed_by': 'admin',
                'details': 'Audit logs accessed by admin user',
                'success': True,
                'risk_score': 20,
                'threat_level': 'LOW'
            }
        ]
        
        # Generate logs for the past few days
        for i, log_template in enumerate(sample_logs):
            for day_offset in range(3):  # Create logs for past 3 days
                # Create timestamp
                timestamp = datetime.now() - timedelta(days=day_offset, hours=random.randint(1, 23))
                
                # Create log entry
                log_entry = {
                    'log_id': str(uuid.uuid4()),
                    'action': log_template['action'],
                    'performed_by': log_template['performed_by'],
                    'timestamp': timestamp.isoformat(),
                    'details': log_template['details'],
                    'evidence_id': None,
                    'case_id': None,
                    'user_agent': 'Mozilla/5.0 (Test Browser)',
                    'ip_address': f'192.168.1.{random.randint(10, 200)}',
                    'session_id': str(uuid.uuid4()),
                    'success': log_template['success'],
                    'error_message': None if log_template['success'] else 'Authentication failed',
                    'risk_score': log_template['risk_score'] + random.randint(-10, 10),
                    'threat_level': log_template['threat_level'],
                    'compliance_category': 'SYSTEM_ACCESS',
                    'data_classification': 'RESTRICTED',
                    'correlation_id': str(uuid.uuid4()),
                    'integrity_hash': 'sample_hash_' + str(random.randint(1000, 9999)),
                    'metadata': json.dumps({
                        'browser': 'Chrome',
                        'os': 'Linux',
                        'generated': True
                    })
                }
                
                # Insert into basic audit_logs table
                cursor.execute('''
                    INSERT OR REPLACE INTO audit_logs 
                    (log_id, action, performed_by, timestamp, details, evidence_id, case_id,
                     user_agent, ip_address, session_id, success, error_message, metadata)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    log_entry['log_id'], log_entry['action'], log_entry['performed_by'],
                    log_entry['timestamp'], log_entry['details'], log_entry['evidence_id'],
                    log_entry['case_id'], log_entry['user_agent'], log_entry['ip_address'],
                    log_entry['session_id'], log_entry['success'], log_entry['error_message'],
                    log_entry['metadata']
                ))
                
                # Try to insert into advanced audit_logs table if it exists
                try:
                    cursor.execute('''
                        INSERT OR REPLACE INTO audit_logs_advanced 
                        (log_id, action, performed_by, timestamp, details, evidence_id, case_id,
                         user_agent, ip_address, session_id, success, error_message, risk_score,
                         threat_level, compliance_category, data_classification, correlation_id,
                         integrity_hash, metadata)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ''', (
                        log_entry['log_id'], log_entry['action'], log_entry['performed_by'],
                        log_entry['timestamp'], log_entry['details'], log_entry['evidence_id'],
                        log_entry['case_id'], log_entry['user_agent'], log_entry['ip_address'],
                        log_entry['session_id'], log_entry['success'], log_entry['error_message'],
                        log_entry['risk_score'], log_entry['threat_level'], log_entry['compliance_category'],
                        log_entry['data_classification'], log_entry['correlation_id'],
                        log_entry['integrity_hash'], log_entry['metadata']
                    ))
                except sqlite3.OperationalError as e:
                    print(f"Advanced audit table not available: {e}")
        
        conn.commit()
        conn.close()
        
        print(f"✅ Created {len(sample_logs) * 3} sample audit log entries")
        print("🔍 Advanced audit logging system is ready for testing!")
        
    except Exception as e:
        print(f"❌ Error creating audit logs: {e}")

if __name__ == '__main__':
    create_initial_audit_logs() 