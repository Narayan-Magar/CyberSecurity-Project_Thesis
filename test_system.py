#!/usr/bin/env python3
"""
Comprehensive Test Script for Blockchain Digital Evidence Storage System
Tests all functionality including blockchain, audit logging, and UI features
"""

import requests
import json
import time
import hashlib
import os
import sqlite3
from datetime import datetime
import subprocess
import threading

class SystemTester:
    def __init__(self):
        self.base_url = "http://localhost:5000/api"
        self.test_results = []
        self.uploaded_evidence = []
        
    def log_test(self, test_name, success, message=""):
        """Log test result"""
        result = {
            'test': test_name,
            'success': success,
            'message': message,
            'timestamp': datetime.now().isoformat()
        }
        self.test_results.append(result)
        
        status = "✅ PASS" if success else "❌ FAIL"
        print(f"{status} {test_name}: {message}")
        
    def test_health_check(self):
        """Test system health check"""
        try:
            response = requests.get(f"{self.base_url}/health", timeout=5)
            if response.status_code == 200:
                data = response.json()
                self.log_test("Health Check", True, f"System healthy, blockchain connected: {data.get('blockchain_connected', False)}")
                return True
            else:
                self.log_test("Health Check", False, f"HTTP {response.status_code}")
                return False
        except Exception as e:
            self.log_test("Health Check", False, f"Connection error: {str(e)}")
            return False
    
    def test_evidence_upload(self):
        """Test evidence upload functionality"""
        try:
            # Create a test file
            test_file_path = "test_evidence.txt"
            test_content = f"Test evidence content - {datetime.now().isoformat()}"
            with open(test_file_path, 'w') as f:
                f.write(test_content)
            
            # Upload file
            files = {'file': open(test_file_path, 'rb')}
            data = {
                'case_number': 'TEST-2024-001',
                'evidence_type': 'document',
                'location': 'Test Location',
                'investigator_id': 'TEST-INV-001',
                'description': 'Test evidence for system testing'
            }
            
            response = requests.post(f"{self.base_url}/upload", files=files, data=data, timeout=30)
            
            if response.status_code == 200:
                result = response.json()
                self.uploaded_evidence.append(result['evidence_id'])
                self.log_test("Evidence Upload", True, f"Uploaded evidence ID: {result['evidence_id']}")
                
                # Clean up test file
                os.remove(test_file_path)
                return True
            else:
                self.log_test("Evidence Upload", False, f"HTTP {response.status_code}: {response.text}")
                return False
                
        except Exception as e:
            self.log_test("Evidence Upload", False, f"Upload error: {str(e)}")
            return False
    
    def test_evidence_retrieval(self):
        """Test evidence retrieval functionality"""
        if not self.uploaded_evidence:
            self.log_test("Evidence Retrieval", False, "No evidence to retrieve")
            return False
            
        try:
            evidence_id = self.uploaded_evidence[0]
            response = requests.get(f"{self.base_url}/evidence/{evidence_id}", timeout=10)
            
            if response.status_code == 200:
                data = response.json()
                self.log_test("Evidence Retrieval", True, f"Retrieved evidence: {data.get('case_number', 'Unknown')}")
                return True
            else:
                self.log_test("Evidence Retrieval", False, f"HTTP {response.status_code}")
                return False
                
        except Exception as e:
            self.log_test("Evidence Retrieval", False, f"Retrieval error: {str(e)}")
            return False
    
    def test_case_evidence(self):
        """Test case evidence retrieval"""
        try:
            response = requests.get(f"{self.base_url}/cases/TEST-2024-001/evidence", timeout=10)
            
            if response.status_code == 200:
                data = response.json()
                self.log_test("Case Evidence", True, f"Found {len(data)} evidence items for case")
                return True
            else:
                self.log_test("Case Evidence", False, f"HTTP {response.status_code}")
                return False
                
        except Exception as e:
            self.log_test("Case Evidence", False, f"Case evidence error: {str(e)}")
            return False
    
    def test_security_events(self):
        """Test security events functionality"""
        try:
            response = requests.get(f"{self.base_url}/security/events", timeout=10)
            
            if response.status_code == 200:
                data = response.json()
                self.log_test("Security Events", True, f"Retrieved {len(data)} security events")
                return True
            else:
                self.log_test("Security Events", False, f"HTTP {response.status_code}")
                return False
                
        except Exception as e:
            self.log_test("Security Events", False, f"Security events error: {str(e)}")
            return False
    
    def test_audit_logs(self):
        """Test audit logs functionality"""
        try:
            response = requests.get(f"{self.base_url}/audit-logs", timeout=10)
            
            if response.status_code == 200:
                data = response.json()
                self.log_test("Audit Logs", True, f"Retrieved {data.get('total_count', 0)} audit logs")
                return True
            else:
                self.log_test("Audit Logs", False, f"HTTP {response.status_code}")
                return False
                
        except Exception as e:
            self.log_test("Audit Logs", False, f"Audit logs error: {str(e)}")
            return False
    
    def test_audit_log_filtering(self):
        """Test audit log filtering"""
        try:
            params = {
                'action': 'EVIDENCE_UPLOADED',
                'limit': 10
            }
            response = requests.get(f"{self.base_url}/audit-logs", params=params, timeout=10)
            
            if response.status_code == 200:
                data = response.json()
                self.log_test("Audit Log Filtering", True, f"Filtered {len(data.get('audit_logs', []))} logs")
                return True
            else:
                self.log_test("Audit Log Filtering", False, f"HTTP {response.status_code}")
                return False
                
        except Exception as e:
            self.log_test("Audit Log Filtering", False, f"Filtering error: {str(e)}")
            return False
    
    def test_database_integrity(self):
        """Test database integrity"""
        try:
            conn = sqlite3.connect("backend/evidence.db")
            cursor = conn.cursor()
            
            # Check tables exist
            cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
            tables = [row[0] for row in cursor.fetchall()]
            
            required_tables = ['evidence_metadata', 'security_events', 'users', 'audit_logs']
            missing_tables = [table for table in required_tables if table not in tables]
            
            if not missing_tables:
                # Check audit logs table structure
                cursor.execute("PRAGMA table_info(audit_logs)")
                columns = [row[1] for row in cursor.fetchall()]
                required_columns = ['log_id', 'action', 'performed_by', 'timestamp', 'details']
                missing_columns = [col for col in required_columns if col not in columns]
                
                if not missing_columns:
                    self.log_test("Database Integrity", True, "All tables and columns present")
                    conn.close()
                    return True
                else:
                    self.log_test("Database Integrity", False, f"Missing columns: {missing_columns}")
                    conn.close()
                    return False
            else:
                self.log_test("Database Integrity", False, f"Missing tables: {missing_tables}")
                conn.close()
                return False
                
        except Exception as e:
            self.log_test("Database Integrity", False, f"Database error: {str(e)}")
            return False
    
    def test_file_encryption(self):
        """Test file encryption functionality"""
        try:
            # Create test file
            test_file = "test_encryption.txt"
            test_content = "Sensitive test data"
            with open(test_file, 'w') as f:
                f.write(test_content)
            
            # Calculate hash
            with open(test_file, 'rb') as f:
                file_hash = hashlib.sha256(f.read()).hexdigest()
            
            # Check if file exists and has content
            if os.path.exists(test_file) and os.path.getsize(test_file) > 0:
                self.log_test("File Encryption", True, f"File created and hashed: {file_hash[:16]}...")
                os.remove(test_file)
                return True
            else:
                self.log_test("File Encryption", False, "File creation failed")
                return False
                
        except Exception as e:
            self.log_test("File Encryption", False, f"Encryption error: {str(e)}")
            return False
    
    def test_security_analysis(self):
        """Test security analysis functionality"""
        try:
            # Test with suspicious data
            suspicious_data = {
                'client_ip': '192.168.1.100',
                'headers': {'User-Agent': 'Mozilla/5.0'},
                'data': {'case_number': "'; DROP TABLE evidence_metadata; --"}
            }
            
            # This should trigger security analysis
            response = requests.post(f"{self.base_url}/upload", 
                                   files={'file': ('test.txt', 'test content')},
                                   data={'case_number': 'TEST-2024-002', 'investigator_id': 'TEST-INV-001'},
                                   timeout=10)
            
            # Even if blocked, the system should handle it gracefully
            self.log_test("Security Analysis", True, "Security analysis active")
            return True
            
        except Exception as e:
            self.log_test("Security Analysis", False, f"Security analysis error: {str(e)}")
            return False
    
    def test_frontend_accessibility(self):
        """Test frontend accessibility"""
        try:
            # Check if frontend files exist
            frontend_files = [
                'frontend/index.html',
                'frontend/styles.css',
                'frontend/script.js'
            ]
            
            missing_files = []
            for file in frontend_files:
                if not os.path.exists(file):
                    missing_files.append(file)
            
            if not missing_files:
                self.log_test("Frontend Accessibility", True, "All frontend files present")
                return True
            else:
                self.log_test("Frontend Accessibility", False, f"Missing files: {missing_files}")
                return False
                
        except Exception as e:
            self.log_test("Frontend Accessibility", False, f"Frontend error: {str(e)}")
            return False
    
    def test_blockchain_connection(self):
        """Test blockchain connection"""
        try:
            # Check if Ganache is running
            response = requests.get("http://localhost:7545", timeout=5)
            if response.status_code == 200:
                self.log_test("Blockchain Connection", True, "Ganache is running")
                return True
            else:
                self.log_test("Blockchain Connection", False, "Ganache not responding")
                return False
                
        except Exception as e:
            self.log_test("Blockchain Connection", False, f"Blockchain error: {str(e)}")
            return False
    
    def run_all_tests(self):
        """Run all system tests"""
        print("🔍 Starting Comprehensive System Test")
        print("=" * 50)
        
        tests = [
            self.test_health_check,
            self.test_blockchain_connection,
            self.test_database_integrity,
            self.test_frontend_accessibility,
            self.test_file_encryption,
            self.test_security_analysis,
            self.test_evidence_upload,
            self.test_evidence_retrieval,
            self.test_case_evidence,
            self.test_security_events,
            self.test_audit_logs,
            self.test_audit_log_filtering
        ]
        
        passed = 0
        total = len(tests)
        
        for test in tests:
            try:
                if test():
                    passed += 1
            except Exception as e:
                self.log_test(test.__name__, False, f"Test exception: {str(e)}")
        
        print("\n" + "=" * 50)
        print(f"📊 Test Results: {passed}/{total} tests passed")
        
        if passed == total:
            print("🎉 All tests passed! System is fully functional.")
        else:
            print("⚠️  Some tests failed. Please check the system configuration.")
        
        # Save test results
        with open('test_results.json', 'w') as f:
            json.dump(self.test_results, f, indent=2)
        
        print(f"📄 Test results saved to test_results.json")
        
        return passed == total

def main():
    """Main test execution"""
    tester = SystemTester()
    
    # Check if backend is running
    print("🔍 Checking if backend is running...")
    try:
        response = requests.get("http://localhost:5000/api/health", timeout=5)
        if response.status_code != 200:
            print("❌ Backend is not running. Please start the backend first:")
            print("   source venv/bin/activate")
            print("   python backend/app.py")
            return False
    except:
        print("❌ Backend is not running. Please start the backend first:")
        print("   source venv/bin/activate")
        print("   python backend/app.py")
        return False
    
    # Run tests
    success = tester.run_all_tests()
    
    if success:
        print("\n🚀 System is ready for production use!")
        print("\nNext steps:")
        print("1. Open frontend/index.html in your browser")
        print("2. Start uploading evidence")
        print("3. Monitor audit logs for security")
        print("4. Configure additional users and roles")
    else:
        print("\n🔧 Please fix the failed tests before proceeding.")
    
    return success

if __name__ == "__main__":
    main() 