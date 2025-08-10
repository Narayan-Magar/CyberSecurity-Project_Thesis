#!/usr/bin/env python3
"""
Blockchain-Based Secure Digital Evidence Storage System
Backend Application for Cybercrime Investigation in Kathmandu Valley
"""

import os
import json
import hashlib
import sqlite3
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
from flask import Flask, request, jsonify, send_from_directory, send_file
from flask_cors import CORS
from web3 import Web3
from web3.middleware import geth_poa_middleware
import threading
import time
import requests
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
import base64

# Configure loggingg
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('logs/backend.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

app = Flask(__name__)
CORS(app)

# Configuration
class Config:
    GANACHE_URL = "http://127.0.0.1:8545"
    CONTRACT_ADDRESS = None  # Will be set after deployment
    CONTRACT_ABI = None     # Will be loaded from build
    DATABASE_PATH = "backend/evidence.db"
    UPLOAD_FOLDER = "uploads"
    MAX_FILE_SIZE = 100 * 1024 * 1024  # 100MB
    SECRET_KEY = os.environ.get('SECRET_KEY', 'your-secret-key-here')
    ENCRYPTION_KEY = os.environ.get('ENCRYPTION_KEY', Fernet.generate_key())

# Initialize Web3
w3 = Web3(Web3.HTTPProvider(Config.GANACHE_URL))
w3.middleware_onion.inject(geth_poa_middleware, layer=0)

# Initialize encryption
fernet = Fernet(Config.ENCRYPTION_KEY)

# Attack Detection System
class AttackDetectionSystem:
    def __init__(self):
        self.suspicious_ips = set()
        self.failed_attempts = {}
        self.rate_limits = {}
        self.security_events = []
        self.threat_patterns = {
            'sql_injection': [r"(\b(union|select|insert|update|delete|drop|create|alter)\b)", r"(--|/\*|\*/|xp_|sp_)"],
            'xss': [r"(<script|javascript:|vbscript:|onload=|onerror=)", r"(alert\(|confirm\(|prompt\()"],
            'path_traversal': [r"(\.\./|\.\.\\)", r"(etc/passwd|windows/win.ini)"],
            'command_injection': [r"(\||&|;|\$\(|`|&&|>>|<<)", r"(cat|ls|pwd|whoami|netstat)"]
        }
    
    def analyze_request(self, request_data: Dict) -> Dict:
        """Analyze incoming request for security threats"""
        threats = []
        risk_score = 0
        
        # Check for suspicious patterns
        for threat_type, patterns in self.threat_patterns.items():
            for pattern in patterns:
                if self._check_pattern(request_data, pattern):
                    threats.append(threat_type)
                    risk_score += 25
        
        # Check rate limiting
        client_ip = request_data.get('client_ip', 'unknown')
        if self._is_rate_limited(client_ip):
            threats.append('rate_limit_exceeded')
            risk_score += 50
        
        # Check for failed authentication attempts
        if self._has_failed_attempts(client_ip):
            threats.append('multiple_failed_attempts')
            risk_score += 30
        
        return {
            'threats': threats,
            'risk_score': min(risk_score, 100),
            'severity': self._get_severity(risk_score),
            'timestamp': datetime.now().isoformat()
        }
    
    def _check_pattern(self, request_data: Dict, pattern: str) -> bool:
        """Check if request contains suspicious pattern"""
        import re
        request_str = json.dumps(request_data, default=str)
        return bool(re.search(pattern, request_str, re.IGNORECASE))
    
    def _is_rate_limited(self, client_ip: str) -> bool:
        """Check if client is rate limited"""
        now = datetime.now()
        if client_ip not in self.rate_limits:
            self.rate_limits[client_ip] = []
        
        # Remove old entries (older than 1 minute)
        self.rate_limits[client_ip] = [
            timestamp for timestamp in self.rate_limits[client_ip]
            if now - timestamp < timedelta(minutes=1)
        ]
        
        # Check if too many requests
        if len(self.rate_limits[client_ip]) > 100:  # 100 requests per minute
            return True
        
        self.rate_limits[client_ip].append(now)
        return False
    
    def _has_failed_attempts(self, client_ip: str) -> bool:
        """Check for multiple failed authentication attempts"""
        if client_ip not in self.failed_attempts:
            self.failed_attempts[client_ip] = 0
        return self.failed_attempts[client_ip] > 5
    
    def _get_severity(self, risk_score: int) -> str:
        """Get severity level based on risk score"""
        if risk_score >= 80:
            return 'CRITICAL'
        elif risk_score >= 60:
            return 'HIGH'
        elif risk_score >= 40:
            return 'MEDIUM'
        elif risk_score >= 20:
            return 'LOW'
        else:
            return 'INFO'
    
    def record_failed_attempt(self, client_ip: str):
        """Record failed authentication attempt"""
        if client_ip not in self.failed_attempts:
            self.failed_attempts[client_ip] = 0
        self.failed_attempts[client_ip] += 1
    
    def record_security_event(self, event_type: str, description: str, severity: str):
        """Record security event"""
        event = {
            'event_type': event_type,
            'description': description,
            'severity': severity,
            'timestamp': datetime.now().isoformat()
        }
        self.security_events.append(event)
        logger.warning(f"Security Event: {event}")

# Initialize attack detection
attack_detector = AttackDetectionSystem()

# Database initialization
def init_database():
    """Initialize SQLite database"""
    conn = sqlite3.connect(Config.DATABASE_PATH)
    cursor = conn.cursor()
    
    # Create evidence metadata table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS evidence_metadata (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            evidence_id TEXT UNIQUE NOT NULL,
            file_path TEXT NOT NULL,
            file_hash TEXT NOT NULL,
            file_size INTEGER NOT NULL,
            upload_timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
            case_number TEXT NOT NULL,
            investigator_id TEXT NOT NULL,
            evidence_type TEXT NOT NULL,
            location TEXT,
            description TEXT,
            is_verified BOOLEAN DEFAULT FALSE,
            verification_timestamp DATETIME,
            verifier_id TEXT
        )
    ''')
    
    # Create security events table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS security_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            event_type TEXT NOT NULL,
            description TEXT NOT NULL,
            severity TEXT NOT NULL,
            client_ip TEXT,
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
            is_resolved BOOLEAN DEFAULT FALSE
        )
    ''')
    
    # Create users table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL,
            wallet_address TEXT UNIQUE NOT NULL,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            is_active BOOLEAN DEFAULT TRUE
        )
    ''')
    
    # Create comprehensive audit log table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS audit_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            log_id TEXT UNIQUE NOT NULL,
            action TEXT NOT NULL,
            performed_by TEXT NOT NULL,
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
            details TEXT NOT NULL,
            evidence_id TEXT,
            user_agent TEXT,
            ip_address TEXT,
            session_id TEXT,
            success BOOLEAN DEFAULT TRUE,
            error_message TEXT,
            blockchain_tx_hash TEXT,
            metadata TEXT
        )
    ''')
    
    # Create audit log indexes for better performance
    cursor.execute('''
        CREATE INDEX IF NOT EXISTS idx_audit_logs_performed_by 
        ON audit_logs(performed_by)
    ''')
    
    cursor.execute('''
        CREATE INDEX IF NOT EXISTS idx_audit_logs_timestamp 
        ON audit_logs(timestamp)
    ''')
    
    cursor.execute('''
        CREATE INDEX IF NOT EXISTS idx_audit_logs_action 
        ON audit_logs(action)
    ''')
    
    cursor.execute('''
        CREATE INDEX IF NOT EXISTS idx_audit_logs_evidence_id 
        ON audit_logs(evidence_id)
    ''')
    
    conn.commit()
    conn.close()

