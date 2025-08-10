#!/usr/bin/env python3
"""
Simple test script to verify the blockchain evidence system
"""

import requests
import json
import time
import os
import subprocess
import sys

def test_backend_connection():
    """Test if backend is running"""
    try:
        response = requests.get('http://localhost:5000/api/health', timeout=5)
        if response.status_code == 200:
            data = response.json()
            print(f"✅ Backend is running - Status: {data.get('status')}")
            print(f"✅ Blockchain connected: {data.get('blockchain_connected')}")
            return True
        else:
            print(f"❌ Backend returned status {response.status_code}")
            return False
    except requests.exceptions.ConnectionError:
        print("❌ Backend is not running")
        return False
    except Exception as e:
        print(f"❌ Error connecting to backend: {e}")
        return False

def test_ganache_connection():
    """Test if Ganache is running"""
    try:
        response = requests.post('http://localhost:7545', 
                               json={"jsonrpc": "2.0", "method": "eth_accounts", "params": [], "id": 1},
                               timeout=5)
        if response.status_code == 200:
            data = response.json()
            accounts = data.get('result', [])
            print(f"✅ Ganache is running with {len(accounts)} accounts")
            return True
        else:
            print(f"❌ Ganache returned status {response.status_code}")
            return False
    except requests.exceptions.ConnectionError:
        print("❌ Ganache is not running")
        return False
    except Exception as e:
        print(f"❌ Error connecting to Ganache: {e}")
        return False

def start_backend():
    """Start the backend server"""
    try:
        print("🚀 Starting backend server...")
        subprocess.Popen([
            sys.executable, 'backend/app.py'
        ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        time.sleep(3)  # Give it time to start
        return True
    except Exception as e:
        print(f"❌ Error starting backend: {e}")
        return False

def test_evidence_upload():
    """Test evidence upload functionality"""
    try:
        # Create a test file
        test_content = f"Test evidence content - {time.time()}"
        with open('test_evidence.txt', 'w') as f:
            f.write(test_content)
        
        # Upload the file
        files = {'file': open('test_evidence.txt', 'rb')}
        data = {
            'case_number': 'TEST-2024-001',
            'evidence_type': 'document',
            'location': 'Test Location',
            'investigator_id': 'TEST-INV-001',
            'description': 'Test evidence for system verification'
        }
        
        response = requests.post('http://localhost:5000/api/upload', 
                               files=files, data=data, timeout=30)
        
        if response.status_code == 200:
            result = response.json()
            print(f"✅ Evidence uploaded successfully - ID: {result.get('evidence_id')}")
            
            # Clean up
            os.remove('test_evidence.txt')
            return result.get('evidence_id')
        else:
            print(f"❌ Evidence upload failed: {response.status_code} - {response.text}")
            return None
            
    except Exception as e:
        print(f"❌ Error uploading evidence: {e}")
        return None

def test_audit_logs():
    """Test audit logs functionality"""
    try:
        response = requests.get('http://localhost:5000/api/audit-logs', timeout=10)
        if response.status_code == 200:
            data = response.json()
            count = data.get('total_count', 0)
            print(f"✅ Audit logs working - {count} entries found")
            return True
        else:
            print(f"❌ Audit logs failed: {response.status_code}")
            return False
    except Exception as e:
        print(f"❌ Error testing audit logs: {e}")
        return False

def main():
    """Main test function"""
    print("🔍 Testing Blockchain Evidence Storage System")
    print("=" * 50)
    
    # Test Ganache connection
    if not test_ganache_connection():
        print("⚠️  Ganache is not running. Please start Ganache first.")
        return
    
    # Test backend connection
    if not test_backend_connection():
        print("🚀 Attempting to start backend...")
        if start_backend():
            time.sleep(2)
            if not test_backend_connection():
                print("❌ Failed to start backend")
                return
        else:
            print("❌ Could not start backend")
            return
    
    # Test evidence upload
    evidence_id = test_evidence_upload()
    if evidence_id:
        print(f"✅ Evidence system working correctly")
    
    # Test audit logs
    test_audit_logs()
    
    print("\n" + "=" * 50)
    print("🎉 System verification complete!")
    print("🌐 Open http://localhost:5000 or frontend/index.html to access the web interface")

if __name__ == '__main__':
    main() 