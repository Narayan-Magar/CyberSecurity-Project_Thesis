#!/usr/bin/env python3
"""
Authentication and Authorization System
For Blockchain Evidence Storage System
"""

import jwt
import bcrypt
import sqlite3
import uuid
from datetime import datetime, timedelta
from functools import wraps
from flask import request, jsonify, current_app
import logging

logger = logging.getLogger(__name__)

class AuthManager:
    def __init__(self, db_path, secret_key):
        self.db_path = db_path
        self.secret_key = secret_key
        self.init_auth_tables()
    
    def init_auth_tables(self):
        """Initialize authentication tables"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # Users table with enhanced fields
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS users (
                    user_id TEXT PRIMARY KEY,
                    username TEXT UNIQUE NOT NULL,
                    email TEXT UNIQUE NOT NULL,
                    password_hash TEXT NOT NULL,
                    role TEXT NOT NULL,
                    full_name TEXT NOT NULL,
                    department TEXT,
                    phone TEXT,
                    is_active BOOLEAN DEFAULT 1,
                    created_at TEXT NOT NULL,
                    last_login TEXT,
                    failed_login_attempts INTEGER DEFAULT 0,
                    account_locked_until TEXT,
                    created_by TEXT,
                    profile_image TEXT
                )
            ''')
            
            # Sessions table for tracking active sessions
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS user_sessions (
                    session_id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL,
                    token TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    expires_at TEXT NOT NULL,
                    ip_address TEXT,
                    user_agent TEXT,
                    is_active BOOLEAN DEFAULT 1,
                    FOREIGN KEY (user_id) REFERENCES users (user_id)
                )
            ''')
            
            # Permissions table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS permissions (
                    permission_id TEXT PRIMARY KEY,
                    permission_name TEXT UNIQUE NOT NULL,
                    description TEXT,
                    category TEXT
                )
            ''')
            
            # Role permissions mapping
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS role_permissions (
                    role TEXT NOT NULL,
                    permission_id TEXT NOT NULL,
                    granted_by TEXT,
                    granted_at TEXT,
                    PRIMARY KEY (role, permission_id),
                    FOREIGN KEY (permission_id) REFERENCES permissions (permission_id)
                )
            ''')
            
            # Create indexes
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_users_username ON users(username)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_users_email ON users(email)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_sessions_user ON user_sessions(user_id)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_sessions_token ON user_sessions(token)')
            
            conn.commit()
            
            # Initialize default permissions and roles
            self._init_default_permissions(cursor)
            self._init_default_admin_user(cursor)
            
            conn.commit()
            conn.close()
            
            logger.info("Authentication tables initialized successfully")
            
        except Exception as e:
            logger.error(f"Auth table initialization error: {e}")
            raise
    
    def _init_default_permissions(self, cursor):
        """Initialize default permissions"""
        permissions = [
            ('upload_evidence', 'Upload Evidence', 'Can upload digital evidence', 'Evidence'),
            ('view_evidence', 'View Evidence', 'Can view evidence details', 'Evidence'),
            ('download_evidence', 'Download Evidence', 'Can download evidence files', 'Evidence'),
            ('verify_evidence', 'Verify Evidence', 'Can verify evidence authenticity', 'Evidence'),
            ('delete_evidence', 'Delete Evidence', 'Can delete evidence', 'Evidence'),
            ('manage_cases', 'Manage Cases', 'Can create and manage cases', 'Cases'),
            ('view_audit_logs', 'View Audit Logs', 'Can view audit logs', 'Audit'),
            ('export_audit_logs', 'Export Audit Logs', 'Can export audit logs', 'Audit'),
            ('view_security_events', 'View Security Events', 'Can view security events', 'Security'),
            ('manage_security', 'Manage Security', 'Can manage security settings', 'Security'),
            ('view_analytics', 'View Analytics', 'Can view system analytics', 'Analytics'),
            ('manage_users', 'Manage Users', 'Can create and manage users', 'Administration'),
            ('system_admin', 'System Administration', 'Full system administration', 'Administration'),
            ('legal_access', 'Legal Access', 'Can access all evidence for legal purposes', 'Legal')
        ]
        
        for perm_id, name, desc, category in permissions:
            cursor.execute('''
                INSERT OR IGNORE INTO permissions (permission_id, permission_name, description, category)
                VALUES (?, ?, ?, ?)
            ''', (perm_id, name, desc, category))
        
        # Role-permission mappings
        role_permissions = {
            'ADMIN': [
                'upload_evidence', 'view_evidence', 'download_evidence', 'verify_evidence', 'delete_evidence',
                'manage_cases', 'view_audit_logs', 'export_audit_logs', 'view_security_events', 'manage_security',
                'view_analytics', 'manage_users', 'system_admin'
            ],
            'INVESTIGATOR': [
                'upload_evidence', 'view_evidence', 'download_evidence', 'verify_evidence',
                'manage_cases', 'view_audit_logs', 'view_security_events', 'view_analytics'
            ],
            'LEGAL_AUTHORITY': [
                'view_evidence', 'download_evidence', 'view_audit_logs', 'export_audit_logs',
                'view_analytics', 'legal_access'
            ],
            'ANALYST': [
                'view_evidence', 'view_audit_logs', 'view_security_events', 'view_analytics'
            ]
        }
        
        for role, permissions in role_permissions.items():
            for perm in permissions:
                cursor.execute('''
                    INSERT OR IGNORE INTO role_permissions (role, permission_id, granted_by, granted_at)
                    VALUES (?, ?, ?, ?)
                ''', (role, perm, 'system', datetime.now().isoformat()))
    
    def _init_default_admin_user(self, cursor):
        """Create default admin user"""
        admin_id = str(uuid.uuid4())
        password_hash = bcrypt.hashpw('admin123'.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
        
        cursor.execute('''
            INSERT OR IGNORE INTO users 
            (user_id, username, email, password_hash, role, full_name, department, created_at, created_by)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (admin_id, 'admin', 'admin@cybercrime.gov.np', password_hash, 'ADMIN', 
              'System Administrator', 'IT Department', datetime.now().isoformat(), 'system'))
    
    def authenticate_user(self, username, password, ip_address=None, user_agent=None):
        """Authenticate user and return JWT token"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # Check if account is locked
            cursor.execute('''
                SELECT user_id, username, email, password_hash, role, full_name, department, 
                       is_active, failed_login_attempts, account_locked_until
                FROM users WHERE username = ? OR email = ?
            ''', (username, username))
            
            user = cursor.fetchone()
            
            if not user:
                return {'success': False, 'message': 'Invalid credentials'}
            
            user_id, username, email, password_hash, role, full_name, department, is_active, failed_attempts, locked_until = user
            
            # Check if account is active
            if not is_active:
                return {'success': False, 'message': 'Account is deactivated'}
            
            # Check if account is locked
            if locked_until:
                lock_time = datetime.fromisoformat(locked_until)
                if datetime.now() < lock_time:
                    return {'success': False, 'message': 'Account is temporarily locked'}
            
            # Verify password
            if not bcrypt.checkpw(password.encode('utf-8'), password_hash.encode('utf-8')):
                # Increment failed attempts
                failed_attempts += 1
                lock_until = None
                
                if failed_attempts >= 5:
                    lock_until = (datetime.now() + timedelta(minutes=30)).isoformat()
                
                cursor.execute('''
                    UPDATE users SET failed_login_attempts = ?, account_locked_until = ?
                    WHERE user_id = ?
                ''', (failed_attempts, lock_until, user_id))
                
                conn.commit()
                conn.close()
                
                return {'success': False, 'message': 'Invalid credentials'}
            
            # Reset failed attempts on successful login
            cursor.execute('''
                UPDATE users SET failed_login_attempts = 0, account_locked_until = NULL, last_login = ?
                WHERE user_id = ?
            ''', (datetime.now().isoformat(), user_id))
            
            # Generate JWT token
            payload = {
                'user_id': user_id,
                'username': username,
                'email': email,
                'role': role,
                'full_name': full_name,
                'department': department,
                'exp': datetime.utcnow() + timedelta(hours=8),
                'iat': datetime.utcnow()
            }
            
            token = jwt.encode(payload, self.secret_key, algorithm='HS256')
            
            # Store session
            session_id = str(uuid.uuid4())
            cursor.execute('''
                INSERT INTO user_sessions (session_id, user_id, token, created_at, expires_at, ip_address, user_agent)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            ''', (session_id, user_id, token, datetime.now().isoformat(), 
                  (datetime.now() + timedelta(hours=8)).isoformat(), ip_address, user_agent))
            
            conn.commit()
            conn.close()
            
            return {
                'success': True,
                'token': token,
                'user': {
                    'user_id': user_id,
                    'username': username,
                    'email': email,
                    'role': role,
                    'full_name': full_name,
                    'department': department
                }
            }
            
        except Exception as e:
            logger.error(f"Authentication error: {e}")
            return {'success': False, 'message': 'Authentication failed'}
    
    def verify_token(self, token):
        """Verify JWT token and return user info"""
        try:
            payload = jwt.decode(token, self.secret_key, algorithms=['HS256'])
            
            # Check if session is still active
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            cursor.execute('''
                SELECT is_active FROM user_sessions 
                WHERE token = ? AND expires_at > ?
            ''', (token, datetime.now().isoformat()))
            
            session = cursor.fetchone()
            conn.close()
            
            if not session or not session[0]:
                return None
            
            return payload
            
        except jwt.ExpiredSignatureError:
            return None
        except jwt.InvalidTokenError:
            return None
    
    def get_user_permissions(self, role):
        """Get user permissions based on role"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            cursor.execute('''
                SELECT p.permission_id, p.permission_name, p.description, p.category
                FROM permissions p
                JOIN role_permissions rp ON p.permission_id = rp.permission_id
                WHERE rp.role = ?
            ''', (role,))
            
            permissions = cursor.fetchall()
            conn.close()
            
            return [{'id': p[0], 'name': p[1], 'description': p[2], 'category': p[3]} for p in permissions]
            
        except Exception as e:
            logger.error(f"Get permissions error: {e}")
            return []
    
    def logout_user(self, token):
        """Logout user by deactivating session"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            cursor.execute('''
                UPDATE user_sessions SET is_active = 0 WHERE token = ?
            ''', (token,))
            
            conn.commit()
            conn.close()
            
            return True
            
        except Exception as e:
            logger.error(f"Logout error: {e}")
            return False

# Authentication decorators
def token_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        token = request.headers.get('Authorization')
        
        if not token:
            return jsonify({'error': 'Token is missing'}), 401
        
        try:
            if token.startswith('Bearer '):
                token = token[7:]
            
            auth_manager = current_app.auth_manager
            user_data = auth_manager.verify_token(token)
            
            if not user_data:
                return jsonify({'error': 'Token is invalid or expired'}), 401
            
            request.current_user = user_data
            
        except Exception as e:
            return jsonify({'error': 'Token verification failed'}), 401
        
        return f(*args, **kwargs)
    
    return decorated

def require_permission(permission):
    def decorator(f):
        @wraps(f)
        def decorated(*args, **kwargs):
            if not hasattr(request, 'current_user'):
                return jsonify({'error': 'Authentication required'}), 401
            
            auth_manager = current_app.auth_manager
            user_permissions = auth_manager.get_user_permissions(request.current_user['role'])
            
            if not any(p['id'] == permission for p in user_permissions):
                return jsonify({'error': 'Insufficient permissions'}), 403
            
            return f(*args, **kwargs)
        
        return decorated
    return decorator

def require_role(roles):
    if isinstance(roles, str):
        roles = [roles]
    
    def decorator(f):
        @wraps(f)
        def decorated(*args, **kwargs):
            if not hasattr(request, 'current_user'):
                return jsonify({'error': 'Authentication required'}), 401
            
            if request.current_user['role'] not in roles:
                return jsonify({'error': 'Insufficient role permissions'}), 403
            
            return f(*args, **kwargs)
        
        return decorated
    return decorator 