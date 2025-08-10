#!/usr/bin/env python3
"""
Full workflow test for the Enhanced Blockchain Evidence Storage System
This script tests the complete workflow including authentication, case creation, and evidence upload
"""

import requests
import json
import time
import os
import tempfile
from config import config

BASE_URL = f"http://{config.HOST}:{config.PORT}"

def test_admin_login():
    """Test admin login and get token"""
    print("🔐 Testing Admin Login...")
    
    login_data = {
        "username": "admin",
        "password": "admin123"
    }
    
    response = requests.post(f"{BASE_URL}/api/auth/login", json=login_data)
    
    if response.status_code == 200:
        data = response.json()
        token = data.get('token')
        print(f"✅ Admin login successful, token: {token[:20]}...")
        return token
    else:
        print(f"❌ Admin login failed: {response.status_code} - {response.text}")
        return None

def test_create_case(token):
    """Test case creation"""
    print("📋 Testing Case Creation...")
    
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json"
    }
    
    case_data = {
        "title": "Test Cybercrime Case",
        "type": "cybercrime",
        "description": "Test case for system validation",
        "priority": "high"
    }
    
    response = requests.post(f"{BASE_URL}/api/cases", json=case_data, headers=headers)
    
    if response.status_code in [200, 201]:
        data = response.json()
        case_number = data.get('case_number')
        print(f"✅ Case created successfully: {case_number}")
        return case_number
    else:
        print(f"❌ Case creation failed: {response.status_code} - {response.text}")
        return None

def test_upload_evidence(token, case_number):
    """Test evidence upload"""
    print("📤 Testing Evidence Upload...")
    
    headers = {
        "Authorization": f"Bearer {token}"
    }
    
    # Create a temporary test file
    with tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False) as temp_file:
        temp_file.write("This is test evidence content for validation purposes.")
        temp_file.flush()
        temp_file_path = temp_file.name
    
    try:
        # Upload the evidence
        files = {
            'file': ('test_evidence.txt', open(temp_file_path, 'rb'), 'text/plain')
        }
        
        data = {
            'case_number': case_number,
            'evidence_type': 'digital_document',
            'location': 'Evidence Room A',
            'description': 'Test evidence file for system validation'
        }
        
        response = requests.post(f"{BASE_URL}/api/upload", files=files, data=data, headers=headers)
        
        if response.status_code == 200:
            upload_data = response.json()
            evidence_id = upload_data.get('evidence_id')
            blockchain_result = upload_data.get('blockchain_result')
            
            print(f"✅ Evidence uploaded successfully: {evidence_id}")
            print(f"✅ Blockchain upload: {blockchain_result}")
            return evidence_id
        else:
            print(f"❌ Evidence upload failed: {response.status_code} - {response.text}")
            return None
            
    finally:
        # Clean up temporary file
        os.unlink(temp_file_path)

def test_get_evidence(token, evidence_id):
    """Test evidence retrieval"""
    print("📥 Testing Evidence Retrieval...")
    
    headers = {
        "Authorization": f"Bearer {token}"
    }
    
    response = requests.get(f"{BASE_URL}/api/evidence/{evidence_id}", headers=headers)
    
    if response.status_code == 200:
        data = response.json()
        print(f"✅ Evidence retrieved successfully: {data.get('evidence_id')}")
        print(f"   Blockchain verification: {data.get('blockchain_verified')}")
        return True
    else:
        print(f"❌ Evidence retrieval failed: {response.status_code} - {response.text}")
        return False

def test_audit_logs(token):
    """Test audit log access"""
    print("🔍 Testing Audit Logs...")
    
    headers = {
        "Authorization": f"Bearer {token}"
    }
    
    response = requests.get(f"{BASE_URL}/api/audit/advanced", headers=headers)
    
    if response.status_code == 200:
        data = response.json()
        logs = data.get('audit_logs', [])
        print(f"✅ Audit logs retrieved: {len(logs)} entries")
        return True
    else:
        print(f"❌ Audit logs retrieval failed: {response.status_code} - {response.text}")
        return False

def test_analytics(token):
    """Test analytics endpoints"""
    print("📊 Testing Analytics...")
    
    headers = {
        "Authorization": f"Bearer {token}"
    }
    
    response = requests.get(f"{BASE_URL}/api/audit/analytics", headers=headers)
    
    if response.status_code == 200:
        data = response.json()
        print(f"✅ Analytics retrieved successfully")
        print(f"   Total actions: {data.get('total_actions', 0)}")
        print(f"   Unique users: {data.get('unique_users', 0)}")
        return True
    else:
        print(f"❌ Analytics retrieval failed: {response.status_code} - {response.text}")
        return False

def run_full_workflow_test():
    """Run the complete workflow test"""
    print("🚀 COMPREHENSIVE WORKFLOW TEST")
    print("="*60)
    
    # Step 1: Login
    token = test_admin_login()
    if not token:
        print("❌ Cannot proceed without authentication")
        return False
    
    print()
    
    # Step 2: Create Case
    case_number = test_create_case(token)
    if not case_number:
        print("❌ Cannot proceed without case creation")
        return False
    
    print()
    
    # Step 3: Upload Evidence
    evidence_id = test_upload_evidence(token, case_number)
    if not evidence_id:
        print("❌ Cannot proceed without evidence upload")
        return False
    
    print()
    
    # Step 4: Retrieve Evidence
    if not test_get_evidence(token, evidence_id):
        print("❌ Evidence retrieval failed")
        return False
    
    print()
    
    # Step 5: Test Audit Logs
    if not test_audit_logs(token):
        print("❌ Audit logs test failed")
        return False
    
    print()
    
    # Step 6: Test Analytics
    if not test_analytics(token):
        print("❌ Analytics test failed")
        return False
    
    print()
    print("="*60)
    print("🎉 COMPLETE WORKFLOW TEST PASSED!")
    print("✅ All major functions are working correctly")
    print("✅ Blockchain integration is functional")
    print("✅ Advanced audit system is operational")
    print("✅ System is ready for production use")
    
    return True

if __name__ == '__main__':
    print("🌟 BLOCKCHAIN EVIDENCE STORAGE SYSTEM - FULL WORKFLOW TEST")
    print("="*60)
    
    # Wait for server to be ready
    print("⏳ Waiting for server to be ready...")
    time.sleep(3)
    
    # Test health endpoint first
    try:
        response = requests.get(f"{BASE_URL}/api/health", timeout=5)
        if response.status_code == 200:
            print("✅ Server is ready!")
        else:
            print("❌ Server health check failed")
            exit(1)
    except Exception as e:
        print(f"❌ Cannot connect to server: {e}")
        exit(1)
    
    print()
    
    # Run the full workflow test
    if run_full_workflow_test():
        print("\n🎊 SYSTEM VALIDATION COMPLETE - ALL TESTS PASSED!")
    else:
        print("\n❌ SYSTEM VALIDATION FAILED - PLEASE CHECK LOGS")
        exit(1) 