# Blockchain interaction functions
def load_contract():
    """Load deployed contract"""
    try:
        with open('build/contracts/EvidenceStorage.json', 'r') as f:
            contract_json = json.load(f)
        
        Config.CONTRACT_ABI = contract_json['abi']
        
        # Get deployed contract address from deployment info
        with open('build/contracts/EvidenceStorage.json', 'r') as f:
            deployment_info = json.load(f)
            networks = deployment_info.get('networks', {})
            for network_id, network_info in networks.items():
                if network_info.get('address'):
                    Config.CONTRACT_ADDRESS = network_info['address']
                    break
        
        if not Config.CONTRACT_ADDRESS:
            raise Exception("Contract not deployed")
        
        return w3.eth.contract(
            address=Config.CONTRACT_ADDRESS,
            abi=Config.CONTRACT_ABI
        )
    except Exception as e:
        logger.error(f"Failed to load contract: {e}")
        return None

def upload_evidence_to_blockchain(
    evidence_hash: str,
    metadata: str,
    case_number: str,
    location: str,
    evidence_type: str,
    wallet_address: str
) -> Optional[str]:
    """Upload evidence to blockchain"""
    try:
        contract = load_contract()
        if not contract:
            return None
        
        # Get account from wallet address
        account = w3.to_checksum_address(wallet_address)
        
        # Build transaction
        transaction = contract.functions.uploadEvidence(
            evidence_hash,
            metadata,
            case_number,
            location,
            evidence_type
        ).build_transaction({
            'from': account,
            'gas': 2000000,
            'gasPrice': w3.eth.gas_price,
            'nonce': w3.eth.get_transaction_count(account)
        })
        
        # Sign and send transaction
        signed_txn = w3.eth.account.sign_transaction(transaction, private_key=None)
        tx_hash = w3.eth.send_raw_transaction(signed_txn.rawTransaction)
        
        # Wait for transaction receipt
        tx_receipt = w3.eth.wait_for_transaction_receipt(tx_hash)
        
        return tx_receipt['transactionHash'].hex()
    
    except Exception as e:
        logger.error(f"Failed to upload evidence to blockchain: {e}")
        return None

