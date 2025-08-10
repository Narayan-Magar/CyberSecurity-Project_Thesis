#!/usr/bin/env python3
"""
Working version of the Blockchain-Based Digital Evidence Storage System Backend
Now with complete authentication, user registration, and case management
Enhanced with Advanced Audit Logging System and REAL blockchain integration
"""

import os
import json
import logging
import sqlite3
import hashlib
import uuid
import statistics
import threading
from datetime import datetime, timedelta
from typing import Dict, Optional, List, Any
import re
from collections import defaultdict, Counter
import time
import asyncio
import sys

# Add parent directory to path to import config
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import config

from flask import Flask, request, jsonify, send_file, render_template, send_from_directory
from flask_cors import CORS
from flask_socketio import SocketIO, emit, join_room, leave_room, rooms
from werkzeug.utils import secure_filename
from cryptography.fernet import Fernet
from web3 import Web3
from web3.middleware.geth_poa import geth_poa_middleware
import requests
from auth_system import AuthenticationSystem, token_required, require_permission, require_role
from typing import Optional

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('../logs/app.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Initialize Flask app with SocketIO
app = Flask(__name__, 
           template_folder='../frontend',
           static_folder='../frontend',
           static_url_path='')
CORS(app)
socketio = SocketIO(app, cors_allowed_origins="*")

# Use the imported config
app.config.update({
    'GANACHE_URL': config.BLOCKCHAIN_URL,
    'DATABASE_PATH': config.DATABASE_URL.replace('sqlite:///', ''),
    'UPLOAD_FOLDER': config.UPLOAD_FOLDER,
    'MAX_FILE_SIZE': 100 * 1024 * 1024,  # 100MB
    'SECRET_KEY': config.SECRET_KEY,
    'ENCRYPTION_KEY': os.environ.get('ENCRYPTION_KEY', Fernet.generate_key())
})

# Initialize encryption
fernet = Fernet(app.config['ENCRYPTION_KEY'])

# Initialize Web3 connection
w3 = Web3(Web3.HTTPProvider(config.BLOCKCHAIN_URL))
w3.middleware_onion.inject(geth_poa_middleware, layer=0)

# Load contract
def load_contract():
    """Load deployed contract from build artifacts"""
    try:
        # Use config for contract paths
        contract_build_path = os.path.join('..', config.CONTRACT_BUILD_PATH)
        
        # Load contract ABI
        with open(contract_build_path, 'r') as f:
            contract_json = json.load(f)
        
        # Get contract address from config
        contract_address = config.get_contract_address()
        
        if not contract_address:
            raise Exception("Contract address not found in configuration")
        
        contract_abi = contract_json['abi']
        
        # Create contract instance
        contract = w3.eth.contract(
            address=Web3.to_checksum_address(contract_address),
            abi=contract_abi
        )
        
        logger.info(f"✅ Contract loaded successfully at: {contract_address}")
        return contract, contract_address
    
    except Exception as e:
        logger.error(f"❌ Failed to load contract: {e}")
        return None, None

# Initialize contract
contract, contract_address = load_contract()

# Blockchain connection class
class BlockchainConnection:
    def __init__(self):
        self.w3 = w3
        self.contract = contract
        self.contract_address = contract_address
        
    def is_connected(self):
        try:
            return self.w3.is_connected()
        except:
            return False
    
    def get_accounts(self):
        try:
            return self.w3.eth.accounts
        except:
            return []
    
    def get_default_account(self):
        """Get the default account for blockchain transactions"""
        try:
            accounts = self.get_accounts()
            if accounts:
                return accounts[0]
            return None
        except:
            return None

# Initialize blockchain connection
blockchain = BlockchainConnection()

# Initialize authentication system
auth_system = AuthenticationSystem(app.config['DATABASE_PATH'], config.SECRET_KEY)
app.auth_system = auth_system

def init_database():
    """Initialize SQLite database for evidence storage"""
    try:
        conn = sqlite3.connect(app.config['DATABASE_PATH'])
        cursor = conn.cursor()
        
        # Create evidence metadata table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS evidence_metadata (
                evidence_id TEXT PRIMARY KEY,
                case_id TEXT,
                case_number TEXT NOT NULL,
                evidence_type TEXT NOT NULL,
                file_path TEXT NOT NULL,
                file_hash TEXT NOT NULL,
                file_size INTEGER NOT NULL,
                upload_timestamp TEXT NOT NULL,
                uploaded_by TEXT NOT NULL,
                location TEXT NOT NULL,
                description TEXT,
                blockchain_hash TEXT,
                blockchain_tx_hash TEXT,
                encrypted_path TEXT,
                is_verified BOOLEAN DEFAULT 0,
                verified_by TEXT,
                verified_at TEXT,
                is_deleted BOOLEAN DEFAULT 0,
                deleted_by TEXT,
                deleted_at TEXT,
                blockchain_verified BOOLEAN DEFAULT 0,
                blockchain_verified_at TEXT,
                blockchain_verify_tx TEXT,
                FOREIGN KEY (case_id) REFERENCES user_cases (case_id),
                FOREIGN KEY (uploaded_by) REFERENCES auth_users (user_id),
                FOREIGN KEY (verified_by) REFERENCES auth_users (user_id),
                FOREIGN KEY (deleted_by) REFERENCES auth_users (user_id)
            )
        ''')
        
        # Create security events table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS security_events (
                event_id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                event_type TEXT NOT NULL,
                description TEXT NOT NULL,
                severity TEXT NOT NULL,
                client_ip TEXT,
                user_agent TEXT,
                user_id TEXT,
                request_data TEXT,
                FOREIGN KEY (user_id) REFERENCES auth_users (user_id)
            )
        ''')
        
        # Create comprehensive audit logs
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS audit_logs (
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
                FOREIGN KEY (evidence_id) REFERENCES evidence_metadata (evidence_id),
                FOREIGN KEY (case_id) REFERENCES user_cases (case_id),
                FOREIGN KEY (performed_by) REFERENCES auth_users (user_id)
            )
        ''')
        
        # Create citizen case requests table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS citizen_case_requests (
                request_id TEXT PRIMARY KEY,
                citizen_id TEXT NOT NULL,
                case_title TEXT NOT NULL,
                case_description TEXT NOT NULL,
                incident_date TEXT,
                location TEXT,
                case_type TEXT NOT NULL,
                priority TEXT DEFAULT 'MEDIUM',
                urgency_level TEXT DEFAULT 'NORMAL',
                contact_phone TEXT,
                contact_email TEXT,
                evidence_description TEXT,
                request_status TEXT DEFAULT 'PENDING',
                submitted_at TEXT NOT NULL,
                reviewed_at TEXT,
                reviewed_by TEXT,
                admin_comments TEXT,
                rejection_reason TEXT,
                approved_case_id TEXT,
                approved_case_number TEXT,
                additional_info TEXT,
                FOREIGN KEY (citizen_id) REFERENCES auth_users (user_id),
                FOREIGN KEY (reviewed_by) REFERENCES auth_users (user_id),
                FOREIGN KEY (approved_case_id) REFERENCES user_cases (case_id)
            )
        ''')
        
        # Create case request attachments table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS case_request_attachments (
                attachment_id TEXT PRIMARY KEY,
                request_id TEXT NOT NULL,
                file_name TEXT NOT NULL,
                file_path TEXT NOT NULL,
                file_size INTEGER NOT NULL,
                file_type TEXT NOT NULL,
                uploaded_at TEXT NOT NULL,
                FOREIGN KEY (request_id) REFERENCES citizen_case_requests (request_id)
            )
        ''')
        
        # Create indexes for performance
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_evidence_case ON evidence_metadata(case_number)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_evidence_user ON evidence_metadata(uploaded_by)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_security_timestamp ON security_events(timestamp)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_audit_timestamp ON audit_logs(timestamp)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_audit_action ON audit_logs(action)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_audit_user ON audit_logs(performed_by)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_case_requests_status ON citizen_case_requests(request_status)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_case_requests_citizen ON citizen_case_requests(citizen_id)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_case_requests_submitted ON citizen_case_requests(submitted_at)')
        
        conn.commit()
        conn.close()
        logger.info("Evidence database initialized successfully")
        
    except Exception as e:
        logger.error(f"Database initialization error: {e}")
        raise

def create_audit_log(action: str, details: str, evidence_id: Optional[str] = None, case_id: Optional[str] = None,
                    user_agent: Optional[str] = None, ip_address: Optional[str] = None, 
                    success: bool = True, error_message: Optional[str] = None):
    """Create audit log entry"""
    conn = None
    try:
        conn = sqlite3.connect(app.config['DATABASE_PATH'], timeout=30.0)
        cursor = conn.cursor()
        
        performed_by = 'system'
        if hasattr(request, 'current_user') and request.current_user:
            performed_by = request.current_user['user_id']
        
        log_entry = {
            'log_id': str(uuid.uuid4()),
            'action': action,
            'performed_by': performed_by,
            'timestamp': datetime.now().isoformat(),
            'details': details,
            'evidence_id': evidence_id,
            'case_id': case_id,
            'user_agent': user_agent,
            'ip_address': ip_address,
            'session_id': str(uuid.uuid4()),
            'success': success,
            'error_message': error_message,
            'blockchain_tx_hash': None,
            'metadata': json.dumps({})
        }
        
        cursor.execute('''
            INSERT INTO audit_logs (log_id, action, performed_by, timestamp, details, 
                                  evidence_id, case_id, user_agent, ip_address, session_id, 
                                  success, error_message, blockchain_tx_hash, metadata)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', tuple(log_entry.values()))
        
        conn.commit()
        
    except sqlite3.OperationalError as e:
        if "database is locked" in str(e):
            logger.warning(f"Database locked during audit log creation: {e}")
        else:
            logger.error(f"Database error during audit log creation: {e}")
    except Exception as e:
        logger.error(f"Audit log creation error: {e}")
    finally:
        if conn:
            conn.close()

# =============================================================================
# ADVANCED AUDIT LOGGING SYSTEM
# =============================================================================

