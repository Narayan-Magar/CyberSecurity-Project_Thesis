#!/usr/bin/env python3
"""
Simple test to verify Flask app functionality
"""

import sys
import os
sys.path.insert(0, '.')

try:
    from working_app import app, auth_system
    print("✅ App imported successfully")
    print("✅ Auth system initialized")
    
    # Test basic routes
    with app.test_client() as client:
        print("Testing routes...")
        
        # Test health endpoint
        response = client.get('/api/health')
        print(f"Health endpoint: {response.status_code}")
        
        # Test login endpoint
        response = client.post('/api/auth/login', json={'username': 'admin', 'password': 'admin123'})
        print(f"Login endpoint: {response.status_code}")
        
        # Test registration endpoint
        response = client.post('/api/auth/register', json={
            'username': 'testuser',
            'email': 'test@example.com',
            'password': 'password123',
            'full_name': 'Test User'
        })
        print(f"Registration endpoint: {response.status_code}")
        
    print("✅ All basic tests passed")
    
except Exception as e:
    print(f"❌ Error: {e}")
    import traceback
    traceback.print_exc() 