# Audit logging functions
def create_audit_log(
    action: str,
    details: str,
    evidence_id: str = None,
    user_agent: str = None,
    ip_address: str = None,
    session_id: str = None,
    success: bool = True,
    error_message: str = None,
    blockchain_tx_hash: str = None,
    metadata: dict = None
):
    """Create comprehensive audit log entry"""
    try:
        conn = sqlite3.connect(Config.DATABASE_PATH)
        cursor = conn.cursor()
        
        log_id = hashlib.sha256(
            f"{action}{details}{datetime.now().isoformat()}".encode()
        ).hexdigest()
        
        cursor.execute('''
            INSERT INTO audit_logs 
            (log_id, action, performed_by, details, evidence_id, user_agent, 
             ip_address, session_id, success, error_message, blockchain_tx_hash, metadata)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            log_id,
            action,
            "system",  # Will be replaced with actual user when auth is implemented
            details,
            evidence_id,
            user_agent,
            ip_address,
            session_id,
            success,
            error_message,
            blockchain_tx_hash,
            json.dumps(metadata) if metadata else None
        ))
        
        conn.commit()
        conn.close()
        
        logger.info(f"Audit log created: {action} - {details}")
        
    except Exception as e:
        logger.error(f"Failed to create audit log: {e}")

# Utility functions
def calculate_file_hash(file_path: str) -> str:
    """Calculate SHA-256 hash of file"""
    sha256_hash = hashlib.sha256()
    with open(file_path, "rb") as f:
        for chunk in iter(lambda: f.read(4096), b""):
            sha256_hash.update(chunk)
    return sha256_hash.hexdigest()

def encrypt_file(file_path: str) -> str:
    """Encrypt file and return encrypted path"""
    encrypted_path = file_path + '.encrypted'
    with open(file_path, 'rb') as f:
        data = f.read()
    
    encrypted_data = fernet.encrypt(data)
    with open(encrypted_path, 'wb') as f:
        f.write(encrypted_data)
    
    return encrypted_path

def decrypt_file(encrypted_path: str) -> bytes:
    """Decrypt file and return decrypted data"""
    with open(encrypted_path, 'rb') as f:
        encrypted_data = f.read()
    
    return fernet.decrypt(encrypted_data)

# API Routes
@app.route('/api/health', methods=['GET'])
def health_check():
    """Health check endpoint"""
    return jsonify({
        'status': 'healthy',
        'timestamp': datetime.now().isoformat(),
        'blockchain_connected': w3.is_connected()
    })

@app.route('/api/upload', methods=['POST'])
def upload_evidence():
    """Upload evidence file"""
    try:
        # Security analysis
        request_data = {
            'client_ip': request.remote_addr,
            'headers': dict(request.headers),
            'data': request.form.to_dict()
        }
        
        security_analysis = attack_detector.analyze_request(request_data)
        if security_analysis['risk_score'] > 70:
            attack_detector.record_security_event(
                'suspicious_upload_attempt',
                f"High risk upload attempt from {request.remote_addr}",
                security_analysis['severity']
            )
            
            # Log failed upload attempt
            create_audit_log(
                action="UPLOAD_ATTEMPT",
                details=f"Security threat detected during upload attempt",
                ip_address=request.remote_addr,
                user_agent=request.headers.get('User-Agent'),
                success=False,
                error_message="Security threat detected",
                metadata=security_analysis
            )
            
            return jsonify({'error': 'Security threat detected'}), 403
        
        # Validate request
        if 'file' not in request.files:
            return jsonify({'error': 'No file provided'}), 400
        
        file = request.files['file']
        if file.filename == '':
            return jsonify({'error': 'No file selected'}), 400
        
        # Validate file size
        file.seek(0, 2)  # Seek to end
        file_size = file.tell()
        file.seek(0)  # Reset to beginning
        
        if file_size > Config.MAX_FILE_SIZE:
            return jsonify({'error': 'File too large'}), 400
        
        # Get form data
        case_number = request.form.get('case_number')
        location = request.form.get('location', 'Kathmandu Valley')
        evidence_type = request.form.get('evidence_type', 'digital')
        description = request.form.get('description', '')
        investigator_id = request.form.get('investigator_id')
        
        if not case_number or not investigator_id:
            return jsonify({'error': 'Missing required fields'}), 400
        
        # Save file
        filename = f"{case_number}_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{file.filename}"
        file_path = os.path.join(Config.UPLOAD_FOLDER, filename)
        
        os.makedirs(Config.UPLOAD_FOLDER, exist_ok=True)
        file.save(file_path)
        
        # Calculate hash
        file_hash = calculate_file_hash(file_path)
        
        # Encrypt file
        encrypted_path = encrypt_file(file_path)
        
        # Store metadata in database
        conn = sqlite3.connect(Config.DATABASE_PATH)
        cursor = conn.cursor()
        
        cursor.execute('''
            INSERT INTO evidence_metadata 
            (evidence_id, file_path, file_hash, file_size, case_number, 
             investigator_id, evidence_type, location, description)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            file_hash,
            encrypted_path,
            file_hash,
            file_size,
            case_number,
            investigator_id,
            evidence_type,
            location,
            description
        ))
        
        conn.commit()
        conn.close()
        
        # Upload to blockchain
        metadata = json.dumps({
            'filename': filename,
            'description': description,
            'investigator_id': investigator_id,
            'file_size': file_size
        })
        
        # For demo purposes, using a default wallet address
        # In production, this should come from user authentication
        wallet_address = "0x742d35Cc6634C0532925a3b8D4C9db96C4b4d8b6"
        
        tx_hash = upload_evidence_to_blockchain(
            file_hash,
            metadata,
            case_number,
            location,
            evidence_type,
            wallet_address
        )
        
        # Clean up original file
        os.remove(file_path)
        
        # Log successful upload
        create_audit_log(
            action="EVIDENCE_UPLOADED",
            details=f"Evidence uploaded successfully: {filename}",
            evidence_id=file_hash,
            ip_address=request.remote_addr,
            user_agent=request.headers.get('User-Agent'),
            success=True,
            blockchain_tx_hash=tx_hash,
            metadata={
                'case_number': case_number,
                'evidence_type': evidence_type,
                'file_size': file_size,
                'investigator_id': investigator_id
            }
        )
        
        return jsonify({
            'success': True,
            'evidence_id': file_hash,
            'transaction_hash': tx_hash,
            'message': 'Evidence uploaded successfully'
        })
    
    except Exception as e:
        logger.error(f"Upload error: {e}")
        return jsonify({'error': 'Upload failed'}), 500

