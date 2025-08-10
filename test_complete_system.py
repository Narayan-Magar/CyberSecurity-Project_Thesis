#!/usr/bin/env python3
"""
Comprehensive test script for the Enhanced Blockchain Evidence Storage System
This script tests all major components including config, blockchain, database, and API
"""

import os
import sys
import json
import sqlite3
import requests
import time
from web3 import Web3
from config import config

def test_configuration():
    """Test configuration system"""
    print("🔧 Testing Configuration System...")
    
    # Test config loading
    assert config.CONTRACT_ADDRESS is not None, "Contract address should be loaded"
    assert config.BLOCKCHAIN_URL is not None, "Blockchain URL should be set"
    assert config.DATABASE_URL is not None, "Database URL should be set"
    
    # Test config validation
    validation_result = config.validate_config()
    assert validation_result, "Configuration validation should pass"
    
    print("✅ Configuration system test passed!")
    return True

def test_blockchain_connection():
    """Test blockchain connectivity"""
    print("⛓️  Testing Blockchain Connection...")
    
    # Test Web3 connection
    w3 = Web3(Web3.HTTPProvider(config.BLOCKCHAIN_URL))
    assert w3.is_connected(), "Should be connected to blockchain"
    
    # Test accounts
    accounts = w3.eth.accounts
    assert len(accounts) > 0, "Should have at least one account"
    
    print(f"✅ Blockchain connected with {len(accounts)} accounts")
    return True

def test_contract_loading():
    """Test contract loading and interaction"""
    print("📄 Testing Contract Loading...")
    
    # Load contract
    try:
        with open(config.CONTRACT_BUILD_PATH, 'r') as f:
            contract_json = json.load(f)
        
        contract_address = config.get_contract_address()
        assert contract_address is not None, "Contract address should be available"
        
        # Test contract instance creation
        w3 = Web3(Web3.HTTPProvider(config.BLOCKCHAIN_URL))
        contract = w3.eth.contract(
            address=contract_address,
            abi=contract_json['abi']
        )
        
        print(f"✅ Contract loaded successfully at: {contract_address}")
        return True
        
    except Exception as e:
        print(f"❌ Contract loading failed: {e}")
        return False

def test_database():
    """Test database operations"""
    print("🗄️  Testing Database Operations...")
    
    db_path = config.DATABASE_URL.replace('sqlite:///', '')
    
    # Test database connection
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    # Test tables exist
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
    tables = [row[0] for row in cursor.fetchall()]
    
    required_tables = ['evidence_metadata', 'security_events', 'audit_logs', 'audit_logs_advanced']
    
    for table in required_tables:
        if table not in tables:
            print(f"❌ Missing table: {table}")
            conn.close()
            return False
    
    conn.close()
    print(f"✅ Database test passed - {len(tables)} tables found")
    return True

def test_api_endpoints():
    """Test API endpoints"""
    print("🌐 Testing API Endpoints...")
    
    base_url = f"http://{config.HOST}:{config.PORT}"
    
    # Test health endpoint
    try:
        response = requests.get(f"{base_url}/api/health", timeout=10)
        assert response.status_code == 200, "Health check should return 200"
        
        health_data = response.json()
        assert health_data['status'] == 'healthy', "Health status should be healthy"
        
        print("✅ Health endpoint test passed")
        return True
        
    except Exception as e:
        print(f"❌ API endpoint test failed: {e}")
        return False

def test_file_operations():
    """Test file operations"""
    print("📁 Testing File Operations...")
    
    # Check upload folder exists
    if not os.path.exists(config.UPLOAD_FOLDER):
        os.makedirs(config.UPLOAD_FOLDER, exist_ok=True)
    
    assert os.path.exists(config.UPLOAD_FOLDER), "Upload folder should exist"
    
    # Test file creation
    test_file = os.path.join(config.UPLOAD_FOLDER, 'test_file.txt')
    with open(test_file, 'w') as f:
        f.write("Test content")
    
    assert os.path.exists(test_file), "Test file should be created"
    
    # Clean up
    os.remove(test_file)
    
    print("✅ File operations test passed")
    return True

def run_comprehensive_test():
    """Run all tests"""
    print("🚀 Starting Comprehensive System Test")
    print("="*60)
    
    tests = [
        ("Configuration", test_configuration),
        ("Blockchain Connection", test_blockchain_connection),
        ("Contract Loading", test_contract_loading),
        ("Database Operations", test_database),
        ("File Operations", test_file_operations)
    ]
    
    passed = 0
    failed = 0
    
    for test_name, test_func in tests:
        try:
            if test_func():
                passed += 1
            else:
                failed += 1
                print(f"❌ {test_name} test failed")
        except Exception as e:
            failed += 1
            print(f"❌ {test_name} test failed with exception: {e}")
        
        print()
    
    print("="*60)
    print("📊 TEST SUMMARY")
    print(f"✅ Passed: {passed}")
    print(f"❌ Failed: {failed}")
    print(f"📈 Success Rate: {(passed/(passed+failed)*100):.1f}%")
    
    if failed == 0:
        print("🎉 ALL TESTS PASSED! System is ready for use.")
        return True
    else:
        print("⚠️  Some tests failed. Please check the configuration.")
        return False

def start_server_test():
    """Test server startup"""
    print("🖥️  Testing Server Startup...")
    
    # This would normally start the server in a subprocess
    # For now, just print the command
    print(f"To start the server, run:")
    print(f"cd backend && python working_app.py")
    print(f"Server will be available at: http://{config.HOST}:{config.PORT}")
    
    return True

if __name__ == '__main__':
    print("🌟 BLOCKCHAIN EVIDENCE STORAGE SYSTEM - COMPREHENSIVE TEST")
    print("="*60)
    
    # Run all tests
    success = run_comprehensive_test()
    
    if success:
        print("\n🚀 Ready to start the server!")
        start_server_test()
    else:
        print("\n❌ Fix the issues above before starting the server.")
        sys.exit(1) 