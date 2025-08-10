#!/usr/bin/env python3
"""
Complete Authentication System for Blockchain Evidence Storage
Supports user registration, multi-level access, and case management
"""

import jwt
import bcrypt
import sqlite3
import uuid
from datetime import datetime, timedelta
from functools import wraps
from flask import request, jsonify, current_app
import logging
import re

logger = logging.getLogger(__name__)

class AuthenticationSystem:
    def __init__(self, db_path, secret_key):
        self.db_path = db_path
        self.secret_key = secret_key
        self.init_auth_database()
    
    def init_auth_database(self):
        """Initialize complete authentication database"""
        try:
            conn = sqlite3.connect(self.db_path, timeout=30.0)
            cursor = conn.cursor()
            
            # Enable WAL mode for better concurrent access
            cursor.execute('PRAGMA journal_mode=WAL;')
            cursor.execute('PRAGMA synchronous=NORMAL;')
            cursor.execute('PRAGMA cache_size=10000;')
            cursor.execute('PRAGMA temp_store=memory;')
            
            # Users table with comprehensive fields
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS auth_users (
                    user_id TEXT PRIMARY KEY,
                    username TEXT UNIQUE NOT NULL,
                    email TEXT UNIQUE NOT NULL,
                    password_hash TEXT NOT NULL,
                    full_name TEXT NOT NULL,
                    role TEXT NOT NULL,
                    department TEXT,
                    phone TEXT,
                    organization TEXT,
                    is_active BOOLEAN DEFAULT 1,
                    is_verified BOOLEAN DEFAULT 0,
                    created_at TEXT NOT NULL,
                    last_login TEXT,
                    failed_login_attempts INTEGER DEFAULT 0,
                    account_locked_until TEXT,
                    created_by TEXT,
                    profile_image TEXT,
                    two_factor_enabled BOOLEAN DEFAULT 0,
                    registration_token TEXT,
                    reset_token TEXT,
                    reset_token_expires TEXT
                )
            ''')
            
            # User sessions for tracking active logins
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
                    last_activity TEXT,
                    FOREIGN KEY (user_id) REFERENCES auth_users (user_id)
                )
            ''')
            
            # User cases - allows users to register cases
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS user_cases (
                    case_id TEXT PRIMARY KEY,
                    case_number TEXT UNIQUE NOT NULL,
                    user_id TEXT NOT NULL,
                    case_title TEXT NOT NULL,
                    case_description TEXT,
                    incident_date TEXT,
                    location TEXT,
                    case_type TEXT NOT NULL,
                    priority TEXT DEFAULT 'MEDIUM',
                    status TEXT DEFAULT 'OPEN',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    assigned_investigator TEXT,
                    FOREIGN KEY (user_id) REFERENCES auth_users (user_id)
                )
            ''')
            
            # Permissions system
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
            
            # Case access permissions
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS case_access (
                    case_id TEXT NOT NULL,
                    user_id TEXT NOT NULL,
                    access_level TEXT NOT NULL,
                    granted_by TEXT,
                    granted_at TEXT,
                    PRIMARY KEY (case_id, user_id),
                    FOREIGN KEY (case_id) REFERENCES user_cases (case_id),
                    FOREIGN KEY (user_id) REFERENCES auth_users (user_id)
                )
            ''')
            
            # Create indexes for performance
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_users_username ON auth_users(username)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_users_email ON auth_users(email)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_sessions_user ON user_sessions(user_id)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_cases_user ON user_cases(user_id)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_cases_number ON user_cases(case_number)')
            
            conn.commit()
            
            # Initialize system data
            self._init_permissions(cursor)
            self._init_default_users(cursor)
            
            conn.commit()
            conn.close()
            
            logger.info("Authentication system initialized successfully")
            
        except Exception as e:
            logger.error(f"Auth system initialization error: {e}")
            raise
    
    def _init_permissions(self, cursor):
        """Initialize system permissions"""
        permissions = [
            # Evidence permissions
            ('upload_evidence', 'Upload Evidence', 'Can upload digital evidence', 'Evidence'),
            ('view_evidence', 'View Evidence', 'Can view evidence details', 'Evidence'),
            ('download_evidence', 'Download Evidence', 'Can download evidence files', 'Evidence'),
            ('verify_evidence', 'Verify Evidence', 'Can verify evidence authenticity', 'Evidence'),
            ('delete_evidence', 'Delete Evidence', 'Can delete evidence', 'Evidence'),
            
            # Case permissions
            ('create_case', 'Create Case', 'Can create new cases', 'Cases'),
            ('view_own_cases', 'View Own Cases', 'Can view own cases', 'Cases'),
            ('view_all_cases', 'View All Cases', 'Can view all cases', 'Cases'),
            ('edit_case', 'Edit Case', 'Can edit and update cases', 'Cases'),
            ('manage_cases', 'Manage Cases', 'Can manage and assign cases', 'Cases'),
            ('close_cases', 'Close Cases', 'Can close cases', 'Cases'),
            
            # Audit permissions
            ('view_audit_logs', 'View Audit Logs', 'Can view audit logs', 'Audit'),
            ('export_audit_logs', 'Export Audit Logs', 'Can export audit logs', 'Audit'),
            
            # Security permissions
            ('view_security_events', 'View Security Events', 'Can view security events', 'Security'),
            ('manage_security', 'Manage Security', 'Can manage security settings', 'Security'),
            ('manage_security_events', 'Manage Security Events', 'Can resolve and manage security incidents', 'Security'),
            
            # Analytics permissions
            ('view_analytics', 'View Analytics', 'Can view system analytics', 'Analytics'),
            ('view_reports', 'View Reports', 'Can view system reports', 'Analytics'),
            
            # User management
            ('manage_users', 'Manage Users', 'Can create and manage users', 'Administration'),
            ('system_admin', 'System Administration', 'Full system administration', 'Administration'),
            
            # Legal permissions
            ('legal_access', 'Legal Access', 'Can access all evidence for legal purposes', 'Legal'),
            ('court_export', 'Court Export', 'Can export evidence for court proceedings', 'Legal')
        ]
        
        for perm_id, name, desc, category in permissions:
            cursor.execute('''
                INSERT OR IGNORE INTO permissions (permission_id, permission_name, description, category)
                VALUES (?, ?, ?, ?)
            ''', (perm_id, name, desc, category))
        
        # Role-permission mappings
        role_permissions = {
            'SYSTEM_ADMIN': [
                'upload_evidence', 'view_evidence', 'download_evidence', 'verify_evidence', 'delete_evidence',
                'create_case', 'view_own_cases', 'view_all_cases', 'edit_case', 'manage_cases', 'close_cases',
                'view_audit_logs', 'export_audit_logs', 'view_security_events', 'manage_security',
                'view_analytics', 'view_reports', 'manage_users', 'system_admin'
            ],
            'INVESTIGATOR': [
                'upload_evidence', 'view_evidence', 'download_evidence', 'verify_evidence',
                'create_case', 'view_own_cases', 'view_all_cases', 'edit_case', 'manage_cases', 'close_cases',
                'view_audit_logs', 'view_security_events', 'view_analytics', 'view_reports'
            ],
            'LEGAL_AUTHORITY': [
                'view_evidence', 'download_evidence', 'view_own_cases', 'view_all_cases', 'edit_case',
                'view_audit_logs', 'export_audit_logs', 'view_analytics', 'view_reports',
                'legal_access', 'court_export'
            ],
            'ANALYST': [
                'view_evidence', 'view_own_cases', 'view_all_cases', 'view_audit_logs',
                'view_security_events', 'view_analytics', 'view_reports'
            ],
            'CITIZEN': [
                'create_case', 'view_own_cases', 'edit_case', 'upload_evidence'
            ]
        }
        
        for role, permissions in role_permissions.items():
            for perm in permissions:
                cursor.execute('''
                    INSERT OR IGNORE INTO role_permissions (role, permission_id, granted_by, granted_at)
                    VALUES (?, ?, ?, ?)
                ''', (role, perm, 'system', datetime.now().isoformat()))
    
    def _init_default_users(self, cursor):
        """Create default system users"""
        default_users = [
            {
                'username': 'admin',
                'email': 'admin@cybercrime.gov.np',
                'password': 'admin123',
                'full_name': 'System Administrator',
                'role': 'SYSTEM_ADMIN',
                'department': 'IT Department',
                'organization': 'Kathmandu Valley Cybercrime Unit',
                'is_verified': True
            },
            {
                'username': 'investigator',
                'email': 'investigator@cybercrime.gov.np',
                'password': 'invest123',
                'full_name': 'Senior Investigator',
                'role': 'INVESTIGATOR',
                'department': 'Investigation Department',
                'organization': 'Kathmandu Valley Cybercrime Unit',
                'is_verified': True
            }
        ]
        
        for user_data in default_users:
            user_id = str(uuid.uuid4())
            password_hash = bcrypt.hashpw(user_data['password'].encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
            
            cursor.execute('''
                INSERT OR IGNORE INTO auth_users 
                (user_id, username, email, password_hash, full_name, role, department, 
                 organization, is_verified, created_at, created_by)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (user_id, user_data['username'], user_data['email'], password_hash, 
                  user_data['full_name'], user_data['role'], user_data['department'],
                  user_data['organization'], user_data['is_verified'], 
                  datetime.now().isoformat(), 'system'))
    
    def register_user(self, user_data):
        """Register a new user (public registration)"""
        try:
            # Validate required fields
            required_fields = ['username', 'email', 'password', 'full_name']
            for field in required_fields:
                if not user_data.get(field):
                    return {'success': False, 'message': f'{field} is required'}
            
            # Validate email format
            if not re.match(r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$', user_data['email']):
                return {'success': False, 'message': 'Invalid email format'}
            
            # Validate password strength
            if len(user_data['password']) < 6:
                return {'success': False, 'message': 'Password must be at least 6 characters long'}
            
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # Check if username or email already exists
            cursor.execute('SELECT username FROM auth_users WHERE username = ? OR email = ?', 
                          (user_data['username'], user_data['email']))
            if cursor.fetchone():
                conn.close()
                return {'success': False, 'message': 'Username or email already exists'}
            
            # Create new user
            user_id = str(uuid.uuid4())
            password_hash = bcrypt.hashpw(user_data['password'].encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
            
            # Default role for public registration is CITIZEN
            role = user_data.get('role', 'CITIZEN')
            if role not in ['CITIZEN', 'ANALYST']:  # Only allow safe roles for public registration
                role = 'CITIZEN'
            
            cursor.execute('''
                INSERT INTO auth_users 
                (user_id, username, email, password_hash, full_name, role, department, 
                 organization, phone, is_active, is_verified, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (user_id, user_data['username'], user_data['email'], password_hash,
                  user_data['full_name'], role, user_data.get('department', ''),
                  user_data.get('organization', ''), user_data.get('phone', ''),
                  True, False, datetime.now().isoformat()))
            
            conn.commit()
            conn.close()
            
            return {
                'success': True,
                'message': 'User registered successfully. Please contact administrator for account verification.',
                'user_id': user_id
            }
            
        except Exception as e:
            logger.error(f"User registration error: {e}")
            return {'success': False, 'message': 'Registration failed'}
    
    def authenticate_user(self, username, password, ip_address=None, user_agent=None):
        """Authenticate user and return JWT token"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # Get user details
            cursor.execute('''
                SELECT user_id, username, email, password_hash, full_name, role, department, 
                       organization, is_active, is_verified, failed_login_attempts, account_locked_until
                FROM auth_users WHERE username = ? OR email = ?
            ''', (username, username))
            
            user = cursor.fetchone()
            
            if not user:
                conn.close()
                return {'success': False, 'message': 'Invalid credentials'}
            
            (user_id, username, email, password_hash, full_name, role, department, 
             organization, is_active, is_verified, failed_attempts, locked_until) = user
            
            # Check if account is active
            if not is_active:
                conn.close()
                return {'success': False, 'message': 'Account is deactivated'}
            
            # Check if account is verified (except for admins)
            if not is_verified and role != 'SYSTEM_ADMIN':
                conn.close()
                return {'success': False, 'message': 'Account is not verified. Please contact administrator.'}
            
            # Check if account is locked
            if locked_until:
                lock_time = datetime.fromisoformat(locked_until)
                if datetime.now() < lock_time:
                    conn.close()
                    return {'success': False, 'message': 'Account is temporarily locked'}
            
            # Verify password
            if not bcrypt.checkpw(password.encode('utf-8'), password_hash.encode('utf-8')):
                # Increment failed attempts
                failed_attempts += 1
                lock_until = None
                
                if failed_attempts >= 5:
                    lock_until = (datetime.now() + timedelta(minutes=30)).isoformat()
                
                cursor.execute('''
                    UPDATE auth_users SET failed_login_attempts = ?, account_locked_until = ?
                    WHERE user_id = ?
                ''', (failed_attempts, lock_until, user_id))
                
                conn.commit()
                conn.close()
                
                return {'success': False, 'message': 'Invalid credentials'}
            
            # Reset failed attempts on successful login
            cursor.execute('''
                UPDATE auth_users SET failed_login_attempts = 0, account_locked_until = NULL, last_login = ?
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
                'organization': organization,
                'exp': datetime.utcnow() + timedelta(hours=8),
                'iat': datetime.utcnow()
            }
            
            token = jwt.encode(payload, self.secret_key, algorithm='HS256')
            
            # Store session
            session_id = str(uuid.uuid4())
            cursor.execute('''
                INSERT INTO user_sessions (session_id, user_id, token, created_at, expires_at, 
                                         ip_address, user_agent, last_activity)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ''', (session_id, user_id, token, datetime.now().isoformat(), 
                  (datetime.now() + timedelta(hours=8)).isoformat(), 
                  ip_address, user_agent, datetime.now().isoformat()))
            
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
                    'department': department,
                    'organization': organization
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
            conn = None
            try:
                conn = sqlite3.connect(self.db_path, timeout=30.0)
                cursor = conn.cursor()
                
                cursor.execute('''
                    SELECT is_active FROM user_sessions 
                    WHERE token = ? AND expires_at > ?
                ''', (token, datetime.now().isoformat()))
                
                session = cursor.fetchone()
                
                if session and session[0]:
                    # Update last activity
                    cursor.execute('''
                        UPDATE user_sessions SET last_activity = ? WHERE token = ?
                    ''', (datetime.now().isoformat(), token))
                    conn.commit()
                
                if not session or not session[0]:
                    return None
                
                return payload
                
            except sqlite3.OperationalError as e:
                if "database is locked" in str(e):
                    logger.warning(f"Database locked during token verification: {e}")
                    # Return the JWT payload without updating session - it's still valid
                    return payload
                else:
                    logger.error(f"Database error during token verification: {e}")
                    return None
            finally:
                if conn:
                    conn.close()
            
        except jwt.ExpiredSignatureError:
            return None
        except jwt.InvalidTokenError:
            return None
    
    def get_user_permissions(self, role):
        """Get user permissions based on role"""
        conn = None
        try:
            conn = sqlite3.connect(self.db_path, timeout=30.0)
            cursor = conn.cursor()
            
            cursor.execute('''
                SELECT p.permission_id, p.permission_name, p.description, p.category
                FROM permissions p
                JOIN role_permissions rp ON p.permission_id = rp.permission_id
                WHERE rp.role = ?
            ''', (role,))
            
            permissions = cursor.fetchall()
            
            return [{'id': p[0], 'name': p[1], 'description': p[2], 'category': p[3]} for p in permissions]
            
        except sqlite3.OperationalError as e:
            if "database is locked" in str(e):
                logger.warning(f"Database locked during get permissions: {e}")
                return []
            else:
                logger.error(f"Database error during get permissions: {e}")
                return []
        except Exception as e:
            logger.error(f"Get permissions error: {e}")
            return []
        finally:
            if conn:
                conn.close()
    
    def create_case(self, user_id, case_data):
        """Create a new case"""
        conn = None
        try:
            conn = sqlite3.connect(self.db_path, timeout=30.0)
            cursor = conn.cursor()
            
            # Generate case number
            cursor.execute('SELECT COUNT(*) FROM user_cases WHERE strftime("%Y", created_at) = ?', 
                          (datetime.now().strftime('%Y'),))
            case_count = cursor.fetchone()[0] + 1
            case_number = f"KV-{datetime.now().strftime('%Y')}-{case_count:04d}"
            
            case_id = str(uuid.uuid4())
            cursor.execute('''
                INSERT INTO user_cases (case_id, case_number, user_id, case_title, case_description,
                                      incident_date, location, case_type, priority, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (case_id, case_number, user_id, case_data['title'], case_data.get('description', ''),
                  case_data.get('incident_date', ''), case_data.get('location', ''),
                  case_data.get('type', 'CYBERCRIME'), case_data.get('priority', 'MEDIUM'),
                  datetime.now().isoformat(), datetime.now().isoformat()))
            
            # Grant case access to creator
            cursor.execute('''
                INSERT INTO case_access (case_id, user_id, access_level, granted_by, granted_at)
                VALUES (?, ?, ?, ?, ?)
            ''', (case_id, user_id, 'OWNER', user_id, datetime.now().isoformat()))
            
            conn.commit()
            
            return {'success': True, 'case_id': case_id, 'case_number': case_number}
            
        except sqlite3.OperationalError as e:
            if "database is locked" in str(e):
                logger.warning(f"Database locked during case creation: {e}")
                return {'success': False, 'message': 'Database is temporarily busy. Please try again.'}
            else:
                logger.error(f"Database error during case creation: {e}")
                return {'success': False, 'message': 'Database error occurred'}
        except Exception as e:
            logger.error(f"Create case error: {e}")
            return {'success': False, 'message': 'Failed to create case'}
        finally:
            if conn:
                conn.close()
    
    def get_user_cases(self, user_id, role):
        """Get cases accessible to user"""
        conn = None
        try:
            conn = sqlite3.connect(self.db_path, timeout=30.0)
            cursor = conn.cursor()
            
            if role in ['SYSTEM_ADMIN', 'INVESTIGATOR', 'LEGAL_AUTHORITY']:
                # Can view all cases
                cursor.execute('''
                    SELECT c.case_id, c.case_number, c.case_title, c.case_description,
                           c.incident_date, c.location, c.case_type, c.priority, c.status,
                           c.created_at, c.updated_at, u.full_name as creator_name
                    FROM user_cases c
                    JOIN auth_users u ON c.user_id = u.user_id
                    ORDER BY c.created_at DESC
                ''')
            else:
                # Can only view own cases or cases with access
                cursor.execute('''
                    SELECT c.case_id, c.case_number, c.case_title, c.case_description,
                           c.incident_date, c.location, c.case_type, c.priority, c.status,
                           c.created_at, c.updated_at, u.full_name as creator_name
                    FROM user_cases c
                    JOIN auth_users u ON c.user_id = u.user_id
                    LEFT JOIN case_access ca ON c.case_id = ca.case_id
                    WHERE c.user_id = ? OR ca.user_id = ?
                    ORDER BY c.created_at DESC
                ''', (user_id, user_id))
            
            cases = cursor.fetchall()
            
            columns = ['case_id', 'case_number', 'case_title', 'case_description',
                      'incident_date', 'location', 'case_type', 'priority', 'status',
                      'created_at', 'updated_at', 'creator_name']
            
            return [dict(zip(columns, case)) for case in cases]
            
        except sqlite3.OperationalError as e:
            if "database is locked" in str(e):
                logger.warning(f"Database locked during get cases: {e}")
                return []
            else:
                logger.error(f"Database error during get cases: {e}")
                return []
        except Exception as e:
            logger.error(f"Get user cases error: {e}")
            return []
        finally:
            if conn:
                conn.close()
    
    def update_case(self, case_id, user_id, role, case_data):
        """Update an existing case"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # Check if case exists and user has permission to edit
            cursor.execute('SELECT user_id FROM user_cases WHERE case_id = ?', (case_id,))
            case_result = cursor.fetchone()
            
            if not case_result:
                conn.close()
                return {'success': False, 'message': 'Case not found'}
            
            case_owner = case_result[0]
            
            # Check permissions - only case owner, ADMIN, or INVESTIGATOR can edit
            if role not in ['SYSTEM_ADMIN', 'INVESTIGATOR'] and case_owner != user_id:
                conn.close()
                return {'success': False, 'message': 'Permission denied to edit this case'}
            
            # Prepare update fields
            update_fields = []
            update_values = []
            
            allowed_fields = ['case_title', 'case_description', 'case_type', 'priority', 
                            'status', 'location', 'incident_date']
            
            for field in allowed_fields:
                db_field = field
                if field == 'case_title':
                    db_field = 'case_title'
                elif field == 'case_description':
                    db_field = 'case_description'
                elif field == 'case_type':
                    db_field = 'case_type'
                
                # Map frontend field names to database field names
                field_mapping = {
                    'title': 'case_title',
                    'description': 'case_description',
                    'type': 'case_type'
                }
                
                frontend_field = field
                for frontend, backend in field_mapping.items():
                    if backend == db_field:
                        frontend_field = frontend
                        break
                
                if frontend_field in case_data:
                    update_fields.append(f"{db_field} = ?")
                    update_values.append(case_data[frontend_field])
            
            if not update_fields:
                conn.close()
                return {'success': False, 'message': 'No valid fields to update'}
            
            # Add updated_at timestamp
            update_fields.append("updated_at = ?")
            update_values.append(datetime.now().isoformat())
            
            # Add case_id for WHERE clause
            update_values.append(case_id)
            
            # Execute update
            cursor.execute(f'''
                UPDATE user_cases 
                SET {', '.join(update_fields)}
                WHERE case_id = ?
            ''', update_values)
            
            conn.commit()
            conn.close()
            
            return {'success': True, 'message': 'Case updated successfully'}
            
        except Exception as e:
            logger.error(f"Update case error: {e}")
            return {'success': False, 'message': 'Failed to update case'}
    
    def logout_user(self, token):
        """Logout user by deactivating session"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            cursor.execute('UPDATE user_sessions SET is_active = 0 WHERE token = ?', (token,))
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
            
            auth_system = current_app.auth_system
            user_data = auth_system.verify_token(token)
            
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
            
            auth_system = current_app.auth_system
            user_permissions = auth_system.get_user_permissions(request.current_user['role'])
            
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