@app.route('/api/evidence/<evidence_id>', methods=['GET'])
def get_evidence(evidence_id):
    """Get evidence details"""
    try:
        conn = sqlite3.connect(Config.DATABASE_PATH)
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT * FROM evidence_metadata WHERE evidence_id = ?
        ''', (evidence_id,))
        
        row = cursor.fetchone()
        conn.close()
        
        if not row:
            return jsonify({'error': 'Evidence not found'}), 404
        
        # Get column names
        columns = [description[0] for description in cursor.description]
        evidence_data = dict(zip(columns, row))
        
        return jsonify(evidence_data)
    
    except Exception as e:
        logger.error(f"Get evidence error: {e}")
        return jsonify({'error': 'Failed to retrieve evidence'}), 500

@app.route('/api/evidence/<evidence_id>/download', methods=['GET'])
def download_evidence(evidence_id):
    """Download evidence file"""
    try:
        conn = sqlite3.connect(Config.DATABASE_PATH)
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT file_path FROM evidence_metadata WHERE evidence_id = ?
        ''', (evidence_id,))
        
        row = cursor.fetchone()
        conn.close()
        
        if not row:
            return jsonify({'error': 'Evidence not found'}), 404
        
        encrypted_path = row[0]
        
        # Decrypt file
        decrypted_data = decrypt_file(encrypted_path)
        
        # Return file
        from io import BytesIO
        return send_file(
            BytesIO(decrypted_data),
            as_attachment=True,
            download_name=f"evidence_{evidence_id}.bin"
        )
    
    except Exception as e:
        logger.error(f"Download error: {e}")
        return jsonify({'error': 'Download failed'}), 500