class AdvancedAuditSystem:
    """Advanced audit logging system with real-time monitoring, analytics, and threat detection"""
    
    def __init__(self, db_path: str):
        self.db_path = db_path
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
                    updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (evidence_id) REFERENCES evidence_metadata (evidence_id),
                    FOREIGN KEY (case_id) REFERENCES user_cases (case_id),
                    FOREIGN KEY (performed_by) REFERENCES auth_users (user_id)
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
            
            # Create advanced indexes
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_audit_advanced_timestamp ON audit_logs_advanced(timestamp)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_audit_advanced_action ON audit_logs_advanced(action)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_audit_advanced_user ON audit_logs_advanced(performed_by)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_audit_advanced_ip ON audit_logs_advanced(ip_address)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_audit_advanced_risk ON audit_logs_advanced(risk_score)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_audit_advanced_threat ON audit_logs_advanced(threat_level)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_audit_advanced_correlation ON audit_logs_advanced(correlation_id)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_threat_alerts_severity ON threat_alerts(severity)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_threat_alerts_status ON threat_alerts(status)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_analytics_timestamp ON audit_analytics(timestamp)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_analytics_metric ON audit_analytics(metric_name)')
            
            conn.commit()
            logger.info("Advanced audit tables initialized successfully")
            
        except Exception as e:
            logger.error(f"Advanced audit tables initialization error: {e}")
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
            try:
                if hasattr(request, 'current_user') and request.current_user:
                    performed_by = request.current_user['user_id']
            except RuntimeError:
                # Working outside of request context
                pass
            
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
        high_risk_actions = ['DELETE_EVIDENCE', 'MODIFY_EVIDENCE', 'ADMIN_ACCESS', 'SYSTEM_CONFIGURATION']
        medium_risk_actions = ['EVIDENCE_UPLOAD', 'CASE_CREATION', 'USER_CREATION']
        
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
    
    def _is_unknown_ip(self, ip_address: str, user_id: str) -> bool:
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
    
    def _notify_real_time_listeners(self, log_entry: dict):
        """Notify real-time listeners of new audit log"""
        try:
            socketio.emit('audit_log_created', {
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
            if 'ACCESS' in log_entry['action']:
                self._check_access_pattern(log_entry)
            
        except Exception as e:
            logger.error(f"Threat detection error: {e}")
    
    def _check_failed_login_pattern(self, log_entry: dict):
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
                self._create_threat_alert(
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
                self._create_threat_alert(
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
                self._create_threat_alert(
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
    
    def _create_threat_alert(self, threat_type: str, severity: str, description: str, 
                           user_id: str, ip_address: Optional[str], evidence_logs: list):
        """Create a threat alert in the database"""
        try:
            conn = sqlite3.connect(self.db_path, timeout=30.0)
            cursor = conn.cursor()
            
            # Check for existing active alerts of the same type for this user in the last hour
            one_hour_ago = (datetime.now() - timedelta(hours=1)).isoformat()
            cursor.execute('''
                SELECT COUNT(*) FROM threat_alerts 
                WHERE threat_type = ? AND user_id = ? AND status = 'ACTIVE' 
                AND detected_at >= ?
            ''', (threat_type, user_id, one_hour_ago))
            
            existing_count = cursor.fetchone()[0]
            
            # Only create new alert if no similar active alert exists
            if existing_count == 0:
                alert_id = str(uuid.uuid4())
                cursor.execute('''
                    INSERT INTO threat_alerts 
                    (alert_id, threat_type, severity, description, user_id, ip_address, 
                     evidence_logs, detected_at, status)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'ACTIVE')
                ''', (alert_id, threat_type, severity, description, user_id, ip_address,
                      json.dumps(evidence_logs), datetime.now().isoformat()))
                
                conn.commit()
                
                # Send real-time notification
                socketio.emit('threat_alert', {
                    'alert_id': alert_id,
                    'threat_type': threat_type,
                    'severity': severity,
                    'description': description,
                    'detected_at': datetime.now().isoformat()
                }, room='audit_monitoring')
                
                logger.warning(f"🚨 THREAT ALERT: {threat_type} - {severity} - {description}")
            else:
                logger.info(f"Skipping duplicate threat alert: {threat_type} for user {user_id} (already exists)")
            
            conn.close()
            
        except Exception as e:
            logger.error(f"Create threat alert error: {e}")
    
    def _check_upload_pattern(self, log_entry: dict):
        """Check for suspicious upload patterns"""
        try:
            conn = sqlite3.connect(self.db_path, timeout=30.0)
            cursor = conn.cursor()
            
            user_id = log_entry['performed_by']
            ip_address = log_entry.get('ip_address')
            ten_minutes_ago = (datetime.now() - timedelta(minutes=10)).isoformat()
            
            cursor.execute('''
                SELECT COUNT(*) FROM audit_logs_advanced 
                WHERE performed_by = ? AND action = 'EVIDENCE_UPLOADED' AND timestamp >= ?
            ''', (user_id, ten_minutes_ago))
            
            upload_count = cursor.fetchone()[0]
            conn.close()
            
            # Only alert if upload count is significantly high (reduced threshold)
            if upload_count >= 8:  # Increased from 5 to 8 to reduce false positives
                self._create_threat_alert('SUSPICIOUS_UPLOAD_VOLUME', 'MEDIUM',
                    f'High upload activity: {upload_count} uploads in 10 minutes', user_id,
                    ip_address, [log_entry['log_id']])
            
        except Exception as e:
            logger.error(f"Check upload pattern error: {e}")
    
    def _check_access_pattern(self, log_entry: dict):
        """Check for unusual access patterns"""
        try:
            conn = sqlite3.connect(self.db_path, timeout=30.0)
            cursor = conn.cursor()
            
            user_id = log_entry['performed_by']
            ip_address = log_entry.get('ip_address')
            one_hour_ago = (datetime.now() - timedelta(hours=1)).isoformat()
            
            cursor.execute('''
                SELECT COUNT(*) FROM audit_logs_advanced 
                WHERE performed_by = ? AND action LIKE '%_VIEWED%' AND timestamp >= ?
            ''', (user_id, one_hour_ago))
            
            access_count = cursor.fetchone()[0]
            
            # Check off-hours activity (10 PM to 6 AM)
            current_hour = datetime.now().hour
            is_off_hours = current_hour >= 22 or current_hour <= 6
            
            # Check diverse evidence access
            cursor.execute('''
                SELECT COUNT(DISTINCT evidence_id) FROM audit_logs_advanced 
                WHERE performed_by = ? AND evidence_id IS NOT NULL AND timestamp >= ?
            ''', (user_id, one_hour_ago))
            
            unique_evidence_accessed = cursor.fetchone()[0]
            conn.close()
            
            threat_detected = False
            
            # Pattern 1: Excessive access activity (increased threshold to reduce duplicates)
            if access_count >= 100:  # Increased from 50 to 100
                self._create_threat_alert(
                    'EXCESSIVE_ACCESS_ACTIVITY',
                    'MEDIUM',
                    f'Excessive access activity: {access_count} access actions in 1 hour by user {user_id}',
                    user_id,
                    ip_address,
                    [log_entry['log_id']]
                )
                threat_detected = True
            
            # Pattern 2: Off-hours activity with high access count
            elif is_off_hours and access_count >= 30:  # Increased from 20 to 30
                self._create_threat_alert(
                    'OFF_HOURS_ACTIVITY',
                    'HIGH',
                    f'Suspicious off-hours activity: {access_count} access actions during off-hours by user {user_id}',
                    user_id,
                    ip_address,
                    [log_entry['log_id']]
                )
                threat_detected = True
            
            # Pattern 3: Accessing many different pieces of evidence
            elif unique_evidence_accessed >= 20:  # Increased from 15 to 20
                self._create_threat_alert(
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
        """Background monitoring thread for continuous threat detection"""
        while True:
            try:
                # Perform periodic threat detection
                self._periodic_threat_detection()
                
                # Clean up old logs based on retention policy
                self._cleanup_old_logs()
                
                # Update analytics summaries
                self._update_analytics_summaries()
                
                # Sleep for 5 minutes between checks
                time.sleep(300)
                
            except Exception as e:
                logger.error(f"Background monitoring error: {e}")
                time.sleep(60)  # Sleep for 1 minute on error
    
    def _periodic_threat_detection(self):
        """Periodic threat detection analysis"""
        # Implementation would analyze patterns in audit logs
        pass
    
    def _cleanup_old_logs(self):
        """Clean up logs that exceed retention period"""
        # Implementation would archive or delete old logs
        pass
    
    def _update_analytics_summaries(self):
        """Update analytics summaries and trends"""
        # Implementation would calculate daily/weekly/monthly summaries
        pass
    
    def get_audit_analytics(self, time_range: str = '7d') -> dict:
        """Get audit analytics for specified time range"""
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
            user_activity = dict(cursor.fetchall())
            
            conn.close()
            
            return {
                'action_counts': action_counts,
                'risk_distribution': risk_distribution,
                'user_activity': user_activity,
                'time_range': time_range
            }
            
        except Exception as e:
            logger.error(f"Get audit analytics error: {e}")
            return {}
    
    def generate_compliance_report(self, report_type: str, start_date: str, end_date: str) -> str:
        """Generate compliance report"""
        try:
            conn = sqlite3.connect(self.db_path, timeout=30.0)
            cursor = conn.cursor()
            
            # Get audit logs for the specified period
            cursor.execute('''
                SELECT * FROM audit_logs_advanced
                WHERE timestamp BETWEEN ? AND ?
                ORDER BY timestamp DESC
            ''', (start_date, end_date))
            
            logs = cursor.fetchall()
            columns = [description[0] for description in cursor.description]
            
            # Generate report data
            report_data = {
                'report_type': report_type,
                'period': {'start': start_date, 'end': end_date},
                'total_logs': len(logs),
                'logs': [dict(zip(columns, log)) for log in logs],
                'generated_at': datetime.now().isoformat()
            }
            
            # Store report
            report_id = str(uuid.uuid4())
            cursor.execute('''
                INSERT INTO compliance_reports (report_id, report_type, report_period_start, 
                                              report_period_end, generated_by, generated_at, 
                                              report_data, report_format, status)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (report_id, report_type, start_date, end_date, 'system', 
                  datetime.now().isoformat(), json.dumps(report_data), 'JSON', 'GENERATED'))
            
            conn.commit()
            conn.close()
            
            return report_id
            
        except Exception as e:
            logger.error(f"Generate compliance report error: {e}")
            return None
    
    def get_recent_logs(self, limit: int = 10) -> List[dict]:
        """Get recent audit logs for real-time monitoring"""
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
    
    def get_security_metrics(self, time_range: str = '7d') -> dict:
        """Get security-related metrics"""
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
            
            # Get unique IP addresses
            cursor.execute('''
                SELECT COUNT(DISTINCT ip_address) FROM audit_logs_advanced
                WHERE timestamp >= ?
            ''', (start_time.isoformat(),))
            unique_ips = cursor.fetchone()[0]
            
            conn.close()
            
            return {
                'security_metrics': {
                    'failed_logins': failed_logins,
                    'high_risk_actions': high_risk_actions,
                    'unique_ips': unique_ips
                }
            }
            
        except Exception as e:
            logger.error(f"Get security metrics error: {e}")
            return {'security_metrics': {}}
    
    def get_compliance_metrics(self, time_range: str = '7d') -> dict:
        """Get compliance-related metrics"""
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
            
            # Get compliance categories
            cursor.execute('''
                SELECT compliance_category, COUNT(*) as count
                FROM audit_logs_advanced
                WHERE timestamp >= ?
                GROUP BY compliance_category
            ''', (start_time.isoformat(),))
            compliance_breakdown = dict(cursor.fetchall())
            
            # Get data classification
            cursor.execute('''
                SELECT data_classification, COUNT(*) as count
                FROM audit_logs_advanced
                WHERE timestamp >= ?
                GROUP BY data_classification
            ''', (start_time.isoformat(),))
            data_classification = dict(cursor.fetchall())
            
            conn.close()
            
            return {
                'compliance_metrics': {
                    'compliance_breakdown': compliance_breakdown,
                    'data_classification': data_classification
                }
            }
            
        except Exception as e:
            logger.error(f"Get compliance metrics error: {e}")
            return {'compliance_metrics': {}}
    
    def get_filtered_logs(self, filters: dict) -> List[dict]:
        """Get filtered audit logs"""
        try:
            conn = sqlite3.connect(self.db_path, timeout=30.0)
            cursor = conn.cursor()
            
            # Build query from filters
            query = 'SELECT * FROM audit_logs_advanced WHERE 1=1'
            params = []
            
            for key, value in filters.items():
                if key == 'start_date':
                    query += ' AND timestamp >= ?'
                    params.append(value)
                elif key == 'end_date':
                    query += ' AND timestamp <= ?'
                    params.append(value)
                elif key == 'action':
                    query += ' AND action = ?'
                    params.append(value)
                elif key == 'user_id':
                    query += ' AND performed_by = ?'
                    params.append(value)
                elif key == 'threat_level':
                    query += ' AND threat_level = ?'
                    params.append(value)
            
            query += ' ORDER BY timestamp DESC'
            
            cursor.execute(query, params)
            rows = cursor.fetchall()
            columns = [description[0] for description in cursor.description]
            conn.close()
            
            return [dict(zip(columns, row)) for row in rows]
            
        except Exception as e:
            logger.error(f"Get filtered logs error: {e}")
            return []
    
    def export_to_csv(self, logs: List[dict]) -> str:
        """Export logs to CSV format"""
        import csv
        import io
        
        output = io.StringIO()
        if logs:
            writer = csv.DictWriter(output, fieldnames=logs[0].keys())
            writer.writeheader()
            writer.writerows(logs)
        
        return output.getvalue()
    
    def export_to_pdf(self, logs: List[dict]) -> bytes:
        """Export logs to PDF format"""
        # For now, return a simple text representation
        # In production, use a proper PDF library like reportlab
        content = f"Audit Log Report\nGenerated: {datetime.now().isoformat()}\n\n"
        for log in logs:
            content += f"Log ID: {log.get('log_id', 'N/A')}\n"
            content += f"Action: {log.get('action', 'N/A')}\n"
            content += f"User: {log.get('performed_by', 'N/A')}\n"
            content += f"Timestamp: {log.get('timestamp', 'N/A')}\n"
            content += f"Details: {log.get('details', 'N/A')}\n"
            content += f"Risk Score: {log.get('risk_score', 'N/A')}\n"
            content += "-" * 50 + "\n"
        
        return content.encode('utf-8')
    
    def export_to_xml(self, logs: List[dict]) -> str:
        """Export logs to XML format"""
        xml_content = '<?xml version="1.0" encoding="UTF-8"?>\n<audit_logs>\n'
        for log in logs:
            xml_content += '  <log>\n'
            for key, value in log.items():
                xml_content += f'    <{key}>{value}</{key}>\n'
            xml_content += '  </log>\n'
        xml_content += '</audit_logs>'
        
        return xml_content
    
    def correlate_logs(self, correlation_type: str, parameters: dict) -> List[dict]:
        """Correlate logs to find patterns"""
        try:
            conn = sqlite3.connect(self.db_path, timeout=30.0)
            cursor = conn.cursor()
            
            if correlation_type == 'user_activity':
                user_id = parameters.get('user_id')
                cursor.execute('''
                    SELECT * FROM audit_logs_advanced
                    WHERE performed_by = ?
                    ORDER BY timestamp DESC
                ''', (user_id,))
                
            elif correlation_type == 'evidence_chain':
                evidence_id = parameters.get('evidence_id')
                cursor.execute('''
                    SELECT * FROM audit_logs_advanced
                    WHERE evidence_id = ?
                    ORDER BY timestamp ASC
                ''', (evidence_id,))
                
            elif correlation_type == 'time_sequence':
                start_time = parameters.get('start_time')
                end_time = parameters.get('end_time')
                cursor.execute('''
                    SELECT * FROM audit_logs_advanced
                    WHERE timestamp BETWEEN ? AND ?
                    ORDER BY timestamp ASC
                ''', (start_time, end_time))
            
            rows = cursor.fetchall()
            columns = [description[0] for description in cursor.description]
            conn.close()
            
            return [dict(zip(columns, row)) for row in rows]
            
        except Exception as e:
            logger.error(f"Correlate logs error: {e}")
            return []
    
    def verify_integrity(self, log_ids: List[str]) -> dict:
        """Verify integrity of audit logs"""
        try:
            conn = sqlite3.connect(self.db_path, timeout=30.0)
            cursor = conn.cursor()
            
            results = {'verified': [], 'failed': [], 'not_found': []}
            
            for log_id in log_ids:
                cursor.execute('''
                    SELECT * FROM audit_logs_advanced WHERE log_id = ?
                ''', (log_id,))
                
                row = cursor.fetchone()
                if not row:
                    results['not_found'].append(log_id)
                    continue
                
                # Reconstruct integrity data
                columns = [description[0] for description in cursor.description]
                log_data = dict(zip(columns, row))
                
                integrity_data = f"{log_data['log_id']}{log_data['action']}{log_data['performed_by']}{log_data['timestamp']}{log_data['details']}"
                expected_hash = hashlib.sha256(integrity_data.encode()).hexdigest()
                
                if log_data['integrity_hash'] == expected_hash:
                    results['verified'].append(log_id)
                else:
                    results['failed'].append(log_id)
            
            conn.close()
            return results
            
        except Exception as e:
            logger.error(f"Verify integrity error: {e}")
            return {'verified': [], 'failed': [], 'not_found': []}

# Initialize database first
init_database()

# Initialize Advanced Audit System
advanced_audit = AdvancedAuditSystem(app.config['DATABASE_PATH'])

# =============================================================================
# ADVANCED AI ASSISTANT SYSTEM
# =============================================================================

class AdvancedAIAssistant:
    """Advanced AI Assistant with caching, session management, and multiple providers"""
    
    def __init__(self):
        self.api_key = "AIzaSyAXDzgvzLDzEtfJ7bI8bvMTy6hjBoZ0NuY"
        self.base_url = "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent"
        self.headers = {
            'Content-Type': 'application/json',
            'X-goog-api-key': self.api_key
        }
        self.session_cache = {}
        self.rate_limit_cache = {}
        self.context_memory = {}
        
    def _check_rate_limit(self, user_id: str) -> bool:
        """Check if user has exceeded rate limit"""
        now = datetime.now()
        user_requests = self.rate_limit_cache.get(user_id, [])
        
        # Remove requests older than 1 hour
        user_requests = [req_time for req_time in user_requests if now - req_time < timedelta(hours=1)]
        
        # Check if user has exceeded 50 requests per hour
        if len(user_requests) >= 50:
            return False
        
        # Add current request
        user_requests.append(now)
        self.rate_limit_cache[user_id] = user_requests
        return True
    
    def _clean_response(self, text: str) -> str:
        """Clean and format AI response"""
        if not text:
            return "I apologize, but I couldn't generate a response. Please try again."
        
        # Remove markdown formatting
        import re
        text = re.sub(r'\*\*(.*?)\*\*', r'\1', text)
        text = re.sub(r'\*(.*?)\*', r'\1', text)
        text = re.sub(r'#{1,6}\s*', '', text)
        text = re.sub(r'`([^`]*)`', r'\1', text)
        text = re.sub(r'```[\s\S]*?```', '', text)
        
        # Clean up whitespace
        text = re.sub(r'\n\s*\n', '\n\n', text)
        text = text.strip()
        
        # Ensure professional tone
        if len(text) > 1000:
            text = text[:1000] + "..."
        
        return text
    
    def _make_ai_request(self, prompt: str, user_id: str) -> dict:
        """Make request to AI service with error handling"""
        try:
            # Check rate limit
            if not self._check_rate_limit(user_id):
                return {
                    'success': False,
                    'error': 'Rate limit exceeded. Please wait before making another request.',
                    'rate_limited': True
                }
            
            payload = {
                "contents": [{
                    "parts": [{"text": prompt}]
                }],
                "generationConfig": {
                    "temperature": 0.7,
                    "topK": 40,
                    "topP": 0.95,
                    "maxOutputTokens": 1024,
                    "stopSequences": []
                }
            }
            
            response = requests.post(
                self.base_url,
                headers=self.headers,
                json=payload,
                timeout=30
            )
            
            if response.status_code == 200:
                result = response.json()
                if 'candidates' in result and len(result['candidates']) > 0:
                    raw_text = result['candidates'][0]['content']['parts'][0]['text']
                    cleaned_text = self._clean_response(raw_text)
                    return {
                        'success': True,
                        'response': cleaned_text,
                        'tokens_used': len(prompt) + len(cleaned_text)
                    }
            
            # Handle specific error codes
            if response.status_code == 429:
                return {
                    'success': False,
                    'error': 'AI service is currently busy. Please try again in a moment.',
                    'retry_after': 60
                }
            elif response.status_code == 403:
                return {
                    'success': False,
                    'error': 'API quota exceeded. Please contact administrator.',
                    'quota_exceeded': True
                }
            else:
                return {
                    'success': False,
                    'error': f'AI service temporarily unavailable (Status: {response.status_code})',
                    'status_code': response.status_code
                }
                
        except requests.exceptions.Timeout:
            return {
                'success': False,
                'error': 'AI service took too long to respond. Please try again.',
                'timeout': True
            }
        except requests.exceptions.ConnectionError:
            return {
                'success': False,
                'error': 'Unable to connect to AI service. Please check your connection.',
                'connection_error': True
            }
        except Exception as e:
            logger.error(f"AI request error: {e}")
            return {
                'success': False,
                'error': 'An unexpected error occurred. Please try again.',
                'internal_error': True
            }
    
    def get_context_prompt(self, user_id: str) -> str:
        """Build context-aware prompt with user history"""
        context = self.context_memory.get(user_id, [])
        
        system_prompt = """You are NAVCIS (Narayan AI Virtual Crime Investigation System), an advanced AI assistant for digital evidence management in Kathmandu Valley's cybercrime investigation unit.

Your capabilities:
- Digital evidence analysis and forensic insights
- Cybercrime investigation guidance
- Legal compliance and procedure assistance
- System usage help and technical support
- Case management recommendations
- Security threat analysis

Guidelines:
- Keep responses professional and law enforcement appropriate
- Be concise but comprehensive
- Provide actionable advice
- Maintain confidentiality standards
- Focus on cybercrime investigation context

Current context: You are assisting investigators with digital evidence management, blockchain verification, and cybercrime analysis."""
        
        if context:
            recent_context = context[-3:]  # Last 3 exchanges
            context_text = "\n\nRecent conversation:\n"
            for exchange in recent_context:
                context_text += f"User: {exchange['user']}\nNAVCIS: {exchange['assistant']}\n"
            system_prompt += context_text
        
        return system_prompt
    
    def update_context(self, user_id: str, user_message: str, ai_response: str):
        """Update conversation context"""
        if user_id not in self.context_memory:
            self.context_memory[user_id] = []
        
        self.context_memory[user_id].append({
            'user': user_message,
            'assistant': ai_response,
            'timestamp': datetime.now().isoformat()
        })
        
        # Keep only last 5 exchanges
        if len(self.context_memory[user_id]) > 5:
            self.context_memory[user_id] = self.context_memory[user_id][-5:]
    
    def chat(self, user_message: str, user_id: str) -> dict:
        """Main chat interface with context and error handling"""
        try:
            if not user_message.strip():
                return {
                    'success': False,
                    'error': 'Please provide a message to get assistance.'
                }
            
            # Build context-aware prompt
            system_prompt = self.get_context_prompt(user_id)
            full_prompt = f"{system_prompt}\n\nUser: {user_message}\nNAVCIS:"
            
            # Make AI request
            result = self._make_ai_request(full_prompt, user_id)
            
            if result.get('success'):
                response = result['response']
                
                # Update context
                self.update_context(user_id, user_message, response)
                
                # Log interaction
                advanced_audit.create_advanced_audit_log(
                    action="AI_CHAT_INTERACTION",
                    details=f"User {user_id} interacted with AI assistant",
                    user_agent=request.headers.get('User-Agent') if hasattr(request, 'headers') else None,
                    ip_address=request.remote_addr if hasattr(request, 'remote_addr') else None,
                    success=True,
                    metadata={
                        'message_length': len(user_message),
                        'response_length': len(response),
                        'tokens_used': result.get('tokens_used', 0)
                    }
                )
                
                return {
                    'success': True,
                    'response': response,
                    'assistant_name': 'NAVCIS',
                    'timestamp': datetime.now().isoformat()
                }
            else:
                return result
                
        except Exception as e:
            logger.error(f"AI chat error: {e}")
            return {
                'success': False,
                'error': 'AI assistant encountered an internal error. Please try again.',
                'internal_error': True
            }
    
    def analyze_evidence(self, evidence_data: dict, user_id: str) -> dict:
        """Analyze evidence using AI"""
        try:
            prompt = f"""As NAVCIS, analyze this digital evidence for cybercrime investigation:

Evidence Details:
- Type: {evidence_data.get('evidence_type', 'Unknown')}
- File Size: {evidence_data.get('file_size', 'Unknown')} bytes
- Case: {evidence_data.get('case_number', 'Unknown')}
- Location: {evidence_data.get('location', 'Unknown')}
- Description: {evidence_data.get('description', 'None provided')}

Provide:
1. Evidence classification and significance
2. Recommended analysis techniques
3. Potential investigative leads
4. Security considerations
5. Next steps

Keep response concise and actionable for investigators."""
            
            result = self._make_ai_request(prompt, user_id)
            
            if result.get('success'):
                return {
                    'success': True,
                    'analysis': result['response'],
                    'evidence_id': evidence_data.get('evidence_id'),
                    'timestamp': datetime.now().isoformat()
                }
            else:
                return result
                
        except Exception as e:
            logger.error(f"AI evidence analysis error: {e}")
            return {
                'success': False,
                'error': 'Evidence analysis failed. Please try again.'
            }
    
    def analyze_security_threats(self, threat_data: list, user_id: str) -> dict:
        """Analyze security threats using AI"""
        try:
            threat_summary = []
            for threat in threat_data[:5]:  # Analyze top 5 threats
                threat_summary.append(f"- {threat.get('threat_type', 'Unknown')}: {threat.get('description', 'No description')}")
            
            threats_text = '\n'.join(threat_summary) if threat_summary else 'No active threats detected'
            
            prompt = f"""As NAVCIS, analyze these security threats to our digital evidence system:

Current Threats:
{threats_text}

Provide:
1. Threat assessment and priority
2. Potential attack vectors
3. Immediate countermeasures
4. System hardening recommendations
5. Monitoring improvements

Focus on protecting evidence integrity and system security."""
            
            result = self._make_ai_request(prompt, user_id)
            
            if result.get('success'):
                return {
                    'success': True,
                    'security_analysis': result['response'],
                    'threats_analyzed': len(threat_data),
                    'timestamp': datetime.now().isoformat()
                }
            else:
                return result
                
        except Exception as e:
            logger.error(f"AI security analysis error: {e}")
            return {
                'success': False,
                'error': 'Security analysis failed. Please try again.'
            }
    
    def clear_context(self, user_id: str):
        """Clear conversation context for user"""
        if user_id in self.context_memory:
            del self.context_memory[user_id]
        if user_id in self.rate_limit_cache:
            del self.rate_limit_cache[user_id]

# Initialize AI Assistant
ai_assistant = AdvancedAIAssistant()

def calculate_file_hash(file_path: str) -> str:
    """Calculate SHA-256 hash of file"""
    sha256_hash = hashlib.sha256()
    with open(file_path, "rb") as f:
        for byte_block in iter(lambda: f.read(4096), b""):
            sha256_hash.update(byte_block)
    return sha256_hash.hexdigest()

def encrypt_file(file_path: str) -> str:
    """Encrypt file and return encrypted file path"""
    try:
        with open(file_path, 'rb') as file:
            file_data = file.read()
        
        encrypted_data = fernet.encrypt(file_data)
        encrypted_path = f"{file_path}.encrypted"
        
        with open(encrypted_path, 'wb') as encrypted_file:
            encrypted_file.write(encrypted_data)
        
        return encrypted_path
    except Exception as e:
        logger.error(f"File encryption error: {e}")
        raise

def format_file_size(size_bytes):
    """Format file size in human-readable format"""
    if size_bytes == 0:
        return "0 B"
    size_names = ["B", "KB", "MB", "GB", "TB"]
    import math
    i = int(math.floor(math.log(size_bytes, 1024)))
    p = math.pow(1024, i)
    s = round(size_bytes / p, 2)
    return f"{s} {size_names[i]}"

# Initialize database
init_database()

# ==================== AI ASSISTANT ROUTES ====================

@app.route('/api/ai/chat', methods=['POST'])
@token_required
def ai_chat():
    """Advanced AI chat endpoint with context and error handling"""
    try:
        data = request.get_json()
        user_message = data.get('message', '').strip()
        
        if not user_message:
            return jsonify({
                'success': False,
                'error': 'Please provide a message to get assistance.'
            }), 400
        
        user_id = request.current_user['user_id']
        
        # Get AI response
        result = ai_assistant.chat(user_message, user_id)
        
        if result.get('success'):
            return jsonify(result)
        else:
            # Handle different types of errors
            status_code = 503 if result.get('timeout') or result.get('connection_error') else 429 if result.get('rate_limited') else 500
            return jsonify(result), status_code
        
    except Exception as e:
        logger.error(f"AI chat endpoint error: {e}")
        return jsonify({
            'success': False,
            'error': 'AI chat service is temporarily unavailable. Please try again.'
        }), 500

@app.route('/api/ai/analyze-evidence/<evidence_id>', methods=['POST'])
@token_required
@require_permission('view_analytics')
def ai_analyze_evidence(evidence_id):
    """AI analysis of specific evidence"""
    try:
        # Get evidence data
        conn = sqlite3.connect(app.config['DATABASE_PATH'])
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT evidence_id, evidence_type, file_size, case_number, location, description,
                   upload_timestamp, uploaded_by
            FROM evidence_metadata WHERE evidence_id = ?
        ''', (evidence_id,))
        
        evidence_row = cursor.fetchone()
        conn.close()
        
        if not evidence_row:
            return jsonify({'error': 'Evidence not found'}), 404
        
        # Convert to dict
        columns = ['evidence_id', 'evidence_type', 'file_size', 'case_number', 'location', 
                  'description', 'upload_timestamp', 'uploaded_by']
        evidence_data = dict(zip(columns, evidence_row))
        
        user_id = request.current_user['user_id']
        
        # Perform AI analysis
        result = ai_assistant.analyze_evidence(evidence_data, user_id)
        
        if result.get('success'):
            # Log the analysis
            advanced_audit.create_advanced_audit_log(
                action="AI_EVIDENCE_ANALYSIS",
                details=f"AI analysis performed on evidence {evidence_id}",
                evidence_id=evidence_id,
                user_agent=request.headers.get('User-Agent'),
                ip_address=request.remote_addr,
                success=True,
                metadata={
                    'analysis_type': 'evidence',
                    'evidence_type': evidence_data.get('evidence_type')
                }
            )
            
            return jsonify(result)
        else:
            return jsonify(result), 500
        
    except Exception as e:
        logger.error(f"AI evidence analysis error: {e}")
        return jsonify({'error': 'AI evidence analysis failed'}), 500

@app.route('/api/ai/analyze-security', methods=['POST'])
@token_required
@require_permission('view_security_events')
def ai_analyze_security():
    """AI analysis of security threats"""
    try:
        # Get recent threat alerts
        conn = sqlite3.connect(app.config['DATABASE_PATH'], timeout=30.0)
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT alert_id, threat_type, severity, description, detected_at, user_id, ip_address
            FROM threat_alerts
            WHERE status = 'ACTIVE'
            ORDER BY detected_at DESC
            LIMIT 10
        ''')
        
        threats = cursor.fetchall()
        conn.close()
        
        # Convert to list of dicts
        columns = ['alert_id', 'threat_type', 'severity', 'description', 'detected_at', 'user_id', 'ip_address']
        threat_data = [dict(zip(columns, threat)) for threat in threats]
        
        user_id = request.current_user['user_id']
        
        # Perform AI analysis
        result = ai_assistant.analyze_security_threats(threat_data, user_id)
        
        if result.get('success'):
            # Log the analysis
            advanced_audit.create_advanced_audit_log(
                action="AI_SECURITY_ANALYSIS",
                details=f"AI security analysis performed by {request.current_user['username']}",
                user_agent=request.headers.get('User-Agent'),
                ip_address=request.remote_addr,
                success=True,
                metadata={
                    'analysis_type': 'security',
                    'threats_analyzed': len(threat_data)
                }
            )
            
            return jsonify(result)
        else:
            return jsonify(result), 500
        
    except Exception as e:
        logger.error(f"AI security analysis error: {e}")
        return jsonify({'error': 'AI security analysis failed'}), 500

@app.route('/api/ai/clear-context', methods=['POST'])
@token_required
def ai_clear_context():
    """Clear AI conversation context for current user"""
    try:
        user_id = request.current_user['user_id']
        ai_assistant.clear_context(user_id)
        
        return jsonify({
            'success': True,
            'message': 'Conversation context cleared successfully'
        })
        
    except Exception as e:
        logger.error(f"AI clear context error: {e}")
        return jsonify({'error': 'Failed to clear context'}), 500

@app.route('/api/ai/status', methods=['GET'])
@token_required
def ai_status():
    """Get AI assistant status and capabilities"""
    try:
        user_id = request.current_user['user_id']
        
        # Check rate limit status
        now = datetime.now()
        user_requests = ai_assistant.rate_limit_cache.get(user_id, [])
        user_requests = [req_time for req_time in user_requests if now - req_time < timedelta(hours=1)]
        
        # Check context
        context_count = len(ai_assistant.context_memory.get(user_id, []))
        
        return jsonify({
            'success': True,
            'status': 'operational',
            'assistant_name': 'NAVCIS',
            'full_name': 'Narayan AI Virtual Crime Investigation System',
            'capabilities': [
                'Digital Evidence Analysis',
                'Security Threat Assessment', 
                'Investigation Guidance',
                'System Support',
                'Case Management',
                'Legal Compliance'
            ],
            'rate_limit': {
                'requests_used': len(user_requests),
                'requests_remaining': max(0, 50 - len(user_requests)),
                'reset_time': (now + timedelta(hours=1)).isoformat()
            },
            'context': {
                'conversations_stored': context_count,
                'max_conversations': 5
            },
            'version': '2.0.0',
            'last_updated': datetime.now().isoformat()
        })
        
    except Exception as e:
        logger.error(f"AI status error: {e}")
        return jsonify({'error': 'Failed to get AI status'}), 500

@app.route('/api/ai/help', methods=['GET'])
@token_required
def ai_help():
    """Get AI assistant help and usage guide"""
    try:
        return jsonify({
            'success': True,
            'help': {
                'overview': 'NAVCIS is your AI assistant for digital evidence management and cybercrime investigation.',
                'commands': {
                    'General Chat': 'Ask any question about cybercrime investigation, evidence analysis, or system usage',
                    'Evidence Analysis': 'Use "Analyze Evidence" button on evidence items for detailed forensic insights',
                    'Security Analysis': 'Use Security Monitor for threat assessment and recommendations',
                    'Clear Context': 'Reset conversation history with the clear context option'
                },
                'capabilities': [
                    'Digital forensics guidance',
                    'Legal procedure assistance', 
                    'Security threat analysis',
                    'Evidence classification',
                    'Investigation strategy',
                    'System troubleshooting'
                ],
                'tips': [
                    'Be specific in your questions for better responses',
                    'Ask about evidence types, investigation techniques, or legal procedures',
                    'Use the context - NAVCIS remembers your recent conversation',
                    'Clear context periodically for fresh conversations'
                ],
                'examples': [
                    'How should I analyze this digital image evidence?',
                    'What are the legal requirements for evidence chain of custody?',
                    'How can I detect if this file has been tampered with?',
                    'What investigation steps should I take for this cybercrime case?'
                ]
            }
        })
        
    except Exception as e:
        logger.error(f"AI help error: {e}")
        return jsonify({'error': 'Failed to get AI help'}), 500

# ==================== FRONTEND ROUTES ====================

@app.route('/')
def index():
    """Serve the main frontend application"""
    return render_template('index.html')

@app.route('/login.html')
def login_page():
    """Serve the login page"""
    return render_template('login.html')

@app.route('/register.html')
def register_page():
    """Serve the registration page"""
    return render_template('register.html')

@app.route('/styles.css')
def styles():
    """Serve CSS styles"""
    return send_from_directory('../frontend', 'styles.css')

@app.route('/script.js')
def script():
    """Serve JavaScript"""
    return send_from_directory('../frontend', 'script.js')

@app.route('/favicon.ico')
def favicon():
    """Handle favicon requests"""
    return '', 404

# ==================== AUTHENTICATION ROUTES ====================

@app.route('/api/auth/register', methods=['POST'])
def register():
    """User registration endpoint"""
    try:
        data = request.get_json()
        
        result = auth_system.register_user(data)
        
        if result['success']:
            # Create audit log
            create_audit_log(
                action="USER_REGISTRATION",
                details=f"New user registered: {data.get('username')}",
                user_agent=request.headers.get('User-Agent'),
                ip_address=request.remote_addr,
                success=True
            )
            
            return jsonify(result)
        else:
            return jsonify(result), 400
            
    except Exception as e:
        logger.error(f"Registration error: {e}")
        return jsonify({'error': 'Registration failed'}), 500

@app.route('/api/auth/login', methods=['POST'])
def api_login():
    """User login endpoint"""
    try:
        data = request.get_json()
        username = data.get('username')
        password = data.get('password')
        
        if not username or not password:
            return jsonify({'error': 'Username and password required'}), 400
        
        result = auth_system.authenticate_user(
            username, 
            password, 
            ip_address=request.remote_addr,
            user_agent=request.headers.get('User-Agent')
        )
        
        if result['success']:
            # Create advanced audit log
            advanced_audit.create_advanced_audit_log(
                action="USER_LOGIN",
                details=f"User {username} logged in successfully",
                user_agent=request.headers.get('User-Agent'),
                ip_address=request.remote_addr,
                success=True,
                metadata={
                    'user_role': result['user']['role'],
                    'login_method': 'password',
                    'session_started': datetime.now().isoformat()
                }
            )
            
            return jsonify({
                'success': True,
                'token': result['token'],
                'user': result['user'],
                'permissions': auth_system.get_user_permissions(result['user']['role'])
            })
        else:
            # Create advanced audit log for failed login
            advanced_audit.create_advanced_audit_log(
                action="USER_LOGIN_FAILED",
                details=f"Failed login attempt for {username}: {result['message']}",
                user_agent=request.headers.get('User-Agent'),
                ip_address=request.remote_addr,
                success=False,
                error_message=result['message'],
                metadata={
                    'attempted_username': username,
                    'failure_reason': result['message'],
                    'threat_detected': True
                }
            )
            
            return jsonify({'error': result['message']}), 401
            
    except Exception as e:
        logger.error(f"Login error: {e}")
        return jsonify({'error': 'Login failed'}), 500

@app.route('/api/auth/logout', methods=['POST'])
@token_required
def logout():
    """User logout endpoint"""
    try:
        token = request.headers.get('Authorization')
        if token.startswith('Bearer '):
            token = token[7:]
        
        auth_system.logout_user(token)
        
        # Create audit log
        create_audit_log(
            action="USER_LOGOUT",
            details=f"User {request.current_user['username']} logged out",
            user_agent=request.headers.get('User-Agent'),
            ip_address=request.remote_addr,
            success=True
        )
        
        return jsonify({'message': 'Logged out successfully'})
        
    except Exception as e:
        logger.error(f"Logout error: {e}")
        return jsonify({'error': 'Logout failed'}), 500

@app.route('/api/auth/profile', methods=['GET'])
@token_required
def get_profile():
    """Get current user profile"""
    try:
        user_data = request.current_user
        permissions = auth_system.get_user_permissions(user_data['role'])
        
        return jsonify({
            'user': user_data,
            'permissions': permissions
        })
        
    except Exception as e:
        logger.error(f"Get profile error: {e}")
        return jsonify({'error': 'Failed to get profile'}), 500

# ==================== CASE MANAGEMENT ROUTES ====================

@app.route('/api/cases', methods=['POST'])
@token_required
@require_permission('create_case')
def create_case():
    """Create a new case"""
    try:
        data = request.get_json()
        
        required_fields = ['title', 'type']
        for field in required_fields:
            if not data.get(field):
                return jsonify({'error': f'{field} is required'}), 400
        
        result = auth_system.create_case(request.current_user['user_id'], data)
        
        if result['success']:
            # Create advanced audit log
            advanced_audit.create_advanced_audit_log(
                action="CASE_CREATED",
                details=f"Case {result['case_number']} created by {request.current_user['username']}",
                case_id=result['case_id'],
                user_agent=request.headers.get('User-Agent'),
                ip_address=request.remote_addr,
                success=True,
                metadata={
                    'case_type': data.get('type'),
                    'case_title': data.get('title'),
                    'priority': data.get('priority', 'MEDIUM'),
                    'created_by_role': request.current_user['role']
                }
            )
            
            return jsonify(result)
        else:
            return jsonify(result), 400
            
    except Exception as e:
        logger.error(f"Create case error: {e}")
        return jsonify({'error': 'Failed to create case'}), 500

@app.route('/api/cases', methods=['GET'])
@token_required
@require_permission('view_own_cases')
def get_cases():
    """Get cases accessible to user"""
    try:
        conn = sqlite3.connect(app.config['DATABASE_PATH'], timeout=30.0)
        cursor = conn.cursor()
        
        user_id = request.current_user['user_id']
        role = request.current_user['role']
        
        # Create audit log for case viewing
        advanced_audit.create_advanced_audit_log(
            action="CASES_VIEWED",
            details=f"User {request.current_user['username']} viewed cases list",
            user_agent=request.headers.get('User-Agent'),
            ip_address=request.remote_addr,
            success=True,
            metadata={
                'user_role': role,
                'view_type': 'cases_list'
            }
        )
        
        if role in ['SYSTEM_ADMIN', 'LEGAL_AUTHORITY']:
            # Can view all cases
            cursor.execute('''
                SELECT c.*, u.full_name as creator_name 
                FROM user_cases c 
                LEFT JOIN auth_users u ON c.user_id = u.user_id
                ORDER BY c.created_at DESC
            ''')
        else:
            # Can view own cases and cases with access
            cursor.execute('''
                SELECT c.*, u.full_name as creator_name 
                FROM user_cases c 
                LEFT JOIN auth_users u ON c.user_id = u.user_id
                LEFT JOIN case_access ca ON c.case_id = ca.case_id
                WHERE c.user_id = ? OR ca.user_id = ?
                ORDER BY c.created_at DESC
            ''', (user_id, user_id))
        
        cases = cursor.fetchall()
        conn.close()
        
        # Map the actual database columns to the expected output format
        columns = ['case_id', 'case_number', 'user_id', 'case_title', 'case_description', 
                  'incident_date', 'location', 'case_type', 'priority', 'status', 
                  'created_at', 'updated_at', 'assigned_investigator', 'creator_name']
        
        cases_list = []
        for case in cases:
            case_dict = dict(zip(columns, case))
            # Format the case for frontend compatibility
            formatted_case = {
                'case_id': case_dict['case_id'],
                'case_number': case_dict['case_number'],
                'case_title': case_dict['case_title'],
                'title': case_dict['case_title'],  # Alias for compatibility
                'case_description': case_dict['case_description'],
                'description': case_dict['case_description'],  # Alias for compatibility
                'case_type': case_dict['case_type'],
                'type': case_dict['case_type'],  # Alias for compatibility
                'priority': case_dict['priority'],
                'status': case_dict['status'],
                'location': case_dict['location'],
                'incident_date': case_dict['incident_date'],
                'created_at': case_dict['created_at'],
                'updated_at': case_dict['updated_at'],
                'assigned_investigator': case_dict['assigned_investigator'],
                'creator_name': case_dict['creator_name'],
                'user_id': case_dict['user_id']
            }
            cases_list.append(formatted_case)

        return jsonify({
            'cases': cases_list,
            'pagination': {
                'total': len(cases_list),
                'page': 1,
                'per_page': len(cases_list),
                'pages': 1
            }
        })
        
    except Exception as e:
        logger.error(f"Get cases error: {e}")
        return jsonify({'error': 'Failed to get cases'}), 500

@app.route('/api/cases/<case_number>/evidence', methods=['GET'])
@token_required
@require_permission('view_evidence')
def get_case_evidence(case_number):
    """Get evidence for a specific case"""
    try:
        conn = sqlite3.connect(app.config['DATABASE_PATH'], timeout=30.0)
        cursor = conn.cursor()
        
        # Create audit log for case evidence viewing
        advanced_audit.create_advanced_audit_log(
            action="CASE_EVIDENCE_VIEWED",
            details=f"User {request.current_user['username']} viewed evidence for case {case_number}",
            case_id=case_number,
            user_agent=request.headers.get('User-Agent'),
            ip_address=request.remote_addr,
            success=True,
            metadata={
                'case_number': case_number,
                'view_type': 'case_evidence'
            }
        )
        
        # Get evidence for the case
        cursor.execute('''
            SELECT e.evidence_id, e.evidence_type, e.file_path, e.file_hash, e.file_size,
                   e.upload_timestamp, e.uploaded_by, e.location, e.description, e.is_verified,
                   e.case_number, u.full_name as uploader_name
            FROM evidence_metadata e
            LEFT JOIN auth_users u ON e.uploaded_by = u.user_id
            WHERE e.case_number = ?
            ORDER BY e.upload_timestamp DESC
        ''', (case_number,))
        
        evidence = cursor.fetchall()
        conn.close()
        
        columns = ['evidence_id', 'evidence_type', 'file_path', 'file_hash', 'file_size',
                  'upload_timestamp', 'uploaded_by', 'location', 'description', 'is_verified',
                  'case_number', 'uploader_name']
        
        evidence_list = [dict(zip(columns, ev)) for ev in evidence]
        
        return jsonify({
            'evidence': evidence_list,
            'pagination': {
                'total': len(evidence_list),
                'page': 1,
                'per_page': len(evidence_list),
                'pages': 1
            }
        })
        
    except Exception as e:
        logger.error(f"Get case evidence error: {e}")
        return jsonify({'error': 'Failed to get case evidence'}), 500

# ==================== CITIZEN CASE REQUEST ROUTES ====================

@app.route('/api/citizen/request-case', methods=['POST'])
@token_required
def citizen_request_case():
    """Submit a new case request from citizen"""
    try:
        data = request.get_json()
        
        # Validate required fields
        required_fields = ['case_title', 'case_description', 'case_type']
        for field in required_fields:
            if not data.get(field):
                return jsonify({'error': f'{field} is required'}), 400
        
        # Only allow CITIZEN role or SYSTEM_ADMIN for testing
        if hasattr(request, 'current_user') and request.current_user.get('role') not in ['CITIZEN', 'SYSTEM_ADMIN']:
            return jsonify({'error': 'Only citizens can submit case requests'}), 403
        
        user_id = getattr(request, 'current_user', {}).get('user_id', 'test_user')
        
        # Generate unique request ID
        request_id = str(uuid.uuid4())
        
        # Create case request
        conn = sqlite3.connect(app.config['DATABASE_PATH'])
        cursor = conn.cursor()
        
        cursor.execute('''
            INSERT INTO citizen_case_requests (
                request_id, citizen_id, case_title, case_description, incident_date, location,
                case_type, priority, urgency_level, contact_phone, contact_email,
                evidence_description, request_status, submitted_at, additional_info
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'PENDING', ?, ?)
        ''', (
            request_id,
            user_id,
            data.get('case_title'),
            data.get('case_description'),
            data.get('incident_date'),
            data.get('location'),
            data.get('case_type'),
            data.get('priority', 'MEDIUM'),
            data.get('urgency_level', 'NORMAL'),
            data.get('contact_phone'),
            data.get('contact_email'),
            data.get('evidence_description'),
            datetime.now().isoformat(),
            data.get('additional_info')
        ))
        
        conn.commit()
        conn.close()
        
        # Create audit log
        advanced_audit.create_advanced_audit_log(
            action="CITIZEN_CASE_REQUEST_SUBMITTED",
            details=f"Case request submitted: {data.get('case_title')}",
            user_agent=request.headers.get('User-Agent'),
            ip_address=request.remote_addr,
            success=True,
            metadata={
                'request_id': request_id,
                'case_type': data.get('case_type'),
                'priority': data.get('priority', 'MEDIUM'),
                'urgency_level': data.get('urgency_level', 'NORMAL')
            }
        )
        
        return jsonify({
            'success': True,
            'request_id': request_id,
            'message': 'Case request submitted successfully',
            'status': 'PENDING'
        })
        
    except Exception as e:
        logger.error(f"Citizen case request error: {e}")
        return jsonify({'error': 'Failed to submit case request'}), 500

@app.route('/api/citizen/my-requests', methods=['GET'])
@token_required
def get_citizen_requests():
    """Get current citizen's case requests"""
    try:
        user_id = getattr(request, 'current_user', {}).get('user_id', 'test_user')
        
        conn = sqlite3.connect(app.config['DATABASE_PATH'])
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT cr.*, u.full_name as reviewed_by_name
            FROM citizen_case_requests cr
            LEFT JOIN auth_users u ON cr.reviewed_by = u.user_id
            WHERE cr.citizen_id = ?
            ORDER BY cr.submitted_at DESC
        ''', (user_id,))
        
        requests = cursor.fetchall()
        conn.close()
        
        columns = ['request_id', 'citizen_id', 'case_title', 'case_description', 'incident_date',
                  'location', 'case_type', 'priority', 'urgency_level', 'contact_phone',
                  'contact_email', 'evidence_description', 'request_status', 'submitted_at',
                  'reviewed_at', 'reviewed_by', 'admin_comments', 'rejection_reason',
                  'approved_case_id', 'approved_case_number', 'additional_info', 'reviewed_by_name']
        
        requests_list = [dict(zip(columns, req)) for req in requests]
        
        return jsonify({
            'requests': requests_list,
            'total': len(requests_list)
        })
        
    except Exception as e:
        logger.error(f"Get citizen requests error: {e}")
        return jsonify({'error': 'Failed to get requests'}), 500

@app.route('/api/admin/case-requests', methods=['GET'])
@token_required
@require_role('SYSTEM_ADMIN')
def admin_get_case_requests():
    """Get all case requests for admin review"""
    try:
        status = request.args.get('status', 'PENDING')
        
        conn = sqlite3.connect(app.config['DATABASE_PATH'])
        cursor = conn.cursor()
        
        if status == 'ALL':
            cursor.execute('''
                SELECT cr.*, u.full_name as citizen_name, u.email as citizen_email,
                       r.full_name as reviewed_by_name
                FROM citizen_case_requests cr
                LEFT JOIN auth_users u ON cr.citizen_id = u.user_id
                LEFT JOIN auth_users r ON cr.reviewed_by = r.user_id
                ORDER BY cr.submitted_at DESC
            ''')
        else:
            cursor.execute('''
                SELECT cr.*, u.full_name as citizen_name, u.email as citizen_email,
                       r.full_name as reviewed_by_name
                FROM citizen_case_requests cr
                LEFT JOIN auth_users u ON cr.citizen_id = u.user_id
                LEFT JOIN auth_users r ON cr.reviewed_by = r.user_id
                WHERE cr.request_status = ?
                ORDER BY cr.submitted_at DESC
            ''', (status,))
        
        requests = cursor.fetchall()
        conn.close()
        
        columns = ['request_id', 'citizen_id', 'case_title', 'case_description', 'incident_date',
                  'location', 'case_type', 'priority', 'urgency_level', 'contact_phone',
                  'contact_email', 'evidence_description', 'request_status', 'submitted_at',
                  'reviewed_at', 'reviewed_by', 'admin_comments', 'rejection_reason',
                  'approved_case_id', 'approved_case_number', 'additional_info', 
                  'citizen_name', 'citizen_email', 'reviewed_by_name']
        
        requests_list = [dict(zip(columns, req)) for req in requests]
        
        return jsonify({
            'requests': requests_list,
            'total': len(requests_list),
            'filter_status': status
        })
        
    except Exception as e:
        logger.error(f"Admin get case requests error: {e}")
        return jsonify({'error': 'Failed to get case requests'}), 500

@app.route('/api/admin/case-requests/<request_id>/approve', methods=['POST'])
@token_required
@require_role('SYSTEM_ADMIN')
def admin_approve_case_request(request_id):
    """Approve a citizen case request"""
    try:
        data = request.get_json()
        admin_comments = data.get('admin_comments', '')
        
        conn = sqlite3.connect(app.config['DATABASE_PATH'])
        cursor = conn.cursor()
        
        # Get request details
        cursor.execute('''
            SELECT * FROM citizen_case_requests WHERE request_id = ?
        ''', (request_id,))
        
        request_data = cursor.fetchone()
        if not request_data:
            conn.close()
            return jsonify({'error': 'Request not found'}), 404
        
        # Create the actual case
        case_id = str(uuid.uuid4())
        case_number = f"REQ-{datetime.now().strftime('%Y%m%d')}-{str(uuid.uuid4())[:8].upper()}"
        
        cursor.execute('''
            INSERT INTO user_cases (
                case_id, case_number, user_id, case_title, case_description,
                incident_date, location, case_type, priority, status, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'ACTIVE', ?)
        ''', (
            case_id,
            case_number,
            request_data[1],  # citizen_id
            request_data[2],  # case_title
            request_data[3],  # case_description
            request_data[4],  # incident_date
            request_data[5],  # location
            request_data[6],  # case_type
            request_data[7],  # priority
            datetime.now().isoformat()
        ))
        
        # Update request status
        cursor.execute('''
            UPDATE citizen_case_requests 
            SET request_status = 'APPROVED', 
                reviewed_at = ?, 
                reviewed_by = ?, 
                admin_comments = ?,
                approved_case_id = ?,
                approved_case_number = ?
            WHERE request_id = ?
        ''', (
            datetime.now().isoformat(),
            getattr(request, 'current_user', {}).get('user_id', 'admin'),
            admin_comments,
            case_id,
            case_number,
            request_id
        ))
        
        conn.commit()
        conn.close()
        
        # Create audit log
        advanced_audit.create_advanced_audit_log(
            action="CASE_REQUEST_APPROVED",
            details=f"Case request {request_id} approved and case {case_number} created",
            case_id=case_id,
            user_agent=request.headers.get('User-Agent'),
            ip_address=request.remote_addr,
            success=True,
            metadata={
                'request_id': request_id,
                'case_number': case_number,
                'admin_comments': admin_comments
            }
        )
        
        return jsonify({
            'success': True,
            'message': 'Case request approved successfully',
            'case_id': case_id,
            'case_number': case_number
        })
        
    except Exception as e:
        logger.error(f"Admin approve case request error: {e}")
        return jsonify({'error': 'Failed to approve case request'}), 500

@app.route('/api/admin/case-requests/<request_id>/reject', methods=['POST'])
@token_required
@require_role('SYSTEM_ADMIN')
def admin_reject_case_request(request_id):
    """Reject a citizen case request"""
    try:
        data = request.get_json()
        rejection_reason = data.get('rejection_reason', '')
        admin_comments = data.get('admin_comments', '')
        
        if not rejection_reason:
            return jsonify({'error': 'Rejection reason is required'}), 400
        
        conn = sqlite3.connect(app.config['DATABASE_PATH'])
        cursor = conn.cursor()
        
        # Update request status
        cursor.execute('''
            UPDATE citizen_case_requests 
            SET request_status = 'REJECTED', 
                reviewed_at = ?, 
                reviewed_by = ?, 
                admin_comments = ?,
                rejection_reason = ?
            WHERE request_id = ?
        ''', (
            datetime.now().isoformat(),
            getattr(request, 'current_user', {}).get('user_id', 'admin'),
            admin_comments,
            rejection_reason,
            request_id
        ))
        
        if cursor.rowcount == 0:
            conn.close()
            return jsonify({'error': 'Request not found'}), 404
        
        conn.commit()
        conn.close()
        
        # Create audit log
        advanced_audit.create_advanced_audit_log(
            action="CASE_REQUEST_REJECTED",
            details=f"Case request {request_id} rejected",
            user_agent=request.headers.get('User-Agent'),
            ip_address=request.remote_addr,
            success=True,
            metadata={
                'request_id': request_id,
                'rejection_reason': rejection_reason,
                'admin_comments': admin_comments
            }
        )
        
        return jsonify({
            'success': True,
            'message': 'Case request rejected successfully'
        })
        
    except Exception as e:
        logger.error(f"Admin reject case request error: {e}")
        return jsonify({'error': 'Failed to reject case request'}), 500

# ==================== EVIDENCE MANAGEMENT ROUTES ====================

@app.route('/api/upload', methods=['POST'])
@token_required
@require_permission('upload_evidence')
def upload_evidence():
    """Upload evidence file"""
    try:
        if 'file' not in request.files:
            return jsonify({'error': 'No file provided'}), 400
        
        file = request.files['file']
        if file.filename == '':
            return jsonify({'error': 'No file selected'}), 400
        
        # Get form data
        case_number = request.form.get('case_number')
        evidence_type = request.form.get('evidence_type')
        location = request.form.get('location', '')
        description = request.form.get('description', '')
        
        if not case_number or not evidence_type:
            return jsonify({'error': 'Case number and evidence type are required'}), 400
        
        # Verify case exists and user has access
        conn = sqlite3.connect(app.config['DATABASE_PATH'])
        cursor = conn.cursor()
        
        user_id = request.current_user['user_id']
        role = request.current_user['role']
        
        cursor.execute('SELECT case_id FROM user_cases WHERE case_number = ?', (case_number,))
        case_result = cursor.fetchone()
        
        if not case_result:
            conn.close()
            return jsonify({'error': 'Case not found'}), 404
        
        case_id = case_result[0]
        
        # Check file size
        if len(file.read()) > app.config['MAX_FILE_SIZE']:
            return jsonify({'error': 'File too large'}), 400
        
        file.seek(0)  # Reset file pointer
        
        # Create upload directory if it doesn't exist
        os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
        
        # Generate unique filename
        evidence_id = str(uuid.uuid4())
        filename = secure_filename(file.filename)
        file_path = os.path.join(app.config['UPLOAD_FOLDER'], f"{evidence_id}_{filename}")
        
        # Save file
        file.save(file_path)
        
        # Calculate hash
        file_hash = calculate_file_hash(file_path)
        file_size = os.path.getsize(file_path)
        
        # Encrypt file
        encrypted_path = encrypt_file(file_path)
        
        # Upload to blockchain
        blockchain_success = False
        blockchain_tx_hash = None
        blockchain_error = None
        
        try:
            # Create metadata for blockchain
            blockchain_metadata = json.dumps({
                'filename': filename,
                'evidence_type': evidence_type,
                'location': location,
                'description': description,
                'uploader': user_id,
                'timestamp': datetime.now().isoformat()
            })
            
            # Upload to blockchain
            blockchain_success, blockchain_result = upload_evidence_to_blockchain(
                evidence_hash=file_hash,
                metadata=blockchain_metadata,
                case_number=case_number,
                location=location,
                evidence_type=evidence_type
            )
            
            if blockchain_success:
                blockchain_tx_hash = blockchain_result.get('tx_hash') if isinstance(blockchain_result, dict) else None
                logger.info(f"✅ Evidence uploaded to blockchain: {blockchain_tx_hash}")
            else:
                blockchain_error = blockchain_result
                logger.error(f"❌ Blockchain upload failed: {blockchain_error}")
                
        except Exception as e:
            blockchain_error = str(e)
            logger.error(f"❌ Blockchain upload error: {e}")
        
        # Store metadata (whether blockchain upload succeeded or not)
        cursor.execute('''
            INSERT INTO evidence_metadata (evidence_id, case_id, case_number, evidence_type, 
                                         file_path, file_hash, file_size, upload_timestamp, 
                                         uploaded_by, location, description, encrypted_path,
                                         blockchain_hash, blockchain_tx_hash)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (evidence_id, case_id, case_number, evidence_type, file_path, file_hash, 
              file_size, datetime.now().isoformat(), user_id, location, description, encrypted_path,
              file_hash, blockchain_tx_hash or 'failed'))
        
        conn.commit()
        conn.close()
        
        # Create advanced audit log
        advanced_audit.create_advanced_audit_log(
            action="EVIDENCE_UPLOADED",
            details=f"Evidence {filename} uploaded to case {case_number}",
            evidence_id=evidence_id,
            case_id=case_id,
            user_agent=request.headers.get('User-Agent'),
            ip_address=request.remote_addr,
            success=True,
            metadata={
                'file_size': file_size,
                'file_hash': file_hash,
                'evidence_type': evidence_type,
                'location': location,
                'encrypted': True,
                'blockchain_success': blockchain_success,
                'blockchain_tx_hash': blockchain_tx_hash,
                'blockchain_error': blockchain_error
            }
        )
        
        response_data = {
            'success': True,
            'evidence_id': evidence_id,
            'file_hash': file_hash,
            'message': 'Evidence uploaded successfully',
            'blockchain_integrated': blockchain_success,
            'blockchain_tx_hash': blockchain_tx_hash
        }
        
        if blockchain_error:
            response_data['blockchain_error'] = blockchain_error
        
        return jsonify(response_data)
        
    except Exception as e:
        logger.error(f"Upload error: {e}")
        return jsonify({'error': 'Upload failed'}), 500

@app.route('/api/evidence', methods=['GET'])
@token_required
@require_permission('view_evidence')
def get_evidence():
    """Get all evidence accessible to user"""
    try:
        conn = sqlite3.connect(app.config['DATABASE_PATH'], timeout=30.0)
        cursor = conn.cursor()
        
        user_id = request.current_user['user_id']
        role = request.current_user['role']
        
        # Create audit log for evidence viewing
        advanced_audit.create_advanced_audit_log(
            action="EVIDENCE_VIEWED",
            details=f"User {request.current_user['username']} viewed evidence list",
            user_agent=request.headers.get('User-Agent'),
            ip_address=request.remote_addr,
            success=True,
            metadata={
                'user_role': role,
                'view_type': 'evidence_list',
                'access_level': 'all' if role in ['SYSTEM_ADMIN', 'INVESTIGATOR', 'LEGAL_AUTHORITY'] else 'restricted'
            }
        )
        
        if role in ['SYSTEM_ADMIN', 'INVESTIGATOR', 'LEGAL_AUTHORITY']:
            # Can view all evidence
            cursor.execute('''
                SELECT e.evidence_id, e.evidence_type, e.file_path, e.file_hash, e.file_size,
                       e.upload_timestamp, e.uploaded_by, e.location, e.description, e.is_verified,
                       e.case_number, c.case_title, u.full_name as uploader_name, e.blockchain_tx_hash
                FROM evidence_metadata e
                LEFT JOIN user_cases c ON e.case_id = c.case_id
                LEFT JOIN auth_users u ON e.uploaded_by = u.user_id
                ORDER BY e.evidence_id DESC
            ''')
        else:
            # Can only view evidence from own cases or cases with access
            cursor.execute('''
                SELECT e.evidence_id, e.evidence_type, e.file_path, e.file_hash, e.file_size,
                       e.upload_timestamp, e.uploaded_by, e.location, e.description, e.is_verified,
                       e.case_number, c.case_title, u.full_name as uploader_name, e.blockchain_tx_hash
                FROM evidence_metadata e
                LEFT JOIN user_cases c ON e.case_id = c.case_id
                LEFT JOIN auth_users u ON e.uploaded_by = u.user_id
                LEFT JOIN case_access ca ON c.case_id = ca.case_id
                WHERE c.user_id = ? OR ca.user_id = ?
                ORDER BY e.evidence_id DESC
            ''', (user_id, user_id))
        
        evidence = cursor.fetchall()
        conn.close()
        
        columns = ['evidence_id', 'evidence_type', 'file_path', 'file_hash', 'file_size',
                  'upload_timestamp', 'uploaded_by', 'location', 'description', 'is_verified',
                  'case_number', 'case_title', 'uploader_name', 'blockchain_tx_hash']
        
        evidence_list = []
        for ev in evidence:
            evidence_data = dict(zip(columns, ev))
            
            # Add blockchain verification status
            evidence_data['blockchain_verified'] = bool(evidence_data.get('blockchain_tx_hash'))
            if evidence_data.get('blockchain_tx_hash'):
                evidence_data['blockchain_explorer_url'] = f"http://localhost:8545/tx/{evidence_data['blockchain_tx_hash']}"
            
            # Add file info
            evidence_data['file_name'] = evidence_data['file_path'].split('/')[-1] if evidence_data['file_path'] else 'Unknown'
            evidence_data['file_size_formatted'] = format_file_size(evidence_data['file_size']) if evidence_data['file_size'] else 'Unknown'
            evidence_data['upload_date_formatted'] = evidence_data['upload_timestamp']
            
            evidence_list.append(evidence_data)
        
        return jsonify({
            'evidence': evidence_list,
            'pagination': {
                'total': len(evidence_list),
                'page': 1,
                'per_page': len(evidence_list),
                'pages': 1
            }
        })
        
    except Exception as e:
        logger.error(f"Get evidence error: {e}")
        return jsonify({'error': 'Failed to get evidence'}), 500

@app.route('/api/evidence/<evidence_id>', methods=['GET'])
@token_required
@require_permission('view_evidence')
def get_evidence_by_id(evidence_id):
    """Get specific evidence by ID"""
    try:
        conn = sqlite3.connect(app.config['DATABASE_PATH'], timeout=30.0)
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT e.evidence_id, e.evidence_type, e.file_path, e.file_hash, e.file_size,
                   e.upload_timestamp, e.uploaded_by, e.location, e.description, e.is_verified,
                   e.case_number, c.case_title, u.full_name as uploader_name, e.blockchain_tx_hash
            FROM evidence_metadata e
            LEFT JOIN user_cases c ON e.case_id = c.case_id
            LEFT JOIN auth_users u ON e.uploaded_by = u.user_id
            WHERE e.evidence_id = ?
        ''', (evidence_id,))
        
        evidence = cursor.fetchone()
        conn.close()
        
        if not evidence:
            # Create audit log for failed evidence access
            advanced_audit.create_advanced_audit_log(
                action="EVIDENCE_VIEW_FAILED",
                details=f"User {request.current_user['username']} attempted to view non-existent evidence {evidence_id}",
                evidence_id=evidence_id,
                user_agent=request.headers.get('User-Agent'),
                ip_address=request.remote_addr,
                success=False,
                error_message="Evidence not found"
            )
            return jsonify({'error': 'Evidence not found'}), 404
        
        # Create audit log for successful evidence viewing
        advanced_audit.create_advanced_audit_log(
            action="EVIDENCE_VIEWED",
            details=f"User {request.current_user['username']} viewed evidence {evidence_id}",
            evidence_id=evidence_id,
            user_agent=request.headers.get('User-Agent'),
            ip_address=request.remote_addr,
            success=True,
            metadata={
                'evidence_type': evidence[1],
                'case_number': evidence[10],
                'view_type': 'evidence_detail'
            }
        )
        
        columns = ['evidence_id', 'evidence_type', 'file_path', 'file_hash', 'file_size',
                  'upload_timestamp', 'uploaded_by', 'location', 'description', 'is_verified',
                  'case_number', 'case_title', 'uploader_name', 'blockchain_tx_hash']
        
        evidence_dict = dict(zip(columns, evidence))
        
        # Add blockchain verification status
        evidence_dict['blockchain_verified'] = bool(evidence_dict.get('blockchain_tx_hash'))
        if evidence_dict.get('blockchain_tx_hash'):
            evidence_dict['blockchain_explorer_url'] = f"http://localhost:8545/tx/{evidence_dict['blockchain_tx_hash']}"
        
        # Add file info
        evidence_dict['file_name'] = evidence_dict['file_path'].split('/')[-1] if evidence_dict['file_path'] else 'Unknown'
        evidence_dict['file_size_formatted'] = format_file_size(evidence_dict['file_size']) if evidence_dict['file_size'] else 'Unknown'
        evidence_dict['upload_date_formatted'] = evidence_dict['upload_timestamp']
        
        return jsonify({'evidence': evidence_dict})
        
    except Exception as e:
        logger.error(f"Get evidence by ID error: {e}")
        return jsonify({'error': 'Failed to get evidence'}), 500

@app.route('/api/evidence/<evidence_id>/store-blockchain', methods=['POST'])
@token_required
@require_permission('upload_evidence')
def store_evidence_in_blockchain(evidence_id):
    """Store existing evidence in blockchain"""
    try:
        # Get evidence metadata
        conn = sqlite3.connect(app.config['DATABASE_PATH'])
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT evidence_id, case_number, evidence_type, file_hash, file_size, 
                   location, description, uploaded_by
            FROM evidence_metadata WHERE evidence_id = ?
        ''', (evidence_id,))
        
        row = cursor.fetchone()
        if not row:
            conn.close()
            return jsonify({'error': 'Evidence not found'}), 404
        
        evidence_data = {
            'evidence_id': row[0],
            'case_number': row[1], 
            'evidence_type': row[2],
            'file_hash': row[3],
            'file_size': row[4],
            'location': row[5],
            'description': row[6],
            'uploaded_by': row[7]
        }
        
        # Check permissions - only uploader or admin can store in blockchain
        user_id = request.current_user['user_id']
        role = request.current_user['role']
        
        if role not in ['SYSTEM_ADMIN', 'INVESTIGATOR'] and evidence_data['uploaded_by'] != user_id:
            conn.close()
            return jsonify({'error': 'Access denied to store this evidence in blockchain'}), 403
        
        # Prepare metadata for blockchain
        metadata = json.dumps({
            'evidence_id': evidence_data['evidence_id'],
            'description': evidence_data['description'],
            'uploaded_by': request.current_user['user_id'],
            'uploaded_by_name': request.current_user['full_name'],
            'file_size': evidence_data['file_size'],
            'timestamp': datetime.now().isoformat(),
            'stored_retroactively': True
        })
        
        # Store in blockchain
        logger.info(f"🔗 Storing existing evidence in blockchain: {evidence_id}")
        success, blockchain_result = upload_evidence_to_blockchain(
            evidence_hash=evidence_data['file_hash'],
            metadata=metadata,
            case_number=evidence_data['case_number'],
            location=evidence_data['location'],
            evidence_type=evidence_data['evidence_type']
        )
        
        if not success:
            conn.close()
            return jsonify({'error': f'Failed to store evidence in blockchain: {blockchain_result}'}), 500
        
        # Update database with blockchain info
        cursor.execute('''
            UPDATE evidence_metadata 
            SET blockchain_hash = ?, blockchain_tx_hash = ?
            WHERE evidence_id = ?
        ''', (
            evidence_data['file_hash'],  # blockchain_hash
            blockchain_result.get('tx_hash') if isinstance(blockchain_result, dict) else None,  # blockchain transaction hash
            evidence_id
        ))
        
        conn.commit()
        conn.close()
        
        # Create audit log
        create_audit_log(
            action="EVIDENCE_STORED_BLOCKCHAIN",
            details=f"Evidence stored in blockchain: {evidence_id}",
            evidence_id=evidence_id,
            user_agent=request.headers.get('User-Agent'),
            ip_address=request.remote_addr,
            success=True
        )
        
        logger.info(f"✅ Evidence stored in blockchain successfully: {evidence_id}")
        
        return jsonify({
            'success': True,
            'message': 'Evidence stored in blockchain successfully',
            'blockchain_tx_hash': blockchain_result.get('tx_hash') if isinstance(blockchain_result, dict) else None,
            'blockchain_block': blockchain_result.get('block_number') if isinstance(blockchain_result, dict) else None,
            'gas_used': blockchain_result.get('gas_used') if isinstance(blockchain_result, dict) else None
        })
        
    except Exception as e:
        logger.error(f"Store evidence in blockchain error: {e}")
        return jsonify({'error': f'Failed to store evidence in blockchain: {str(e)}'}), 500

@app.route('/api/evidence/<evidence_id>/download', methods=['GET'])
@token_required
@require_permission('download_evidence')
def download_evidence(evidence_id):
    """Download evidence file (decrypt and return)"""
    try:
        conn = sqlite3.connect(app.config['DATABASE_PATH'])
        cursor = conn.cursor()
        
        # Get evidence metadata
        cursor.execute('''
            SELECT file_path, uploaded_by, case_number, evidence_type, file_hash, encrypted_path
            FROM evidence_metadata WHERE evidence_id = ?
        ''', (evidence_id,))
        
        row = cursor.fetchone()
        conn.close()
        
        if not row:
            return jsonify({'error': 'Evidence not found'}), 404
        
        file_path, uploaded_by, case_number, evidence_type, file_hash, encrypted_path = row
        
        # Check permissions
        user_id = request.current_user['user_id']
        role = request.current_user['role']
        
        # Only allow download if user has proper access
        if role not in ['SYSTEM_ADMIN', 'INVESTIGATOR', 'LEGAL_AUTHORITY'] and uploaded_by != user_id:
            return jsonify({'error': 'Access denied to download this evidence'}), 403
        
        # Try to find the actual file - prefer encrypted version if available
        actual_file_path = None
        is_encrypted = False
        
        # Check if encrypted file exists
        if encrypted_path and os.path.exists(encrypted_path):
            actual_file_path = encrypted_path
            is_encrypted = True
        elif file_path and os.path.exists(file_path):
            actual_file_path = file_path
            is_encrypted = False
        else:
            # Try common paths
            possible_paths = [
                file_path,
                encrypted_path,
                os.path.join('uploads', os.path.basename(file_path)) if file_path else None,
                os.path.join('uploads', os.path.basename(encrypted_path)) if encrypted_path else None,
                os.path.join('..', 'uploads', os.path.basename(file_path)) if file_path else None,
                os.path.join('..', 'uploads', os.path.basename(encrypted_path)) if encrypted_path else None,
            ]
            
            for path in possible_paths:
                if path and os.path.exists(path):
                    actual_file_path = path
                    is_encrypted = path.endswith('.encrypted')
                    break
        
        if not actual_file_path:
            return jsonify({'error': 'Evidence file not found on disk'}), 404
        
        # Create audit log
        create_audit_log(
            action="EVIDENCE_DOWNLOADED",
            details=f"Evidence downloaded: {evidence_id} from case {case_number}",
            evidence_id=evidence_id,
            user_agent=request.headers.get('User-Agent'),
            ip_address=request.remote_addr,
            success=True
        )
        
        # Determine original filename
        original_filename = os.path.basename(actual_file_path)
        if original_filename.endswith('.encrypted'):
            original_filename = original_filename[:-10]  # Remove .encrypted extension
        
        # Read and process the file
        try:
            if is_encrypted:
                # Try to decrypt the file
                try:
                    with open(actual_file_path, 'rb') as encrypted_file:
                        encrypted_data = encrypted_file.read()
                    
                    decrypted_data = fernet.decrypt(encrypted_data)
                    
                    # Return decrypted file
                    from io import BytesIO
                    return send_file(
                        BytesIO(decrypted_data),
                        as_attachment=True,
                        download_name=original_filename,
                        mimetype='application/octet-stream'
                    )
                    
                except Exception as decrypt_error:
                    logger.error(f"Decryption failed for evidence {evidence_id}: {decrypt_error}")
                    # If decryption fails, try to return the encrypted file as-is
                    return send_file(
                        actual_file_path,
                        as_attachment=True,
                        download_name=f"{original_filename}.encrypted",
                        mimetype='application/octet-stream'
                    )
            else:
                # File is not encrypted, return as-is
                return send_file(
                    actual_file_path,
                    as_attachment=True,
                    download_name=original_filename,
                    mimetype='application/octet-stream'
                )
                
        except Exception as file_error:
            logger.error(f"File access error for evidence {evidence_id}: {file_error}")
            return jsonify({'error': 'Failed to access evidence file'}), 500
        
    except Exception as e:
        logger.error(f"Download evidence error: {e}")
        return jsonify({'error': 'Failed to download evidence'}), 500

@app.route('/api/evidence/<evidence_id>/verify', methods=['POST'])
@token_required
@require_permission('verify_evidence')
def verify_evidence(evidence_id):
    """Verify evidence integrity and authenticity"""
    try:
        data = request.get_json()
        verification_notes = data.get('verification_notes', '')
        
        conn = sqlite3.connect(app.config['DATABASE_PATH'], timeout=30.0)
        cursor = conn.cursor()
        
        # Get evidence metadata
        cursor.execute('''
            SELECT evidence_id, case_number, evidence_type, file_hash, uploaded_by
            FROM evidence_metadata WHERE evidence_id = ?
        ''', (evidence_id,))
        
        evidence = cursor.fetchone()
        if not evidence:
            conn.close()
            return jsonify({'error': 'Evidence not found'}), 404
        
        # Check permissions
        user_id = request.current_user['user_id']
        role = request.current_user['role']
        
        if role not in ['SYSTEM_ADMIN', 'INVESTIGATOR', 'LEGAL_AUTHORITY']:
            conn.close()
            return jsonify({'error': 'Access denied to verify this evidence'}), 403
        
        # Update evidence as verified
        cursor.execute('''
            UPDATE evidence_metadata 
            SET is_verified = 1, verified_by = ?, verified_at = ?
            WHERE evidence_id = ?
        ''', (user_id, datetime.now().isoformat(), evidence_id))
        
        conn.commit()
        conn.close()
        
        # Create audit log
        advanced_audit.create_advanced_audit_log(
            action="EVIDENCE_VERIFIED",
            details=f"Evidence {evidence_id} verified by {request.current_user['username']}",
            evidence_id=evidence_id,
            case_id=evidence[1],
            user_agent=request.headers.get('User-Agent'),
            ip_address=request.remote_addr,
            success=True,
            metadata={
                'evidence_type': evidence[2],
                'case_number': evidence[1],
                'verification_notes': verification_notes,
                'verified_by': request.current_user['username']
            }
        )
        
        # If blockchain verification is also requested
        if data.get('blockchain_verify', False):
            try:
                blockchain_success, blockchain_result = verify_evidence_on_blockchain(evidence_id, verification_notes)
                if blockchain_success:
                    # Update blockchain verification status
                    conn = sqlite3.connect(app.config['DATABASE_PATH'], timeout=30.0)
                    cursor = conn.cursor()
                    cursor.execute('''
                        UPDATE evidence_metadata 
                        SET blockchain_verified = 1, blockchain_verified_at = ?, blockchain_verify_tx = ?
                        WHERE evidence_id = ?
                    ''', (datetime.now().isoformat(), blockchain_result.get('tx_hash'), evidence_id))
                    conn.commit()
                    conn.close()
                    
                    return jsonify({
                        'success': True,
                        'message': 'Evidence verified successfully',
                        'blockchain_verified': True,
                        'blockchain_tx_hash': blockchain_result.get('tx_hash')
                    })
            except Exception as blockchain_error:
                logger.error(f"Blockchain verification error: {blockchain_error}")
                # Continue with regular verification even if blockchain fails
        
        return jsonify({
            'success': True,
            'message': 'Evidence verified successfully',
            'verified_by': request.current_user['username'],
            'verified_at': datetime.now().isoformat()
        })
        
    except Exception as e:
        logger.error(f"Verify evidence error: {e}")
        return jsonify({'error': 'Failed to verify evidence'}), 500

@app.route('/api/evidence/<evidence_id>/delete', methods=['DELETE'])
@token_required
@require_permission('delete_evidence')
def delete_evidence(evidence_id):
    """Delete evidence (soft delete with audit trail)"""
    try:
        conn = sqlite3.connect(app.config['DATABASE_PATH'], timeout=30.0)
        cursor = conn.cursor()
        
        # Get evidence metadata
        cursor.execute('''
            SELECT evidence_id, case_number, evidence_type, file_path, uploaded_by
            FROM evidence_metadata WHERE evidence_id = ?
        ''', (evidence_id,))
        
        evidence = cursor.fetchone()
        if not evidence:
            conn.close()
            return jsonify({'error': 'Evidence not found'}), 404
        
        # Check permissions - only admin or uploader can delete
        user_id = request.current_user['user_id']
        role = request.current_user['role']
        
        if role not in ['SYSTEM_ADMIN'] and evidence[4] != user_id:
            conn.close()
            return jsonify({'error': 'Access denied to delete this evidence'}), 403
        
        # Soft delete - mark as deleted instead of actually deleting
        cursor.execute('''
            UPDATE evidence_metadata 
            SET is_deleted = 1, deleted_by = ?, deleted_at = ?
            WHERE evidence_id = ?
        ''', (user_id, datetime.now().isoformat(), evidence_id))
        
        conn.commit()
        conn.close()
        
        # Create audit log
        advanced_audit.create_advanced_audit_log(
            action="EVIDENCE_DELETED",
            details=f"Evidence {evidence_id} deleted by {request.current_user['username']}",
            evidence_id=evidence_id,
            case_id=evidence[1],
            user_agent=request.headers.get('User-Agent'),
            ip_address=request.remote_addr,
            success=True,
            metadata={
                'evidence_type': evidence[2],
                'case_number': evidence[1],
                'file_path': evidence[3],
                'deleted_by': request.current_user['username']
            }
        )
        
        return jsonify({
            'success': True,
            'message': 'Evidence deleted successfully'
        })
        
    except Exception as e:
        logger.error(f"Delete evidence error: {e}")
        return jsonify({'error': 'Failed to delete evidence'}), 500

# ==================== SECURITY EVENTS ROUTES ====================

@app.route('/api/security/events', methods=['GET'])
@token_required
@require_permission('view_security_events')
def get_security_events():
    """Get security events"""
    try:
        conn = sqlite3.connect(app.config['DATABASE_PATH'], timeout=30.0)
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT event_id, event_type, severity, client_ip, 
                   timestamp, description, user_agent, user_id, request_data
            FROM security_events
            ORDER BY timestamp DESC
            LIMIT 100
        ''')
        
        events = cursor.fetchall()
        conn.close()
        
        columns = ['event_id', 'event_type', 'severity', 'client_ip', 
                  'timestamp', 'description', 'user_agent', 'user_id', 'request_data']
        events_list = [dict(zip(columns, event)) for event in events]
        
        return jsonify(events_list)
        
    except Exception as e:
        logger.error(f"Get security events error: {e}")
        return jsonify({'error': 'Failed to get security events'}), 500

@app.route('/api/security/dashboard', methods=['GET'])
@token_required
@require_permission('view_security_events')
def get_security_dashboard():
    """Get comprehensive security dashboard data (summary overview only)"""
    try:
        conn = sqlite3.connect(app.config['DATABASE_PATH'], timeout=30.0)
        cursor = conn.cursor()
        
        # Get current time ranges
        now = datetime.now()
        one_hour_ago = (now - timedelta(hours=1)).isoformat()
        one_day_ago = (now - timedelta(days=1)).isoformat()
        one_week_ago = (now - timedelta(days=7)).isoformat()
        
        # 1. Active Threat Summary (only top 5 most recent critical/high threats)
        cursor.execute('''
            SELECT alert_id, threat_type, severity, description, detected_at, user_id, ip_address
            FROM threat_alerts
            WHERE status = 'ACTIVE' AND severity IN ('CRITICAL', 'HIGH')
            ORDER BY detected_at DESC
            LIMIT 5
        ''')
        active_threats = cursor.fetchall()
        
        # 2. Failed Login Statistics (last 24 hours)
        cursor.execute('''
            SELECT COUNT(*) as total_failed,
                   COUNT(DISTINCT performed_by) as unique_users,
                   COUNT(DISTINCT ip_address) as unique_ips
            FROM audit_logs_advanced
            WHERE action = 'USER_LOGIN_FAILED' AND timestamp >= ?
        ''', (one_day_ago,))
        failed_login_stats = cursor.fetchone()
        
        # 3. High Risk Actions (last 24 hours)
        cursor.execute('''
            SELECT COUNT(*) as high_risk_count,
                   MAX(risk_score) as max_risk_score,
                   AVG(risk_score) as avg_risk_score
            FROM audit_logs_advanced
            WHERE risk_score >= 60 AND timestamp >= ?
        ''', (one_day_ago,))
        high_risk_stats = cursor.fetchone()
        
        # 4. IP Address Analysis (last 7 days) - only most suspicious
        cursor.execute('''
            SELECT ip_address, COUNT(*) as request_count,
                   COUNT(DISTINCT performed_by) as user_count,
                   MAX(risk_score) as max_risk
            FROM audit_logs_advanced
            WHERE ip_address IS NOT NULL AND timestamp >= ?
            GROUP BY ip_address
            HAVING COUNT(*) >= 50 OR MAX(risk_score) >= 70
            ORDER BY max_risk DESC, request_count DESC
            LIMIT 5
        ''', (one_week_ago,))
        ip_analysis = cursor.fetchall()
        
        # 5. Threat Type Distribution (only for active threats)
        cursor.execute('''
            SELECT threat_type, COUNT(*) as count, severity
            FROM threat_alerts
            WHERE detected_at >= ? AND status = 'ACTIVE'
            GROUP BY threat_type, severity
            ORDER BY count DESC
        ''', (one_week_ago,))
        threat_types = cursor.fetchall()
        
        # 6. Recent Security Events (summary)
        cursor.execute('''
            SELECT event_type, COUNT(*) as count, MAX(timestamp) as latest
            FROM security_events
            WHERE timestamp >= ?
            GROUP BY event_type
            ORDER BY count DESC
            LIMIT 5
        ''', (one_day_ago,))
        security_events = cursor.fetchall()
        
        # 7. Blockchain Security Status
        cursor.execute('''
            SELECT COUNT(*) as total_blockchain_ops,
                   COUNT(CASE WHEN blockchain_tx_hash IS NOT NULL THEN 1 END) as successful_ops
            FROM audit_logs_advanced
            WHERE action LIKE '%BLOCKCHAIN%' AND timestamp >= ?
        ''', (one_day_ago,))
        blockchain_stats = cursor.fetchone()
        
        # 8. Off-hours Activity
        cursor.execute('''
            SELECT COUNT(*) as off_hours_actions,
                   COUNT(DISTINCT performed_by) as off_hours_users
            FROM audit_logs_advanced
            WHERE timestamp >= ? AND (
                CAST(strftime('%H', timestamp) AS INTEGER) >= 22 OR
                CAST(strftime('%H', timestamp) AS INTEGER) <= 6
            )
        ''', (one_day_ago,))
        off_hours_stats = cursor.fetchone()
        
        # Get total active threats count for display
        cursor.execute('''
            SELECT COUNT(*) FROM threat_alerts WHERE status = 'ACTIVE'
        ''')
        total_active_threats = cursor.fetchone()[0]
        
        conn.close()
        
        # Format response - focused on summary/overview data
        dashboard_data = {
            'timestamp': now.isoformat(),
            'active_threats': {
                'count': total_active_threats,
                'critical_alerts': [dict(zip(['alert_id', 'threat_type', 'severity', 'description', 'detected_at', 'user_id', 'ip_address'], threat)) for threat in active_threats]
            },
            'failed_logins': {
                'total_failed': failed_login_stats[0] if failed_login_stats else 0,
                'unique_users': failed_login_stats[1] if failed_login_stats else 0,
                'unique_ips': failed_login_stats[2] if failed_login_stats else 0
            },
            'high_risk_actions': {
                'count': high_risk_stats[0] if high_risk_stats else 0,
                'max_risk_score': high_risk_stats[1] if high_risk_stats else 0,
                'avg_risk_score': round(high_risk_stats[2], 2) if high_risk_stats and high_risk_stats[2] else 0
            },
            'suspicious_ips': [dict(zip(['ip_address', 'request_count', 'user_count', 'max_risk'], ip)) for ip in ip_analysis],
            'threat_distribution': [dict(zip(['threat_type', 'count', 'severity'], threat)) for threat in threat_types],
            'recent_events': [dict(zip(['event_type', 'count', 'latest'], event)) for event in security_events],
            'blockchain_security': {
                'total_ops': blockchain_stats[0] if blockchain_stats else 0,
                'successful_ops': blockchain_stats[1] if blockchain_stats else 0,
                'success_rate': round((blockchain_stats[1] / blockchain_stats[0] * 100), 2) if blockchain_stats and blockchain_stats[0] > 0 else 0
            },
            'off_hours_activity': {
                'action_count': off_hours_stats[0] if off_hours_stats else 0,
                'user_count': off_hours_stats[1] if off_hours_stats else 0
            }
        }
        
        return jsonify(dashboard_data)
        
    except Exception as e:
        logger.error(f"Get security dashboard error: {e}")
        return jsonify({'error': 'Failed to get security dashboard data'}), 500

@app.route('/api/security/incidents', methods=['GET'])
@token_required
@require_permission('view_security_events')
def get_security_incidents():
    """Get security incidents"""
    try:
        conn = sqlite3.connect(app.config['DATABASE_PATH'], timeout=30.0)
        cursor = conn.cursor()
        
        # Get all security incidents (threat alerts with additional context)
        cursor.execute('''
            SELECT t.alert_id, t.threat_type, t.severity, t.description, 
                   t.user_id, t.ip_address, t.detected_at, t.status,
                   t.resolved_at, t.resolved_by, t.false_positive,
                   u.username as user_name
            FROM threat_alerts t
            LEFT JOIN auth_users u ON t.user_id = u.user_id
            ORDER BY t.detected_at DESC
            LIMIT 100
        ''')
        
        incidents = cursor.fetchall()
        conn.close()
        
        columns = ['alert_id', 'threat_type', 'severity', 'description', 
                  'user_id', 'ip_address', 'detected_at', 'status',
                  'resolved_at', 'resolved_by', 'false_positive', 'user_name']
        
        incidents_list = [dict(zip(columns, incident)) for incident in incidents]
        
        # Group by status
        active_incidents = [i for i in incidents_list if i['status'] == 'ACTIVE']
        resolved_incidents = [i for i in incidents_list if i['status'] == 'RESOLVED']
        
        return jsonify({
            'active_incidents': active_incidents,
            'resolved_incidents': resolved_incidents,
            'total_active': len(active_incidents),
            'total_resolved': len(resolved_incidents)
        })
        
    except Exception as e:
        logger.error(f"Get security incidents error: {e}")
        return jsonify({'error': 'Failed to get security incidents'}), 500

@app.route('/api/security/incidents/<alert_id>/resolve', methods=['POST'])
@token_required
@require_permission('manage_security_events')
def resolve_security_incident(alert_id):
    """Resolve a security incident"""
    try:
        data = request.get_json()
        resolution_notes = data.get('resolution_notes', '')
        false_positive = data.get('false_positive', False)
        
        conn = sqlite3.connect(app.config['DATABASE_PATH'], timeout=30.0)
        cursor = conn.cursor()
        
        # Update threat alert status
        cursor.execute('''
            UPDATE threat_alerts 
            SET status = 'RESOLVED',
                resolved_at = ?,
                resolved_by = ?,
                false_positive = ?,
                mitigation_actions = ?
            WHERE alert_id = ?
        ''', (datetime.now().isoformat(), request.current_user['user_id'], 
              false_positive, resolution_notes, alert_id))
        
        conn.commit()
        conn.close()
        
        # Create audit log
        advanced_audit.create_advanced_audit_log(
            action="SECURITY_INCIDENT_RESOLVED",
            details=f"Security incident {alert_id} resolved by {request.current_user['username']}",
            performed_by=request.current_user['user_id'],
            user_agent=request.headers.get('User-Agent'),
            ip_address=request.remote_addr,
            success=True,
            metadata={
                'alert_id': alert_id,
                'resolution_notes': resolution_notes,
                'false_positive': false_positive
            }
        )
        
        return jsonify({'success': True, 'message': 'Security incident resolved'})
        
    except Exception as e:
        logger.error(f"Resolve security incident error: {e}")
        return jsonify({'error': 'Failed to resolve security incident'}), 500

@app.route('/api/security/network-analysis', methods=['GET'])
@token_required
@require_permission('view_security_events')
def get_network_analysis():
    """Get network security analysis"""
    try:
        conn = sqlite3.connect(app.config['DATABASE_PATH'], timeout=30.0)
        cursor = conn.cursor()
        
        # Get IP-based analysis for last 7 days
        seven_days_ago = (datetime.now() - timedelta(days=7)).isoformat()
        
        # Suspicious IP patterns
        cursor.execute('''
            SELECT ip_address, 
                   COUNT(*) as total_requests,
                   COUNT(DISTINCT performed_by) as unique_users,
                   COUNT(CASE WHEN success = 0 THEN 1 END) as failed_requests,
                   MAX(risk_score) as max_risk_score,
                   AVG(risk_score) as avg_risk_score,
                   COUNT(CASE WHEN action = 'USER_LOGIN_FAILED' THEN 1 END) as failed_logins
            FROM audit_logs_advanced
            WHERE ip_address IS NOT NULL AND timestamp >= ?
            GROUP BY ip_address
            HAVING COUNT(*) >= 10  -- IPs with significant activity
            ORDER BY failed_requests DESC, total_requests DESC
            LIMIT 20
        ''', (seven_days_ago,))
        
        suspicious_ips = cursor.fetchall()
        
        # Geographic distribution (mock data - in real implementation, use IP geolocation)
        cursor.execute('''
            SELECT ip_address, COUNT(*) as requests
            FROM audit_logs_advanced
            WHERE ip_address IS NOT NULL AND timestamp >= ?
            GROUP BY ip_address
            ORDER BY requests DESC
            LIMIT 50
        ''', (seven_days_ago,))
        
        ip_distribution = cursor.fetchall()
        
        # User-Agent analysis
        cursor.execute('''
            SELECT user_agent, COUNT(*) as requests,
                   COUNT(DISTINCT ip_address) as unique_ips,
                   MAX(risk_score) as max_risk
            FROM audit_logs_advanced
            WHERE user_agent IS NOT NULL AND timestamp >= ?
            GROUP BY user_agent
            ORDER BY requests DESC
            LIMIT 15
        ''', (seven_days_ago,))
        
        user_agents = cursor.fetchall()
        
        conn.close()
        
        # Format response
        analysis_data = {
            'suspicious_ips': [dict(zip(['ip_address', 'total_requests', 'unique_users', 'failed_requests', 'max_risk_score', 'avg_risk_score', 'failed_logins'], ip)) for ip in suspicious_ips],
            'ip_distribution': [dict(zip(['ip_address', 'requests'], ip)) for ip in ip_distribution],
            'user_agents': [dict(zip(['user_agent', 'requests', 'unique_ips', 'max_risk'], ua)) for ua in user_agents],
            'generated_at': datetime.now().isoformat()
        }
        
        return jsonify(analysis_data)
        
    except Exception as e:
        logger.error(f"Get network analysis error: {e}")
        return jsonify({'error': 'Failed to get network analysis'}), 500

@app.route('/api/audit-logs', methods=['GET'])
@token_required
@require_permission('view_audit_logs')
def get_audit_logs():
    """Get audit logs"""
    try:
        conn = sqlite3.connect(app.config['DATABASE_PATH'], timeout=30.0)
        cursor = conn.cursor()
        
        # Try to get from advanced audit logs first, fallback to basic audit logs
        try:
            cursor.execute('''
                SELECT log_id, action, performed_by, timestamp, details, evidence_id, case_id,
                       user_agent, ip_address, success, error_message, risk_score, threat_level
                FROM audit_logs_advanced
                ORDER BY timestamp DESC
                LIMIT 100
            ''')
            
            logs = cursor.fetchall()
            columns = ['log_id', 'action', 'performed_by', 'timestamp', 'details', 'evidence_id', 'case_id',
                      'user_agent', 'ip_address', 'success', 'error_message', 'risk_score', 'threat_level']
        except sqlite3.OperationalError:
            # Fallback to basic audit logs if advanced table doesn't exist
            cursor.execute('''
                SELECT log_id, action, performed_by, timestamp, details, evidence_id, case_id,
                       user_agent, ip_address, success, error_message
                FROM audit_logs
                ORDER BY timestamp DESC
                LIMIT 100
            ''')
            
            logs = cursor.fetchall()
            columns = ['log_id', 'action', 'performed_by', 'timestamp', 'details', 'evidence_id', 'case_id',
                      'user_agent', 'ip_address', 'success', 'error_message']
        
        conn.close()
        
        logs_list = [dict(zip(columns, log)) for log in logs]
        
        # Create audit log for this access
        advanced_audit.create_advanced_audit_log(
            action="AUDIT_LOGS_VIEWED",
            details=f"Audit logs viewed by {request.current_user['username']}",
            ip_address=request.remote_addr,
            user_agent=request.headers.get('User-Agent'),
            metadata={'logs_count': len(logs_list)}
        )
        
        return jsonify({
            'logs': logs_list,
            'total': len(logs_list)
        })
        
    except Exception as e:
        logger.error(f"Get audit logs error: {e}")
        return jsonify({'error': 'Failed to get audit logs'}), 500

# =============================================================================
# REAL-TIME WEBSOCKET ENDPOINTS
# =============================================================================

@socketio.on('connect')
def handle_connect():
    """Handle WebSocket connection"""
    logger.info(f"Client connected: {request.sid}")
    emit('connection_status', {'status': 'connected', 'message': 'Connected to audit monitoring'})

@socketio.on('disconnect')
def handle_disconnect():
    """Handle WebSocket disconnection"""
    logger.info(f"Client disconnected: {request.sid}")

@socketio.on('join_audit_monitoring')
def handle_join_audit_monitoring(data):
    """Join audit monitoring room"""
    try:
        # Verify user has permission
        token = data.get('token')
        if not token:
            emit('error', {'message': 'Authentication required'})
            return
        
        # In production, verify JWT token here
        join_room('audit_monitoring')
        emit('joined_room', {'room': 'audit_monitoring', 'message': 'Joined audit monitoring'})
        
        # Send recent audit logs
        recent_logs = advanced_audit.get_recent_logs(limit=10)
        emit('recent_audit_logs', recent_logs)
        
    except Exception as e:
        logger.error(f"Join audit monitoring error: {e}")
        emit('error', {'message': 'Failed to join audit monitoring'})

@socketio.on('leave_audit_monitoring')
def handle_leave_audit_monitoring():
    """Leave audit monitoring room"""
    leave_room('audit_monitoring')
    emit('left_room', {'room': 'audit_monitoring'})

@socketio.on('get_audit_analytics')
def handle_get_audit_analytics(data):
    """Get real-time audit analytics"""
    try:
        time_range = data.get('time_range', '7d')
        analytics = advanced_audit.get_audit_analytics(time_range)
        emit('audit_analytics', analytics)
    except Exception as e:
        logger.error(f"Get audit analytics error: {e}")
        emit('error', {'message': 'Failed to get audit analytics'})

# =============================================================================
# ADVANCED AUDIT API ENDPOINTS
# =============================================================================

@app.route('/api/audit/advanced', methods=['GET'])
@token_required
@require_permission('view_audit_logs')
def get_advanced_audit_logs():
    """Get advanced audit logs with enhanced filtering"""
    try:
        # Get query parameters
        page = int(request.args.get('page', 1))
        per_page = int(request.args.get('per_page', 50))
        action = request.args.get('action')
        user_id = request.args.get('user_id')
        evidence_id = request.args.get('evidence_id')
        case_id = request.args.get('case_id')
        start_date = request.args.get('start_date')
        end_date = request.args.get('end_date')
        threat_level = request.args.get('threat_level')
        risk_score_min = request.args.get('risk_score_min')
        risk_score_max = request.args.get('risk_score_max')
        search_query = request.args.get('search')
        correlation_id = request.args.get('correlation_id')
        
        # Build query
        query = 'SELECT * FROM audit_logs_advanced WHERE 1=1'
        params = []
        
        if action:
            query += ' AND action = ?'
            params.append(action)
        
        if user_id:
            query += ' AND performed_by = ?'
            params.append(user_id)
        
        if evidence_id:
            query += ' AND evidence_id = ?'
            params.append(evidence_id)
        
        if case_id:
            query += ' AND case_id = ?'
            params.append(case_id)
        
        if start_date:
            query += ' AND timestamp >= ?'
            params.append(start_date)
        
        if end_date:
            query += ' AND timestamp <= ?'
            params.append(end_date)
        
        if threat_level:
            query += ' AND threat_level = ?'
            params.append(threat_level)
        
        if risk_score_min:
            query += ' AND risk_score >= ?'
            params.append(int(risk_score_min))
        
        if risk_score_max:
            query += ' AND risk_score <= ?'
            params.append(int(risk_score_max))
        
        if correlation_id:
            query += ' AND correlation_id = ?'
            params.append(correlation_id)
        
        if search_query:
            query += ' AND (details LIKE ? OR action LIKE ? OR performed_by LIKE ?)'
            search_pattern = f'%{search_query}%'
            params.extend([search_pattern, search_pattern, search_pattern])
        
        # Add pagination
        offset = (page - 1) * per_page
        query += ' ORDER BY timestamp DESC LIMIT ? OFFSET ?'
        params.extend([per_page, offset])
        
        # Execute query
        conn = sqlite3.connect(app.config['DATABASE_PATH'], timeout=30.0)
        cursor = conn.cursor()
        cursor.execute(query, params)
        rows = cursor.fetchall()
        
        # Get column names
        columns = [description[0] for description in cursor.description]
        
        # Get total count
        count_query = query.replace('SELECT *', 'SELECT COUNT(*)', 1).split('ORDER BY')[0]
        count_params = params[:-2]  # Remove LIMIT and OFFSET params
        cursor.execute(count_query, count_params)
        total_count = cursor.fetchone()[0]
        
        conn.close()
        
        # Format results
        audit_logs = []
        for row in rows:
            log_entry = dict(zip(columns, row))
            # Parse metadata JSON if present
            if log_entry.get('metadata'):
                try:
                    log_entry['metadata'] = json.loads(log_entry['metadata'])
                except:
                    pass
            audit_logs.append(log_entry)
        
        # Create audit log for this access
        advanced_audit.create_advanced_audit_log(
            action="ADVANCED_AUDIT_LOGS_ACCESSED",
            details=f"Advanced audit logs accessed by {request.current_user['username']}",
            ip_address=request.remote_addr,
            user_agent=request.headers.get('User-Agent'),
            metadata={
                'filters': dict(request.args),
                'results_count': len(audit_logs),
                'total_count': total_count
            }
        )
        
        return jsonify({
            'audit_logs': audit_logs,
            'pagination': {
                'page': page,
                'per_page': per_page,
                'total_count': total_count,
                'total_pages': (total_count + per_page - 1) // per_page
            },
            'filters_applied': dict(request.args)
        })
    
    except Exception as e:
        logger.error(f"Get advanced audit logs error: {e}")
        return jsonify({'error': 'Failed to retrieve advanced audit logs'}), 500

@app.route('/api/audit/analytics', methods=['GET'])
@token_required
@require_permission('view_audit_logs')
def get_audit_analytics():
    """Get comprehensive audit analytics"""
    try:
        time_range = request.args.get('time_range', '7d')
        analytics = advanced_audit.get_audit_analytics(time_range)
        
        # Add additional analytics
        analytics.update(advanced_audit.get_security_metrics(time_range))
        analytics.update(advanced_audit.get_compliance_metrics(time_range))
        
        return jsonify(analytics)
    
    except Exception as e:
        logger.error(f"Get audit analytics error: {e}")
        return jsonify({'error': 'Failed to get audit analytics'}), 500

@app.route('/api/analytics/dashboard', methods=['GET'])
@token_required
@require_permission('view_analytics')
def get_analytics_dashboard():
    """Get comprehensive analytics dashboard data"""
    try:
        time_range = request.args.get('time_range', '7d')
        conn = sqlite3.connect(app.config['DATABASE_PATH'], timeout=30.0)
        cursor = conn.cursor()
        
        # Calculate time ranges
        now = datetime.now()
        if time_range == '1d':
            start_time = now - timedelta(days=1)
        elif time_range == '7d':
            start_time = now - timedelta(days=7)
        elif time_range == '30d':
            start_time = now - timedelta(days=30)
        else:
            start_time = now - timedelta(days=7)
        
        start_time_iso = start_time.isoformat()
        
        # Evidence Analytics Overview
        cursor.execute('''
            SELECT 
                COUNT(*) as total_evidence,
                COUNT(CASE WHEN blockchain_tx_hash IS NOT NULL THEN 1 END) as blockchain_stored,
                COUNT(CASE WHEN is_verified = 1 THEN 1 END) as verified_evidence,
                COUNT(CASE WHEN upload_timestamp >= ? THEN 1 END) as recent_uploads,
                AVG(file_size) as avg_file_size,
                SUM(file_size) as total_file_size
            FROM evidence_metadata
        ''', (start_time_iso,))
        evidence_stats = cursor.fetchone()
        
        # Daily Evidence Upload Trend
        cursor.execute('''
            SELECT DATE(upload_timestamp) as date, COUNT(*) as uploads, SUM(file_size) as total_size
            FROM evidence_metadata
            WHERE upload_timestamp >= ?
            GROUP BY DATE(upload_timestamp)
            ORDER BY date ASC
        ''', (start_time_iso,))
        daily_uploads = cursor.fetchall()
        
        # User Activity Analytics
        cursor.execute('''
            SELECT 
                performed_by,
                COUNT(*) as total_actions,
                AVG(risk_score) as avg_risk_score,
                MAX(timestamp) as last_activity
            FROM audit_logs_advanced
            WHERE timestamp >= ?
            GROUP BY performed_by
            ORDER BY total_actions DESC
            LIMIT 10
        ''', (start_time_iso,))
        user_activity = cursor.fetchall()
        
        # System Performance Metrics
        cursor.execute('''
            SELECT 
                COUNT(*) as total_actions,
                COUNT(CASE WHEN success = 1 THEN 1 END) as successful_actions,
                AVG(risk_score) as avg_risk_score,
                COUNT(CASE WHEN risk_score >= 60 THEN 1 END) as high_risk_actions
            FROM audit_logs_advanced
            WHERE timestamp >= ?
        ''', (start_time_iso,))
        performance_stats = cursor.fetchone()
        
        conn.close()
        
        # Format comprehensive analytics response
        analytics_data = {
            'time_range': time_range,
            'generated_at': now.isoformat(),
            'evidence_analytics': {
                'overview': {
                    'total_evidence': evidence_stats[0] if evidence_stats else 0,
                    'blockchain_stored': evidence_stats[1] if evidence_stats else 0,
                    'verified_evidence': evidence_stats[2] if evidence_stats else 0,
                    'recent_uploads': evidence_stats[3] if evidence_stats else 0,
                    'avg_file_size': round(evidence_stats[4], 2) if evidence_stats and evidence_stats[4] else 0,
                    'total_file_size': evidence_stats[5] if evidence_stats else 0,
                    'blockchain_percentage': round((evidence_stats[1] / evidence_stats[0] * 100), 2) if evidence_stats and evidence_stats[0] > 0 else 0,
                    'verification_percentage': round((evidence_stats[2] / evidence_stats[0] * 100), 2) if evidence_stats and evidence_stats[0] > 0 else 0
                },
                'daily_uploads': [{'date': row[0], 'uploads': row[1], 'total_size': row[2]} for row in daily_uploads]
            },
            'user_analytics': {
                'top_users': [
                    {
                        'user_id': row[0], 
                        'total_actions': row[1], 
                        'avg_risk_score': round(row[2], 2) if row[2] else 0,
                        'last_activity': row[3]
                    } for row in user_activity
                ]
            },
            'performance_analytics': {
                'overview': {
                    'total_actions': performance_stats[0] if performance_stats else 0,
                    'successful_actions': performance_stats[1] if performance_stats else 0,
                    'success_rate': round((performance_stats[1] / performance_stats[0] * 100), 2) if performance_stats and performance_stats[0] > 0 else 0,
                    'avg_risk_score': round(performance_stats[2], 2) if performance_stats and performance_stats[2] else 0,
                    'high_risk_actions': performance_stats[3] if performance_stats else 0
                }
            }
        }
        
        return jsonify(analytics_data)
        
    except Exception as e:
        logger.error(f"Get analytics dashboard error: {e}")
        return jsonify({'error': 'Failed to get analytics dashboard data'}), 500

@app.route('/api/analytics/charts', methods=['GET'])
@token_required
@require_permission('view_analytics')
def get_analytics_charts():
    """Get chart-ready analytics data for visualizations"""
    try:
        time_range = request.args.get('time_range', '7d')
        conn = sqlite3.connect(app.config['DATABASE_PATH'], timeout=30.0)
        cursor = conn.cursor()
        
        now = datetime.now()
        if time_range == '1d':
            start_time = now - timedelta(days=1)
            group_by = "strftime('%H', timestamp)"
        elif time_range == '7d':
            start_time = now - timedelta(days=7)
            group_by = "DATE(timestamp)"
        elif time_range == '30d':
            start_time = now - timedelta(days=30)
            group_by = "DATE(timestamp)"
        else:
            start_time = now - timedelta(days=7)
            group_by = "DATE(timestamp)"
        
        charts_data = {}
        
        # Activity Timeline Chart
        cursor.execute(f'''
            SELECT {group_by} as period, COUNT(*) as activity_count
            FROM audit_logs_advanced
            WHERE timestamp >= ?
            GROUP BY period
            ORDER BY period
        ''', (start_time.isoformat(),))
        
        activity_timeline = cursor.fetchall()
        charts_data['activity_timeline'] = {
            'labels': [row[0] for row in activity_timeline],
            'data': [row[1] for row in activity_timeline],
            'type': 'line'
        }
        
        # Risk Score Distribution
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
        
        risk_distribution = cursor.fetchall()
        charts_data['risk_distribution'] = {
            'labels': [row[0] for row in risk_distribution],
            'data': [row[1] for row in risk_distribution],
            'type': 'doughnut'
        }
        
        # Evidence Type Distribution
        cursor.execute('''
            SELECT evidence_type, COUNT(*) as count
            FROM evidence_metadata
            WHERE upload_timestamp >= ?
            GROUP BY evidence_type
            ORDER BY count DESC
        ''', (start_time.isoformat(),))
        
        evidence_types = cursor.fetchall()
        charts_data['evidence_types'] = {
            'labels': [row[0] for row in evidence_types],
            'data': [row[1] for row in evidence_types],
            'type': 'bar'
        }
        
        # Top Actions
        cursor.execute('''
            SELECT action, COUNT(*) as count
            FROM audit_logs_advanced
            WHERE timestamp >= ?
            GROUP BY action
            ORDER BY count DESC
            LIMIT 8
        ''', (start_time.isoformat(),))
        
        top_actions = cursor.fetchall()
        charts_data['top_actions'] = {
            'labels': [row[0] for row in top_actions],
            'data': [row[1] for row in top_actions],
            'type': 'bar'
        }
        
        conn.close()
        
        return jsonify({
            'charts': charts_data,
            'time_range': time_range,
            'generated_at': now.isoformat()
        })
        
    except Exception as e:
        logger.error(f"Get analytics charts error: {e}")
        return jsonify({'error': 'Failed to get analytics charts data'}), 500

@app.route('/api/audit/threat-detection', methods=['GET'])
@token_required
@require_permission('view_security_events')
def get_threat_detection():
    """Get threat detection results"""
    try:
        conn = sqlite3.connect(app.config['DATABASE_PATH'], timeout=30.0)
        cursor = conn.cursor()
        
        # Get active threats
        cursor.execute('''
            SELECT * FROM threat_alerts
            WHERE status = 'ACTIVE'
            ORDER BY detected_at DESC
        ''')
        active_threats = cursor.fetchall()
        
        # Get threat statistics
        cursor.execute('''
            SELECT severity, COUNT(*) as count
            FROM threat_alerts
            WHERE detected_at >= date('now', '-7 days')
            GROUP BY severity
        ''')
        threat_stats = dict(cursor.fetchall())
        
        conn.close()
        
        # Format results
        columns = ['alert_id', 'threat_type', 'severity', 'description', 'user_id', 
                  'ip_address', 'evidence_logs', 'detected_at', 'status', 'resolved_at', 
                  'resolved_by', 'false_positive', 'mitigation_actions']
        
        formatted_threats = [dict(zip(columns, threat)) for threat in active_threats]
        
        return jsonify({
            'active_threats': formatted_threats,
            'threat_statistics': threat_stats,
            'total_active': len(active_threats)
        })
    
    except Exception as e:
        logger.error(f"Get threat detection error: {e}")
        return jsonify({'error': 'Failed to get threat detection results'}), 500

@app.route('/api/audit/compliance-report', methods=['POST'])
@token_required
@require_permission('export_audit_logs')
def generate_compliance_report():
    """Generate compliance report"""
    try:
        data = request.get_json()
        report_type = data.get('report_type', 'GENERAL')
        start_date = data.get('start_date')
        end_date = data.get('end_date')
        
        if not start_date or not end_date:
            return jsonify({'error': 'Start date and end date are required'}), 400
        
        report_id = advanced_audit.generate_compliance_report(report_type, start_date, end_date)
        
        if report_id:
            return jsonify({
                'success': True,
                'report_id': report_id,
                'message': 'Compliance report generated successfully'
            })
        else:
            return jsonify({'error': 'Failed to generate compliance report'}), 500
    
    except Exception as e:
        logger.error(f"Generate compliance report error: {e}")
        return jsonify({'error': 'Failed to generate compliance report'}), 500

@app.route('/api/audit/export', methods=['POST'])
@token_required
@require_permission('export_audit_logs')
def export_audit_logs():
    """Export audit logs in various formats"""
    try:
        data = request.get_json()
        format_type = data.get('format', 'JSON')  # JSON, CSV, PDF, XML
        filters = data.get('filters', {})
        
        # Get filtered audit logs
        logs = advanced_audit.get_filtered_logs(filters)
        
        if format_type == 'CSV':
            export_data = advanced_audit.export_to_csv(logs)
            mimetype = 'text/csv'
            filename = f'audit_logs_{datetime.now().strftime("%Y%m%d_%H%M%S")}.csv'
        elif format_type == 'PDF':
            export_data = advanced_audit.export_to_pdf(logs)
            mimetype = 'application/pdf'
            filename = f'audit_logs_{datetime.now().strftime("%Y%m%d_%H%M%S")}.pdf'
        elif format_type == 'XML':
            export_data = advanced_audit.export_to_xml(logs)
            mimetype = 'application/xml'
            filename = f'audit_logs_{datetime.now().strftime("%Y%m%d_%H%M%S")}.xml'
        else:  # JSON
            export_data = json.dumps(logs, indent=2)
            mimetype = 'application/json'
            filename = f'audit_logs_{datetime.now().strftime("%Y%m%d_%H%M%S")}.json'
        
        # Create audit log for export
        advanced_audit.create_advanced_audit_log(
            action="AUDIT_LOGS_EXPORTED",
            details=f"Audit logs exported in {format_type} format by {request.current_user['username']}",
            ip_address=request.remote_addr,
            user_agent=request.headers.get('User-Agent'),
            metadata={
                'format': format_type,
                'filters': filters,
                'record_count': len(logs)
            }
        )
        
        return jsonify({
            'success': True,
            'data': export_data,
            'filename': filename,
            'format': format_type,
            'record_count': len(logs)
        })
    
    except Exception as e:
        logger.error(f"Export audit logs error: {e}")
        return jsonify({'error': 'Failed to export audit logs'}), 500

@app.route('/api/audit/correlation', methods=['POST'])
@token_required
@require_permission('view_audit_logs')
def correlate_audit_logs():
    """Correlate audit logs to find patterns"""
    try:
        data = request.get_json()
        correlation_type = data.get('type', 'user_activity')  # user_activity, evidence_chain, time_sequence
        parameters = data.get('parameters', {})
        
        correlation_results = advanced_audit.correlate_logs(correlation_type, parameters)
        
        return jsonify({
            'correlation_type': correlation_type,
            'results': correlation_results,
            'generated_at': datetime.now().isoformat()
        })
    
    except Exception as e:
        logger.error(f"Correlate audit logs error: {e}")
        return jsonify({'error': 'Failed to correlate audit logs'}), 500

@app.route('/api/audit/integrity-check', methods=['POST'])
@token_required
@require_permission('view_audit_logs')
def verify_audit_integrity():
    """Verify audit log integrity"""
    try:
        data = request.get_json()
        log_ids = data.get('log_ids', [])
        
        if not log_ids:
            return jsonify({'error': 'Log IDs are required'}), 400
        
        integrity_results = advanced_audit.verify_integrity(log_ids)
        
        return jsonify({
            'integrity_check': integrity_results,
            'total_checked': len(log_ids),
            'verified_at': datetime.now().isoformat()
        })
    
    except Exception as e:
        logger.error(f"Verify audit integrity error: {e}")
        return jsonify({'error': 'Failed to verify audit integrity'}), 500

# ==================== SYSTEM ADMINISTRATION ROUTES ====================

@app.route('/api/admin/users', methods=['GET'])
@token_required
@require_role('SYSTEM_ADMIN')
def admin_get_all_users():
    """Get all users with detailed information for admin"""
    try:
        conn = sqlite3.connect(app.config['DATABASE_PATH'], timeout=30.0)
        cursor = conn.cursor()
        
        # Get all users with their activity stats
        cursor.execute('''
            SELECT u.user_id, u.username, u.email, u.full_name, u.role, 
                   u.organization, u.phone, u.created_at, u.last_login,
                   u.failed_login_attempts, u.account_locked, u.email_verified,
                   COUNT(DISTINCT c.case_id) as total_cases,
                   COUNT(DISTINCT e.evidence_id) as total_evidence,
                   COUNT(DISTINCT a.log_id) as total_actions
            FROM auth_users u
            LEFT JOIN user_cases c ON u.user_id = c.user_id
            LEFT JOIN evidence_metadata e ON u.user_id = e.uploaded_by
            LEFT JOIN audit_logs_advanced a ON u.user_id = a.performed_by
            GROUP BY u.user_id
            ORDER BY u.created_at DESC
        ''')
        
        users = cursor.fetchall()
        conn.close()
        
        columns = ['user_id', 'username', 'email', 'full_name', 'role', 
                  'organization', 'phone', 'created_at', 'last_login',
                  'failed_login_attempts', 'account_locked', 'email_verified',
                  'total_cases', 'total_evidence', 'total_actions']
        
        users_list = [dict(zip(columns, user)) for user in users]
        
        # Add activity status
        for user in users_list:
            if user['last_login']:
                try:
                    last_login = datetime.fromisoformat(user['last_login'])
                    days_since_login = (datetime.now() - last_login).days
                    if days_since_login <= 1:
                        user['activity_status'] = 'Active'
                    elif days_since_login <= 7:
                        user['activity_status'] = 'Recent'
                    elif days_since_login <= 30:
                        user['activity_status'] = 'Inactive'
                    else:
                        user['activity_status'] = 'Dormant'
                except:
                    user['activity_status'] = 'Unknown'
            else:
                user['activity_status'] = 'Never Logged In'
        
        # Create audit log
        advanced_audit.create_advanced_audit_log(
            action="ADMIN_USERS_VIEWED",
            details=f"Admin {request.current_user['username']} viewed all users",
            user_agent=request.headers.get('User-Agent'),
            ip_address=request.remote_addr,
            success=True,
            metadata={'users_count': len(users_list)}
        )
        
        return jsonify({
            'users': users_list,
            'total_users': len(users_list),
            'active_users': len([u for u in users_list if u['activity_status'] == 'Active']),
            'locked_users': len([u for u in users_list if u['account_locked']]),
            'unverified_users': len([u for u in users_list if not u['email_verified']])
        })
        
    except Exception as e:
        logger.error(f"Admin get all users error: {e}")
        return jsonify({'error': 'Failed to get users'}), 500

@app.route('/api/admin/system/stats', methods=['GET'])
@token_required
@require_role('SYSTEM_ADMIN')
def admin_get_system_stats():
    """Get comprehensive system statistics"""
    try:
        conn = sqlite3.connect(app.config['DATABASE_PATH'], timeout=30.0)
        cursor = conn.cursor()
        
        # User statistics
        cursor.execute('SELECT COUNT(*) FROM auth_users')
        total_users = cursor.fetchone()[0]
        
        cursor.execute('SELECT COUNT(*) FROM auth_users WHERE account_locked = 1')
        locked_users = cursor.fetchone()[0]
        
        cursor.execute('SELECT COUNT(*) FROM auth_users WHERE last_login >= datetime("now", "-7 days")')
        active_users_7d = cursor.fetchone()[0]
        
        # Evidence statistics
        cursor.execute('SELECT COUNT(*) FROM evidence_metadata WHERE is_deleted = 0')
        total_evidence = cursor.fetchone()[0]
        
        cursor.execute('SELECT COUNT(*) FROM evidence_metadata WHERE is_verified = 1')
        verified_evidence = cursor.fetchone()[0]
        
        cursor.execute('SELECT COUNT(*) FROM evidence_metadata WHERE blockchain_tx_hash IS NOT NULL')
        blockchain_evidence = cursor.fetchone()[0]
        
        cursor.execute('SELECT SUM(file_size) FROM evidence_metadata WHERE is_deleted = 0')
        total_storage = cursor.fetchone()[0] or 0
        
        # Case statistics
        cursor.execute('SELECT COUNT(*) FROM user_cases')
        total_cases = cursor.fetchone()[0]
        
        cursor.execute('SELECT COUNT(*) FROM user_cases WHERE status = "ACTIVE"')
        active_cases = cursor.fetchone()[0]
        
        # Case request statistics
        cursor.execute('SELECT COUNT(*) FROM citizen_case_requests')
        total_requests = cursor.fetchone()[0]
        
        cursor.execute('SELECT COUNT(*) FROM citizen_case_requests WHERE request_status = "PENDING"')
        pending_requests = cursor.fetchone()[0]
        
        cursor.execute('SELECT COUNT(*) FROM citizen_case_requests WHERE request_status = "APPROVED"')
        approved_requests = cursor.fetchone()[0]
        
        cursor.execute('SELECT COUNT(*) FROM citizen_case_requests WHERE request_status = "REJECTED"')
        rejected_requests = cursor.fetchone()[0]
        
        # Security statistics
        cursor.execute('SELECT COUNT(*) FROM threat_alerts WHERE status = "ACTIVE"')
        active_threats = cursor.fetchone()[0]
        
        cursor.execute('SELECT COUNT(*) FROM audit_logs_advanced WHERE timestamp >= datetime("now", "-24 hours")')
        audit_logs_24h = cursor.fetchone()[0]
        
        cursor.execute('SELECT COUNT(*) FROM audit_logs_advanced WHERE risk_score >= 60 AND timestamp >= datetime("now", "-24 hours")')
        high_risk_24h = cursor.fetchone()[0]
        
        # System health checks
        database_size = os.path.getsize(app.config['DATABASE_PATH']) if os.path.exists(app.config['DATABASE_PATH']) else 0
        upload_folder_size = 0
        if os.path.exists(app.config['UPLOAD_FOLDER']):
            try:
                upload_folder_size = sum(os.path.getsize(os.path.join(app.config['UPLOAD_FOLDER'], f)) 
                                        for f in os.listdir(app.config['UPLOAD_FOLDER']) 
                                        if os.path.isfile(os.path.join(app.config['UPLOAD_FOLDER'], f)))
            except:
                upload_folder_size = 0
        
        conn.close()
        
        stats = {
            'users': {
                'total': total_users,
                'locked': locked_users,
                'active_7d': active_users_7d,
                'active_percentage': round((active_users_7d / total_users * 100), 2) if total_users > 0 else 0
            },
            'evidence': {
                'total': total_evidence,
                'verified': verified_evidence,
                'blockchain': blockchain_evidence,
                'verification_rate': round((verified_evidence / total_evidence * 100), 2) if total_evidence > 0 else 0,
                'blockchain_rate': round((blockchain_evidence / total_evidence * 100), 2) if total_evidence > 0 else 0,
                'total_storage_bytes': total_storage,
                'total_storage_formatted': format_file_size(total_storage)
            },
            'cases': {
                'total': total_cases,
                'active': active_cases,
                'closed': total_cases - active_cases
            },
            'requests': {
                'total': total_requests,
                'pending': pending_requests,
                'approved': approved_requests,
                'rejected': rejected_requests,
                'approval_rate': round((approved_requests / total_requests * 100), 2) if total_requests > 0 else 0
            },
            'security': {
                'active_threats': active_threats,
                'audit_logs_24h': audit_logs_24h,
                'high_risk_24h': high_risk_24h,
                'risk_percentage': round((high_risk_24h / audit_logs_24h * 100), 2) if audit_logs_24h > 0 else 0
            },
            'database': {
                'database_size_bytes': database_size,
                'database_size_formatted': format_file_size(database_size),
                'upload_folder_size_bytes': upload_folder_size,
                'upload_folder_size_formatted': format_file_size(upload_folder_size)
            },
            'system': {
                'blockchain_connected': blockchain.is_connected(),
                'contract_loaded': blockchain.contract is not None,
                'version': '3.0.0-advanced'
            }
        }
        
        return jsonify(stats)
        
    except Exception as e:
        logger.error(f"Admin get system stats error: {e}")
        return jsonify({'error': 'Failed to get system statistics'}), 500

@app.route('/api/admin/system/maintenance', methods=['POST'])
@token_required
@require_role('SYSTEM_ADMIN')
def admin_system_maintenance():
    """Perform system maintenance operations"""
    try:
        data = request.get_json()
        operation = data.get('operation')
        
        results = {'operation': operation, 'success': True, 'details': []}
        
        conn = sqlite3.connect(app.config['DATABASE_PATH'], timeout=30.0)
        cursor = conn.cursor()
        
        if operation == 'cleanup_old_logs':
            days = data.get('days', 90)
            cutoff_date = (datetime.now() - timedelta(days=days)).isoformat()
            
            cursor.execute('DELETE FROM audit_logs_advanced WHERE timestamp < ?', (cutoff_date,))
            deleted_logs = cursor.rowcount
            
            cursor.execute('DELETE FROM security_events WHERE timestamp < ?', (cutoff_date,))
            deleted_events = cursor.rowcount
            
            results['details'].append(f'Deleted {deleted_logs} audit logs older than {days} days')
            results['details'].append(f'Deleted {deleted_events} security events older than {days} days')
        
        elif operation == 'optimize_database':
            cursor.execute('VACUUM')
            cursor.execute('ANALYZE')
            results['details'].append('Database optimized and analyzed')
        
        elif operation == 'reset_failed_logins':
            cursor.execute('UPDATE auth_users SET failed_login_attempts = 0, account_locked = 0')
            reset_count = cursor.rowcount
            results['details'].append(f'Reset failed login attempts for {reset_count} users')
        
        else:
            results['success'] = False
            results['details'].append(f'Unknown operation: {operation}')
        
        conn.commit()
        conn.close()
        
        return jsonify(results)
        
    except Exception as e:
        logger.error(f"Admin maintenance error: {e}")
        return jsonify({'error': 'Maintenance operation failed'}), 500

# ==================== ENHANCED AI ASSISTANT ====================

class EnhancedSystemAI:
    """Enhanced AI Assistant with comprehensive system knowledge"""
    
    def __init__(self, db_path: str):
        self.db_path = db_path
        self.base_ai = ai_assistant
        
    def get_comprehensive_system_context(self) -> str:
        """Get comprehensive system context"""
        try:
            conn = sqlite3.connect(self.db_path, timeout=30.0)
            cursor = conn.cursor()
            
            context_parts = []
            
            # System Overview
            cursor.execute('SELECT COUNT(*) FROM auth_users')
            total_users = cursor.fetchone()[0]
            
            cursor.execute('SELECT COUNT(*) FROM evidence_metadata WHERE is_deleted = 0')
            total_evidence = cursor.fetchone()[0]
            
            cursor.execute('SELECT COUNT(*) FROM user_cases')
            total_cases = cursor.fetchone()[0]
            
            cursor.execute('SELECT COUNT(*) FROM threat_alerts WHERE status = "ACTIVE"')
            active_threats = cursor.fetchone()[0]
            
            context_parts.append(f"""
NARAYAN DIGITAL EVIDENCE SYSTEM STATUS:
- Total Users: {total_users}
- Total Evidence Items: {total_evidence}
- Total Cases: {total_cases}
- Active Security Threats: {active_threats}
- Blockchain Integration: {'Active' if blockchain.is_connected() else 'Inactive'}
""")
            
            # Recent Activity Summary
            cursor.execute('''
                SELECT action, COUNT(*) as count
                FROM audit_logs_advanced
                WHERE timestamp >= datetime('now', '-24 hours')
                GROUP BY action
                ORDER BY count DESC
                LIMIT 5
            ''')
            recent_actions = cursor.fetchall()
            
            if recent_actions:
                context_parts.append("RECENT SYSTEM ACTIVITY (24H):")
                for action, count in recent_actions:
                    context_parts.append(f"- {action}: {count} times")
            
            # Evidence Types Distribution
            cursor.execute('''
                SELECT evidence_type, COUNT(*) as count
                FROM evidence_metadata
                WHERE is_deleted = 0
                GROUP BY evidence_type
                ORDER BY count DESC
            ''')
            evidence_types = cursor.fetchall()
            
            if evidence_types:
                context_parts.append("\nEVIDENCE TYPES IN SYSTEM:")
                for evidence_type, count in evidence_types:
                    context_parts.append(f"- {evidence_type}: {count} items")
            
            conn.close()
            
            return "\n".join(context_parts)
            
        except Exception as e:
            logger.error(f"Get system context error: {e}")
            return "System context unavailable due to error."
    
    def answer_with_system_knowledge(self, question: str, user_id: str) -> dict:
        """Answer questions with comprehensive system knowledge"""
        try:
            system_context = self.get_comprehensive_system_context()
            
            question_lower = question.lower()
            additional_context = ""
            
            if any(keyword in question_lower for keyword in ['evidence', 'file', 'upload', 'forensic']):
                conn = sqlite3.connect(self.db_path, timeout=30.0)
                cursor = conn.cursor()
                
                cursor.execute('''
                    SELECT evidence_type, COUNT(*) as count, 
                           SUM(CASE WHEN is_verified = 1 THEN 1 ELSE 0 END) as verified,
                           SUM(CASE WHEN blockchain_tx_hash IS NOT NULL THEN 1 ELSE 0 END) as blockchain
                    FROM evidence_metadata
                    WHERE is_deleted = 0
                    GROUP BY evidence_type
                    ORDER BY count DESC
                ''')
                evidence_stats = cursor.fetchall()
                
                additional_context += "\nCURRENT EVIDENCE INVENTORY:\n"
                for ev_type, count, verified, blockchain in evidence_stats:
                    additional_context += f"- {ev_type}: {count} items ({verified} verified, {blockchain} on blockchain)\n"
                
                conn.close()
            
            elif any(keyword in question_lower for keyword in ['user', 'account', 'login', 'access']):
                conn = sqlite3.connect(self.db_path, timeout=30.0)
                cursor = conn.cursor()
                
                cursor.execute('''
                    SELECT role, COUNT(*) as count,
                           SUM(CASE WHEN account_locked = 1 THEN 1 ELSE 0 END) as locked,
                           SUM(CASE WHEN last_login >= datetime('now', '-7 days') THEN 1 ELSE 0 END) as active
                    FROM auth_users
                    GROUP BY role
                ''')
                user_stats = cursor.fetchall()
                
                additional_context += "\nCURRENT USER STATUS:\n"
                for role, count, locked, active in user_stats:
                    additional_context += f"- {role}: {count} users ({locked} locked, {active} active this week)\n"
                
                conn.close()
            
            elif any(keyword in question_lower for keyword in ['threat', 'security', 'attack', 'risk']):
                conn = sqlite3.connect(self.db_path, timeout=30.0)
                cursor = conn.cursor()
                
                cursor.execute('''
                    SELECT threat_type, severity, COUNT(*) as count
                    FROM threat_alerts
                    WHERE status = 'ACTIVE'
                    GROUP BY threat_type, severity
                    ORDER BY 
                        CASE severity 
                            WHEN 'CRITICAL' THEN 1 
                            WHEN 'HIGH' THEN 2 
                            WHEN 'MEDIUM' THEN 3 
                            ELSE 4 
                        END, count DESC
                ''')
                threat_stats = cursor.fetchall()
                
                additional_context += "\nCURRENT THREAT LANDSCAPE:\n"
                for threat_type, severity, count in threat_stats:
                    additional_context += f"- {severity} {threat_type}: {count} active alerts\n"
                
                conn.close()
            
            # Build comprehensive prompt
            prompt = f"""
{system_context}

{additional_context}

NAVCIS KNOWLEDGE BASE QUERY:
User Question: {question}

As NAVCIS (Narayan AI Virtual Crime Investigation System), answer this question using your comprehensive knowledge of the current system state, evidence inventory, user activities, security threats, and operational context.

Provide:
1. Direct answer to the question
2. Relevant system data and statistics  
3. Contextual insights and implications
4. Actionable recommendations where appropriate
5. Related concerns or considerations

Be specific, accurate, and reference actual system data in your response.
"""
            
            result = self.base_ai._make_ai_request(prompt, user_id)
            
            if result.get('success'):
                return {
                    'success': True,
                    'response': result['response'],
                    'context_used': True,
                    'timestamp': datetime.now().isoformat()
                }
            else:
                return result
                
        except Exception as e:
            logger.error(f"System knowledge query error: {e}")
            return {'success': False, 'error': 'Knowledge query failed'}

    def analyze_evidence_comprehensive(self, evidence_id: str, user_id: str) -> dict:
        """Comprehensive evidence analysis with system context"""
        try:
            conn = sqlite3.connect(self.db_path, timeout=30.0)
            cursor = conn.cursor()
            
            cursor.execute('''
                SELECT e.*, c.case_title, c.case_type, c.priority, u.full_name as uploader_name
                FROM evidence_metadata e
                LEFT JOIN user_cases c ON e.case_number = c.case_number
                LEFT JOIN auth_users u ON e.uploaded_by = u.user_id
                WHERE e.evidence_id = ?
            ''', (evidence_id,))
            
            evidence_row = cursor.fetchone()
            if not evidence_row:
                return {'success': False, 'error': 'Evidence not found'}
            
            cursor.execute('''
                SELECT evidence_id, evidence_type, description, upload_timestamp
                FROM evidence_metadata
                WHERE case_number = ? AND evidence_id != ? AND is_deleted = 0
                ORDER BY upload_timestamp DESC
            ''', (evidence_row[2], evidence_id))
            
            related_evidence = cursor.fetchall()
            
            cursor.execute('''
                SELECT action, performed_by, timestamp, details
                FROM audit_logs_advanced
                WHERE evidence_id = ?
                ORDER BY timestamp DESC
            ''', (evidence_id,))
            
            audit_trail = cursor.fetchall()
            
            conn.close()
            
            system_context = self.get_comprehensive_system_context()
            
            evidence_info = f"""
EVIDENCE ANALYSIS REQUEST:

Evidence Details:
- ID: {evidence_id}
- Type: {evidence_row[3]}
- File Size: {format_file_size(evidence_row[5]) if evidence_row[5] else 'Unknown'}
- Case: {evidence_row[2]}
- Upload Time: {evidence_row[6]}
- Location: {evidence_row[8]}
- Description: {evidence_row[9] or 'No description'}
- Verified: {'Yes' if evidence_row[12] else 'No'}
- Blockchain Stored: {'Yes' if evidence_row[11] else 'No'}

Related Evidence in Case ({len(related_evidence)} items):
"""
            
            for rel_ev in related_evidence[:5]:
                evidence_info += f"- {rel_ev[1]}: {rel_ev[2][:100] if rel_ev[2] else 'No description'}... ({rel_ev[3]})\n"
            
            evidence_info += f"\nAudit Trail ({len(audit_trail)} entries):\n"
            for audit in audit_trail[:5]:
                evidence_info += f"- {audit[1]} performed {audit[0]} at {audit[2]}\n"
            
            prompt = f"""
{system_context}

{evidence_info}

As NAVCIS, provide a comprehensive analysis of this evidence including:

1. EVIDENCE SIGNIFICANCE:
   - Technical analysis of evidence type and characteristics
   - Relevance to the case type and investigation
   - Quality and integrity assessment

2. INVESTIGATIVE CONTEXT:
   - How this evidence relates to other evidence in the case
   - Timeline analysis and chronological significance
   - Potential connections and patterns

3. TECHNICAL RECOMMENDATIONS:
   - Specific forensic analysis techniques to apply
   - Tools and methods for deeper examination
   - Preservation and chain of custody considerations

4. SECURITY ASSESSMENT:
   - Integrity verification status
   - Blockchain storage recommendations
   - Risk factors and vulnerabilities

5. NEXT STEPS:
   - Immediate actions required
   - Follow-up investigations needed
   - Expert consultation recommendations

Provide specific, actionable recommendations based on the evidence type, case context, and system status.
"""
            
            result = self.base_ai._make_ai_request(prompt, user_id)
            
            if result.get('success'):
                return {
                    'success': True,
                    'comprehensive_analysis': result['response'],
                    'evidence_context': {
                        'related_evidence_count': len(related_evidence),
                        'audit_trail_count': len(audit_trail)
                    },
                    'timestamp': datetime.now().isoformat()
                }
            else:
                return result
                
        except Exception as e:
            logger.error(f"Comprehensive evidence analysis error: {e}")
            return {'success': False, 'error': 'Analysis failed'}

# Initialize Enhanced System AI
enhanced_ai = EnhancedSystemAI(app.config['DATABASE_PATH'])

# Enhanced AI routes with system knowledge
@app.route('/api/ai/chat', methods=['POST'])
@token_required
def ai_chat_enhanced():
    """Enhanced AI chat with comprehensive system knowledge"""
    try:
        data = request.get_json()
        user_message = data.get('message', '').strip()
        
        if not user_message:
            return jsonify({
                'success': False,
                'error': 'Please provide a message to get assistance.'
            }), 400
        
        user_id = request.current_user['user_id']
        
        # Use enhanced AI with system knowledge
        result = enhanced_ai.answer_with_system_knowledge(user_message, user_id)
        
        if result.get('success'):
            return jsonify({
                'success': True,
                'response': result['response'],
                'assistant_name': 'NAVCIS Enhanced',
                'context_used': result.get('context_used', False),
                'timestamp': result['timestamp']
            })
        else:
            # Fallback to basic AI
            fallback_result = ai_assistant.chat(user_message, user_id)
            return jsonify(fallback_result)
        
    except Exception as e:
        logger.error(f"Enhanced AI chat error: {e}")
        return jsonify({
            'success': False,
            'error': 'AI assistant service is temporarily unavailable. Please try again.'
        }), 500

@app.route('/api/ai/analyze-evidence/<evidence_id>', methods=['POST'])
@token_required
@require_permission('view_analytics')
def ai_analyze_evidence_enhanced(evidence_id):
    """Enhanced AI analysis of specific evidence with comprehensive context"""
    try:
        user_id = request.current_user['user_id']
        
        result = enhanced_ai.analyze_evidence_comprehensive(evidence_id, user_id)
        
        if result.get('success'):
            return jsonify({
                'success': True,
                'ai_analysis': result['comprehensive_analysis'],
                'evidence_context': result['evidence_context'],
                'analysis_type': 'comprehensive',
                'timestamp': result['timestamp']
            })
        else:
            return jsonify(result), 500 if 'error' in result else 404
        
    except Exception as e:
        logger.error(f"Enhanced AI evidence analysis error: {e}")
        return jsonify({'error': 'Enhanced AI evidence analysis failed'}), 500

# ==================== SYSTEM ROUTES ====================

@app.route('/api/health', methods=['GET'])
def health_check():
    """Health check endpoint"""
    try:
        # Test database connection
        conn = sqlite3.connect(app.config['DATABASE_PATH'])
        conn.close()
        
        # Test blockchain connection
        blockchain_connected = blockchain.is_connected()
        blockchain_url = config.BLOCKCHAIN_URL
        
        # Get contract info
        contract_loaded = blockchain.contract is not None
        contract_addr = blockchain.contract_address
        
        return jsonify({
            'status': 'healthy',
            'timestamp': datetime.now().isoformat(),
            'database_connected': True,
            'blockchain_connected': blockchain_connected,
            'blockchain_url': blockchain_url,
            'contract_loaded': contract_loaded,
            'contract_address': contract_addr,
            'version': '3.0.0-blockchain-integrated'
        })
    except Exception as e:
        logger.error(f"Health check error: {e}")
        return jsonify({
            'status': 'unhealthy',
            'error': str(e)
        }), 500

def upload_evidence_to_blockchain(evidence_hash: str, metadata: str, case_number: str, 
                                 location: str, evidence_type: str, uploader_address: Optional[str] = None):
    """Upload evidence to blockchain"""
    try:
        if not blockchain.is_connected():
            return False, "Blockchain not connected"
        
        if not blockchain.contract:
            return False, "Contract not loaded"
        
        # Get default account if not provided
        if not uploader_address:
            uploader_address = blockchain.get_default_account()
        
        if not uploader_address:
            return False, "No account available"
        
        # Call contract function with correct parameters
        # uploadEvidence(string,string,string,string,string)
        tx_hash = blockchain.contract.functions.uploadEvidence(
            evidence_hash,      # string: evidence hash
            metadata,          # string: metadata
            case_number,       # string: case number
            location,          # string: location
            evidence_type      # string: evidence type
        ).transact({'from': uploader_address})
        
        # Wait for transaction receipt
        receipt = w3.eth.wait_for_transaction_receipt(tx_hash)
        
        return True, {
            'tx_hash': tx_hash.hex(),
            'block_number': receipt.get('blockNumber'),
            'gas_used': receipt.get('gasUsed')
        }
        
    except Exception as e:
        logger.error(f"Blockchain upload error: {e}")
        return False, str(e)

def verify_evidence_on_blockchain(evidence_id: str, verification_notes: str = ""):
    """Verify evidence on blockchain"""
    try:
        if not blockchain.is_connected():
            return False, "Blockchain not connected"
        
        if not blockchain.contract:
            return False, "Contract not loaded"
        
        # Get default account
        verifier_address = blockchain.get_default_account()
        if not verifier_address:
            return False, "No account available"
        
        # Call contract verification function
        tx_hash = blockchain.contract.functions.verifyEvidence(
            evidence_id.encode(),
            verification_notes
        ).transact({'from': verifier_address})
        
        # Wait for transaction receipt
        receipt = w3.eth.wait_for_transaction_receipt(tx_hash)
        
        return True, {
            'tx_hash': tx_hash.hex(),
            'block_number': receipt.get('blockNumber'),
            'gas_used': receipt.get('gasUsed')
        }
        
    except Exception as e:
        logger.error(f"Blockchain verification error: {e}")
        return False, str(e)

# ==================== ERROR HANDLERS ====================

@app.errorhandler(404)
def not_found(error):
    return jsonify({'error': 'Not found'}), 404

@app.errorhandler(500)
def internal_error(error):
    return jsonify({'error': 'Internal server error'}), 500

# ==================== STARTUP ====================

if __name__ == '__main__':
    # Validate configuration
    if not config.validate_config():
        logger.error("Configuration validation failed. Exiting.")
        exit(1)
    
    # Print configuration
    config.print_config()
    
    logger.info("Database initialized successfully")
    logger.info("Advanced audit tables initialized successfully")
    logger.info("Advanced Audit System initialized")
    logger.info("Database initialized successfully")
    logger.info("Starting Blockchain-Based Digital Evidence Storage System")
    logger.info(f"Blockchain connected: {blockchain.is_connected()}")
    
    print("="*80)
    print("🌟 BLOCKCHAIN EVIDENCE STORAGE SYSTEM v2.0")
    print("   For Kathmandu Valley Cybercrime Investigation Unit")
    print("   Now with Complete Authentication & Case Management")
    print("="*80)
    print("🚀 Starting web server...")
    print(f"📊 Database: {app.config['DATABASE_PATH']}")
    print(f"📁 Upload folder: {config.UPLOAD_FOLDER}")
    print(f"🔗 Blockchain URL: {config.BLOCKCHAIN_URL}")
    print(f"⛓️  Blockchain Status: {'✅ Connected' if blockchain.is_connected() else '❌ Disconnected'}")
    print()
    print("🌐 WEB APPLICATION READY!")
    print("   ┌─────────────────────────────────────────────────────────────┐")
    print("   │                                                             │")
    print("   │  🔗 ACCESS YOUR SYSTEM AT: http://localhost:5000           │")
    print("   │                                                             │")
    print("   │  📱 Also accessible from network: http://0.0.0.0:5000      │")
    print("   │                                                             │")
    print("   └─────────────────────────────────────────────────────────────┘")
    print()
    print("📋 SYSTEM FEATURES:")
    print("   • Complete user authentication & registration")
    print("   • Role-based access control (ADMIN, INVESTIGATOR, LEGAL, CITIZEN)")
    print("   • Case creation and management")
    print("   • Upload digital evidence securely")
    print("   • Blockchain-based integrity verification")
    print("   • 🔍 ADVANCED AUDIT LOGGING SYSTEM:")
    print("     - Real-time audit monitoring with WebSocket")
    print("     - Threat detection and risk scoring")
    print("     - Compliance reporting and export")
    print("     - Audit log correlation and pattern matching")
    print("     - Cryptographic integrity verification")
    print("     - Advanced analytics and visualization")
    print("   • Security monitoring dashboard")
    print("   • Real-time analytics")
    print()
    print("👥 DEFAULT USERS:")
    print("   • Admin: username=admin, password=admin123")
    print("   • Investigator: username=investigator, password=invest123")
    print("   • Citizens can register at: http://localhost:5000/register.html")
    print()
    print("🛑 Press Ctrl+C to stop the server")
    print("="*80)
    
    # Start the application with SocketIO for real-time features
    socketio.run(app, host=config.HOST, port=config.PORT, debug=config.FLASK_DEBUG) 