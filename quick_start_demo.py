#!/usr/bin/env python3
"""
Quick Start Demo for Blockchain Evidence Storage System
This script demonstrates how to start the web application
"""

import os
import sys
import time
import subprocess
import requests
from pathlib import Path

def print_header(text):
    print("=" * 80)
    print(f"🌟 {text}")
    print("=" * 80)

def print_status(text):
    print(f"✅ {text}")

def print_error(text):
    print(f"❌ {text}")

def print_info(text):
    print(f"ℹ️  {text}")

def check_prerequisites():
    """Check if all prerequisites are met"""
    print_header("CHECKING PREREQUISITES")
    
    # Check Python
    try:
        python_version = sys.version_info
        if python_version.major >= 3 and python_version.minor >= 8:
            print_status(f"Python {python_version.major}.{python_version.minor} ✓")
        else:
            print_error("Python 3.8+ required")
            return False
    except:
        print_error("Python not found")
        return False
    
    # Check required directories
    required_dirs = ['backend', 'frontend', 'contracts', 'scripts']
    for dir_name in required_dirs:
        if Path(dir_name).exists():
            print_status(f"Directory {dir_name}/ ✓")
        else:
            print_error(f"Directory {dir_name}/ not found")
            return False
    
    # Check required files
    required_files = [
        'backend/working_app.py',
        'frontend/index.html',
        'frontend/styles.css',
        'frontend/script.js'
    ]
    
    for file_path in required_files:
        if Path(file_path).exists():
            print_status(f"File {file_path} ✓")
        else:
            print_error(f"File {file_path} not found")
            return False
    
    return True

def start_web_application():
    """Start the web application"""
    print_header("STARTING WEB APPLICATION")
    
    # Change to backend directory
    os.chdir('backend')
    
    print_info("Starting Flask web server...")
    print_info("This will serve both the API and the frontend interface")
    print()
    
    # Start the application
    try:
        subprocess.run([sys.executable, 'working_app.py'], check=True)
    except KeyboardInterrupt:
        print("\n🛑 Server stopped by user")
    except subprocess.CalledProcessError as e:
        print_error(f"Failed to start server: {e}")
    except Exception as e:
        print_error(f"Unexpected error: {e}")

def main():
    """Main function"""
    print_header("BLOCKCHAIN EVIDENCE STORAGE SYSTEM - QUICK START")
    print()
    print("This demo will:")
    print("1. Check system prerequisites")
    print("2. Start the web application")
    print("3. Provide access URL")
    print()
    
    input("Press Enter to continue...")
    print()
    
    # Check prerequisites
    if not check_prerequisites():
        print_error("Prerequisites not met. Please check the installation.")
        sys.exit(1)
    
    print()
    print_status("All prerequisites met!")
    print()
    
    print_info("IMPORTANT: The web application will start and display:")
    print("   🔗 ACCESS URL: http://localhost:5000")
    print("   📱 Network URL: http://0.0.0.0:5000")
    print()
    print_info("Features available in the web interface:")
    print("   • Upload digital evidence")
    print("   • View evidence library")
    print("   • Case management")
    print("   • Security monitoring")
    print("   • Analytics dashboard")
    print("   • Audit logs")
    print()
    
    input("Press Enter to start the web application...")
    print()
    
    # Start web application
    start_web_application()

if __name__ == '__main__':
    main() 