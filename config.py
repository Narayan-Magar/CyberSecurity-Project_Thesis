import os
import json
from typing import Optional

class Config:
    """Configuration management for the blockchain evidence system"""
    
    def __init__(self):
        self.load_config()
    
    def load_config(self):
        """Load configuration from files and environment variables"""
        # Load contract address from deployment-info.json
        # Handle paths correctly when running from different directories
        deployment_file_paths = [
            'deployment-info.json',  # From root directory
            '../deployment-info.json',  # From backend directory
            os.path.join(os.path.dirname(os.path.abspath(__file__)), 'deployment-info.json')  # Relative to config.py
        ]
        
        deployment_info = None
        for path in deployment_file_paths:
            try:
                with open(path, 'r') as f:
                    deployment_info = json.load(f)
                    break
            except FileNotFoundError:
                continue
        
        if deployment_info:
            self.CONTRACT_ADDRESS = deployment_info.get('contractAddress')
            self.DEPLOYER_ADDRESS = deployment_info.get('deployer')
            self.NETWORK = deployment_info.get('network', 'development')
        else:
            print("❌ deployment-info.json not found in any expected location.")
            self.CONTRACT_ADDRESS = None
            self.DEPLOYER_ADDRESS = None
            self.NETWORK = 'development'
        
        # Blockchain Configuration
        self.BLOCKCHAIN_URL = os.getenv('BLOCKCHAIN_URL', 'http://127.0.0.1:8545')
        self.PRIVATE_KEY = os.getenv('PRIVATE_KEY', '0x4f3edf983ac636a65a842ce7c78d9aa706d3b113bce9c46f30d7d21715b23b1d')
        self.ACCOUNT_ADDRESS = os.getenv('ACCOUNT_ADDRESS', '0x90F8bf6A479f320ead074411a4B0e7944Ea8c9C1')
        
        # Database Configuration
        self.DATABASE_URL = os.getenv('DATABASE_URL', 'sqlite:///evidence.db')
        self.UPLOAD_FOLDER = os.getenv('UPLOAD_FOLDER', 'uploads')
        
        # Flask Configuration
        self.FLASK_ENV = os.getenv('FLASK_ENV', 'development')
        self.FLASK_DEBUG = os.getenv('FLASK_DEBUG', 'False').lower() == 'true'
        self.SECRET_KEY = os.getenv('SECRET_KEY', 'your-secret-key-here-change-in-production')
        
        # Server Configuration
        self.HOST = os.getenv('HOST', '0.0.0.0')
        self.PORT = int(os.getenv('PORT', 5000))
        
        # Contract Build Path
        self.CONTRACT_BUILD_PATH = os.getenv('CONTRACT_BUILD_PATH', 'build/contracts/EvidenceStorage.json')
        
        # Audit System Configuration
        self.AUDIT_RETENTION_DAYS = int(os.getenv('AUDIT_RETENTION_DAYS', 365))
        self.MAX_AUDIT_LOGS = int(os.getenv('MAX_AUDIT_LOGS', 100000))
        
        # Network Configuration
        self.GANACHE_ACCOUNTS = [
            '0x90F8bf6A479f320ead074411a4B0e7944Ea8c9C1',
            '0xFFcf8FDEE72ac11b5c542428B35EEF5769C409f0', 
            '0x22d491Bde2303f2f43325b2108D26f1eAbA1e32b',
            '0xE11BA2b4D45Eaed5996Cd0823791E0C93114882d'
        ]
    
    def get_contract_address(self) -> Optional[str]:
        """Get the contract address from deployment info"""
        return self.CONTRACT_ADDRESS
    
    def update_contract_address(self, address: str):
        """Update the contract address in deployment-info.json"""
        try:
            deployment_info = {
                'contractAddress': address,
                'network': self.NETWORK,
                'deployedAt': self.get_current_timestamp(),
                'deployer': self.DEPLOYER_ADDRESS or self.ACCOUNT_ADDRESS,
                'blockNumber': 'unknown'
            }
            
            # Try to write to deployment-info.json in multiple locations
            deployment_file_paths = [
                'deployment-info.json',  # From root directory
                '../deployment-info.json',  # From backend directory
                os.path.join(os.path.dirname(os.path.abspath(__file__)), 'deployment-info.json')  # Relative to config.py
            ]
            
            # Use the first path that exists or the root path as default
            target_path = deployment_file_paths[0]
            for path in deployment_file_paths:
                if os.path.exists(path):
                    target_path = path
                    break
            
            with open(target_path, 'w') as f:
                json.dump(deployment_info, f, indent=2)
            
            self.CONTRACT_ADDRESS = address
            print(f"✅ Contract address updated to: {address}")
            return True
        except Exception as e:
            print(f"❌ Failed to update contract address: {e}")
            return False
    
    def get_current_timestamp(self):
        """Get current timestamp in ISO format"""
        from datetime import datetime
        return datetime.now().isoformat() + 'Z'
    
    def validate_config(self):
        """Validate that all required configuration is present"""
        errors = []
        
        if not self.CONTRACT_ADDRESS:
            errors.append("Contract address not found in deployment-info.json")
        
        # Check contract build file in multiple locations
        contract_build_paths = [
            self.CONTRACT_BUILD_PATH,
            os.path.join('..', self.CONTRACT_BUILD_PATH),
            os.path.join(os.path.dirname(os.path.abspath(__file__)), self.CONTRACT_BUILD_PATH)
        ]
        
        contract_build_found = False
        for path in contract_build_paths:
            if os.path.exists(path):
                self.CONTRACT_BUILD_PATH = path
                contract_build_found = True
                break
        
        if not contract_build_found:
            errors.append(f"Contract build file not found in any expected location: {self.CONTRACT_BUILD_PATH}")
        
        if not os.path.exists(self.UPLOAD_FOLDER):
            try:
                os.makedirs(self.UPLOAD_FOLDER, exist_ok=True)
                print(f"✅ Created upload folder: {self.UPLOAD_FOLDER}")
            except Exception as e:
                errors.append(f"Cannot create upload folder: {e}")
        
        if errors:
            print("❌ Configuration validation failed:")
            for error in errors:
                print(f"   - {error}")
            return False
        
        print("✅ Configuration validation successful")
        return True
    
    def print_config(self):
        """Print current configuration (excluding sensitive data)"""
        print("📋 Current Configuration:")
        print(f"   🔗 Blockchain URL: {self.BLOCKCHAIN_URL}")
        print(f"   📄 Contract Address: {self.CONTRACT_ADDRESS}")
        print(f"   🏪 Network: {self.NETWORK}")
        print(f"   📊 Database: {self.DATABASE_URL}")
        print(f"   📁 Upload Folder: {self.UPLOAD_FOLDER}")
        print(f"   🌐 Server: {self.HOST}:{self.PORT}")
        print(f"   🔍 Contract Build Path: {self.CONTRACT_BUILD_PATH}")

# Global configuration instance
config = Config() 