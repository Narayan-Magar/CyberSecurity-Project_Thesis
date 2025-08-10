# 🚀 Blockchain Evidence Storage System - Complete Startup Guide

## For Kathmandu Valley Cybercrime Investigation Unit

This guide will help you set up and start the complete blockchain-based digital evidence storage system from scratch.

---

## 📋 Prerequisites

Before starting, ensure you have the following installed:

### Required Software:
- **Node.js 16+** - [Download here](https://nodejs.org/)
- **Python 3.8+** - [Download here](https://www.python.org/)
- **Git** - [Download here](https://git-scm.com/)

### Verify Installation:
```bash
node --version    # Should show v16.0.0 or higher
python3 --version # Should show 3.8.0 or higher
git --version     # Should show git version
```

---

## 🏗️ System Architecture

Our system consists of:
- **Smart Contract** (Solidity) - Deployed on Ethereum blockchain
- **Backend API** (Python/Flask) - Handles business logic and database
- **Frontend UI** (HTML/CSS/JS) - User interface for investigators
- **Ganache** - Local blockchain for development
- **SQLite Database** - Stores metadata and audit logs

---

## 🚀 Quick Start (Automated)

### Method 1: One-Command Setup
```bash
# Clone and setup everything automatically
./scripts/deploy.sh
```

### Method 2: Start System
```bash
# Start all services
./scripts/start.sh
```

### Method 3: Stop System
```bash
# Stop all services
./scripts/stop.sh
```

---

## 📝 Manual Setup (Step by Step)

If you prefer to understand each step:

### Step 1: Install Dependencies
```bash
# Install Node.js dependencies
npm install

# Create Python virtual environment
python3 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install Python dependencies
pip install -r requirements.txt
```

### Step 2: Start Blockchain Network
```bash
# Start Ganache (local blockchain)
ganache-cli --deterministic --accounts 10 --host 0.0.0.0 --port 8545
```

### Step 3: Compile and Deploy Smart Contracts
```bash
# Compile contracts
npx truffle compile

# Deploy to local network
npx truffle migrate --reset --network development
```

### Step 4: Initialize Database
```bash
# Activate virtual environment
source venv/bin/activate

# Create necessary directories
mkdir -p uploads logs

# Initialize database (if script exists)
python3 backend/init_db.py
```

### Step 5: Start Backend Server
```bash
# Start the Flask backend
python3 backend/working_app.py
```

### Step 6: Access Web Application
```bash
# The backend will display the web URL when it starts
# Open your browser and go to: http://localhost:5000
```

---

## 🔧 Configuration

### Network Configuration
Edit `truffle-config.js` to modify blockchain settings:
```javascript
networks: {
  development: {
    host: "127.0.0.1",
    port: 8545,
    network_id: "*"
  }
}
```

### Backend Configuration
Edit `backend/working_app.py` to modify:
- Database settings
- API endpoints
- Security configurations

### Frontend Configuration
Edit `frontend/script.js` to modify:
- Contract address (auto-updated after deployment)
- Web3 provider settings
- UI configurations

---

## 🧪 Testing

### Run All Tests
```bash
# Test smart contracts
npx truffle test

# Test backend system
python3 test_system.py

# Test specific components
python3 simple_test.py
```

### Health Check
```bash
# Check if all services are running
curl http://localhost:5000/api/health

# Or use npm script
npm run health
```

---

## 📊 System URLs

After successful startup, access these URLs:

- **🌐 WEB APPLICATION**: `http://localhost:5000` (Main interface)
- **🔍 Health Check**: `http://localhost:5000/api/health`
- **⛓️ Ganache RPC**: `http://localhost:8545`
- **📱 Network Access**: `http://0.0.0.0:5000` (Accessible from other devices)

---

## 🔐 User Roles and Access

The system supports three user roles:

1. **INVESTIGATOR_ROLE** - Can upload and access evidence
2. **ADMIN_ROLE** - Can manage system and users
3. **LEGAL_AUTHORITY_ROLE** - Can access all evidence for legal proceedings

### Default Test Accounts
When deployed on development network:
- Account 0: Admin (all roles)
- Account 1: Investigator role
- Account 2: Legal authority role

---

## 🗂️ System Features

### Evidence Management
- ✅ Upload digital evidence files
- ✅ Store evidence metadata on blockchain
- ✅ File encryption and security
- ✅ Chain of custody tracking
- ✅ Case number association

### Security Features
- ✅ Role-based access control
- ✅ Attack detection (SQL injection, XSS, etc.)
- ✅ Rate limiting
- ✅ Comprehensive audit logging
- ✅ File integrity verification

### Audit System
- ✅ Complete action logging
- ✅ User activity tracking
- ✅ Export audit reports
- ✅ Search and filter logs
- ✅ Real-time statistics

### User Interface
- ✅ Modern responsive design
- ✅ Evidence upload interface
- ✅ Case management
- ✅ Audit log viewer
- ✅ Security dashboard
- ✅ Statistics overview

---

## 🐛 Troubleshooting

### Common Issues:

#### 1. "Port 8545 already in use"
```bash
# Kill existing Ganache process
pkill -f ganache-cli
# Or use our stop script
./scripts/stop.sh
```

#### 2. "Module not found" errors
```bash
# Reinstall dependencies
npm install
pip install -r requirements.txt
```

#### 3. "Contract not deployed"
```bash
# Redeploy contracts
npx truffle migrate --reset
```

#### 4. "Backend not starting"
```bash
# Check logs
tail -f logs/backend.log

# Check virtual environment
source venv/bin/activate
python3 backend/working_app.py
```

#### 5. "Frontend not loading contract"
```bash
# Check deployment info
cat deployment-info.json

# Update contract address in frontend
# Address is auto-updated after deployment
```

---

## 📁 Project Structure

```
blockchain-evidence-storage/
├── contracts/              # Smart contracts
│   ├── EvidenceStorage.sol # Main evidence contract
│   └── Migrations.sol      # Truffle migrations
├── migrations/             # Deployment scripts
│   ├── 1_initial_migration.js
│   └── 2_deploy_evidence_storage.js
├── backend/                # Python backend
│   ├── working_app.py     # Main Flask application
│   └── minimal_test.py    # Test backend
├── frontend/               # Web interface
│   ├── index.html         # Main UI
│   ├── styles.css         # Styling
│   └── script.js          # Frontend logic
├── scripts/                # Deployment scripts
│   ├── deploy.sh          # Full deployment
│   ├── start.sh           # Start system
│   └── stop.sh            # Stop system
├── test/                   # Test files
├── logs/                   # Log files
├── uploads/                # Evidence files
└── venv/                   # Python virtual environment
```

---

## 🔄 Development Workflow

### Daily Development:
1. Start system: `./scripts/start.sh`
2. Make changes to code
3. Test changes: `python3 test_system.py`
4. Stop system: `./scripts/stop.sh`

### After Code Changes:
1. Recompile contracts: `npx truffle compile`
2. Redeploy: `npx truffle migrate --reset`
3. Restart backend: `python3 backend/working_app.py`
4. Refresh frontend in browser

---

## 📞 Support

If you encounter issues:

1. **Check logs**: `logs/backend.log`, `logs/ganache.log`
2. **Run health check**: `curl http://localhost:5000/api/health`
3. **Verify services**: `ps aux | grep -E "(ganache|python)"`
4. **Check deployment**: `cat deployment-info.json`

---

## 🎯 Next Steps

After successful setup:

1. **Customize** the system for your specific needs
2. **Add users** and assign appropriate roles
3. **Configure** security settings
4. **Train** investigators on system usage
5. **Set up** regular backups
6. **Monitor** system performance

---

## ✅ System Status Checklist

Before using the system, verify:

- [ ] Ganache is running (port 8545)
- [ ] Smart contracts are deployed
- [ ] Backend server is running (port 5000)
- [ ] Database is initialized
- [ ] Frontend is accessible
- [ ] All tests pass
- [ ] Audit logging is working
- [ ] Security features are active

---

**🌟 Your Blockchain Evidence Storage System is now ready for the Kathmandu Valley Cybercrime Investigation Unit!**

For additional support or customization, refer to the system documentation or contact the development team. 