@app.route('/api/security/events', methods=['GET'])
def get_security_events():
    """Get security events"""
    try:
        conn = sqlite3.connect(Config.DATABASE_PATH)
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT * FROM security_events 
            ORDER BY timestamp DESC 
            LIMIT 100
        ''')
        
        rows = cursor.fetchall()
        conn.close()
        
        columns = [description[0] for description in cursor.description]
        events = [dict(zip(columns, row)) for row in rows]
        
        return jsonify(events)
    
    except Exception as e:
        logger.error(f"Get security events error: {e}")
        return jsonify({'error': 'Failed to retrieve security events'}), 500

@app.route('/api/cases/<case_number>/evidence', methods=['GET'])
def get_case_evidence(case_number):
    """Get all evidence for a case"""
    try:
        conn = sqlite3.connect(Config.DATABASE_PATH)
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT * FROM evidence_metadata 
            WHERE case_number = ? 
            ORDER BY upload_timestamp DESC
        ''', (case_number,))
        
        rows = cursor.fetchall()
        conn.close()
        
        columns = [description[0] for description in cursor.description]
        evidence_list = [dict(zip(columns, row)) for row in rows]
        
        # Log access to case evidence
        create_audit_log(
            action="CASE_EVIDENCE_ACCESSED",
            details=f"Case evidence accessed for case: {case_number}",
            ip_address=request.remote_addr,
            user_agent=request.headers.get('User-Agent'),
            success=True,
            metadata={'case_number': case_number, 'evidence_count': len(evidence_list)}
        )
        
        return jsonify(evidence_list)
    
    except Exception as e:
        logger.error(f"Get case evidence error: {e}")
        return jsonify({'error': 'Failed to retrieve case evidence'}), 500

