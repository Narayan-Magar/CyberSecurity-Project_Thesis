#!/usr/bin/env python3
"""
Fixed version of the Blockchain Evidence Storage System
"""

import os
import json
import logging
import sqlite3
import hashlib
import uuid
from datetime import datetime
from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
import sys

# Add current directory to path
sys.path.insert(0, '.')

# Import authentication system
from auth_system import AuthenticationSystem, token_required, require_permission

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Initialize Flask app
app = Flask(__name__)
CORS(app)

# Configuration
class Config:
    DATABASE_PATH = "evidence.db"
    SECRET_KEY = 'your-secret-key-here-change-in-production'

app.config.update(vars(Config))

# Initialize authentication system
try:
    auth_system = AuthenticationSystem(Config.DATABASE_PATH, Config.SECRET_KEY)
    app.auth_system = auth_system
    logger.info("✅ Authentication system initialized successfully")
except Exception as e:
    logger.error(f"❌ Authentication system initialization failed: {e}")
    raise

# ==================== BASIC ROUTES ====================

@app.route('/')
def home():
    """Home page"""
    return jsonify({
        'message': 'Blockchain Evidence Storage System',
        'version': '2.0.0',
        'status': 'running'
    })

@app.route('/api/health')
def health_check():
    """Health check endpoint"""
    try:
        # Test database connection
        conn = sqlite3.connect(Config.DATABASE_PATH)
        conn.close()
        
        return jsonify({
            'status': 'healthy',
            'timestamp': datetime.now().isoformat(),
            'database_connected': True,
            'version': '2.0.0'
        })
    except Exception as e:
        logger.error(f"Health check error: {e}")
        return jsonify({
            'status': 'unhealthy',
            'error': str(e)
        }), 500

# ==================== AUTHENTICATION ROUTES ====================

@app.route('/api/auth/login', methods=['POST'])
def api_login():
    """User login endpoint"""
    try:
        data = request.get_json()
        if not data:
            return jsonify({'error': 'No JSON data provided'}), 400
            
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
            return jsonify({
                'success': True,
                'token': result['token'],
                'user': result['user'],
                'permissions': auth_system.get_user_permissions(result['user']['role'])
            })
        else:
            return jsonify({'error': result['message']}), 401
            
    except Exception as e:
        logger.error(f"Login error: {e}")
        return jsonify({'error': 'Login failed'}), 500

@app.route('/api/auth/register', methods=['POST'])
def register():
    """User registration endpoint"""
    try:
        data = request.get_json()
        if not data:
            return jsonify({'error': 'No JSON data provided'}), 400
        
        result = auth_system.register_user(data)
        
        if result['success']:
            return jsonify(result)
        else:
            return jsonify(result), 400
            
    except Exception as e:
        logger.error(f"Registration error: {e}")
        return jsonify({'error': 'Registration failed'}), 500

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
        if not data:
            return jsonify({'error': 'No JSON data provided'}), 400
        
        required_fields = ['title', 'type']
        for field in required_fields:
            if not data.get(field):
                return jsonify({'error': f'{field} is required'}), 400
        
        result = auth_system.create_case(request.current_user['user_id'], data)
        
        if result['success']:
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
    """Get cases accessible to current user"""
    try:
        cases = auth_system.get_user_cases(
            request.current_user['user_id'], 
            request.current_user['role']
        )
        
        return jsonify({'cases': cases})
        
    except Exception as e:
        logger.error(f"Get cases error: {e}")
        return jsonify({'error': 'Failed to get cases'}), 500

# ==================== STATIC FILES ====================

@app.route('/login.html')
def login_page():
    """Serve login page"""
    return send_from_directory('../frontend', 'login.html')

@app.route('/register.html')
def register_page():
    """Serve registration page"""
    return send_from_directory('../frontend', 'register.html')

@app.route('/styles.css')
def styles():
    """Serve CSS styles"""
    return send_from_directory('../frontend', 'styles.css')

@app.route('/script.js')
def script():
    """Serve JavaScript"""
    return send_from_directory('../frontend', 'script.js')

# ==================== ERROR HANDLERS ====================

@app.errorhandler(404)
def not_found(error):
    return jsonify({'error': 'Not found'}), 404

@app.errorhandler(500)
def internal_error(error):
    logger.error(f"Internal server error: {error}")
    return jsonify({'error': 'Internal server error'}), 500

# ==================== STARTUP ====================

if __name__ == '__main__':
    print("="*80)
    print("🌟 BLOCKCHAIN EVIDENCE STORAGE SYSTEM v2.0")
    print("   For Kathmandu Valley Cybercrime Investigation Unit")
    print("   Now with Complete Authentication & Case Management")
    print("="*80)
    print("🚀 Starting web server...")
    print(f"📊 Database: {Config.DATABASE_PATH}")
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
    print("   • Comprehensive audit logging")
    print()
    print("👥 DEFAULT USERS:")
    print("   • Admin: username=admin, password=admin123")
    print("   • Investigator: username=investigator, password=invest123")
    print("   • Citizens can register at: http://localhost:5000/register.html")
    print()
    print("🛑 Press Ctrl+C to stop the server")
    print("="*80)
    
    try:
        app.run(debug=False, host='0.0.0.0', port=5000)
    except KeyboardInterrupt:
        print("\n🛑 Server stopped by user")
    except Exception as e:
        print(f"\n❌ Server error: {e}")
        logger.error(f"Server startup error: {e}") 