@app.route('/api/audit-logs', methods=['GET'])
def get_audit_logs():
    """Get audit logs with filtering"""
    try:
        # Only authorized users can access audit logs
        # In production, implement proper authentication
        conn = sqlite3.connect(Config.DATABASE_PATH)
        cursor = conn.cursor()
        
        # Get query parameters for filtering
        action = request.args.get('action')
        user = request.args.get('user')
        evidence_id = request.args.get('evidence_id')
        start_date = request.args.get('start_date')
        end_date = request.args.get('end_date')
        limit = int(request.args.get('limit', 100))
        
        # Build query
        query = '''
            SELECT * FROM audit_logs 
            WHERE 1=1
        '''
        params = []
        
        if action:
            query += ' AND action = ?'
            params.append(action)
        
        if user:
            query += ' AND performed_by = ?'
            params.append(user)
        
        if evidence_id:
            query += ' AND evidence_id = ?'
            params.append(evidence_id)
        
        if start_date:
            query += ' AND timestamp >= ?'
            params.append(start_date)
        
        if end_date:
            query += ' AND timestamp <= ?'
            params.append(end_date)
        
        query += ' ORDER BY timestamp DESC LIMIT ?'
        params.append(limit)
        
        cursor.execute(query, params)
        rows = cursor.fetchall()
        conn.close()
        
        columns = [description[0] for description in cursor.description]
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
        
        # Log audit log access
        create_audit_log(
            action="AUDIT_LOGS_ACCESSED",
            details=f"Audit logs accessed with filters: action={action}, user={user}, evidence_id={evidence_id}",
            ip_address=request.remote_addr,
            user_agent=request.headers.get('User-Agent'),
            success=True,
            metadata={'filters': request.args.to_dict(), 'results_count': len(audit_logs)}
        )
        
        return jsonify({
            'audit_logs': audit_logs,
            'total_count': len(audit_logs),
            'filters_applied': request.args.to_dict()
        })
    
    except Exception as e:
        logger.error(f"Get audit logs error: {e}")
        return jsonify({'error': 'Failed to retrieve audit logs'}), 500

@app.route('/api/audit-logs/<log_id>', methods=['GET'])
def get_audit_log(log_id):
    """Get specific audit log entry"""
    try:
        conn = sqlite3.connect(Config.DATABASE_PATH)
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT * FROM audit_logs WHERE log_id = ?
        ''', (log_id,))
        
        row = cursor.fetchone()
        conn.close()
        
        if not row:
            return jsonify({'error': 'Audit log not found'}), 404
        
        columns = [description[0] for description in cursor.description]
        log_entry = dict(zip(columns, row))
        
        # Parse metadata JSON if present
        if log_entry.get('metadata'):
            try:
                log_entry['metadata'] = json.loads(log_entry['metadata'])
            except:
                pass
        
        # Log audit log access
        create_audit_log(
            action="AUDIT_LOG_ACCESSED",
            details=f"Specific audit log accessed: {log_id}",
            ip_address=request.remote_addr,
            user_agent=request.headers.get('User-Agent'),
            success=True,
            metadata={'accessed_log_id': log_id}
        )
        
        return jsonify(log_entry)
    
    except Exception as e:
        logger.error(f"Get audit log error: {e}")
        return jsonify({'error': 'Failed to retrieve audit log'}), 500

# Error handlers
@app.errorhandler(404)
def not_found(error):
    return jsonify({'error': 'Not found'}), 404

@app.errorhandler(500)
def internal_error(error):
    return jsonify({'error': 'Internal server error'}), 500

if __name__ == '__main__':
    # Initialize database
    init_database()
    
    # Create upload directory
    os.makedirs(Config.UPLOAD_FOLDER, exist_ok=True)
    os.makedirs('logs', exist_ok=True)
    
    logger.info("Starting Blockchain-Based Digital Evidence Storage System")
    logger.info(f"Blockchain connected: {w3.is_connected()}")
    
    app.run(debug=True, host='0.0.0.0', port=5000) 