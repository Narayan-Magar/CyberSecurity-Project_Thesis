#!/bin/bash

# Blockchain-Based Secure Digital Evidence Storage System
# Setup Script for Kathmandu Valley Cybercrime Unit

set -e

echo "=========================================="
echo "Blockchain Digital Evidence Storage System"
echo "Setup Script - Kathmandu Valley"
echo "=========================================="

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Function to print colored output
print_status() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

print_success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1"
}

print_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

print_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# Check if running as root
if [[ $EUID -eq 0 ]]; then
   print_error "This script should not be run as root"
   exit 1
fi

# Check system requirements
print_status "Checking system requirements..."

# Check Python version
if command -v python3 &> /dev/null; then
    PYTHON_VERSION=$(python3 --version | cut -d' ' -f2)
    print_success "Python3 found: $PYTHON_VERSION"
else
    print_error "Python3 is required but not installed"
    exit 1
fi

# Check Node.js version
if command -v node &> /dev/null; then
    NODE_VERSION=$(node --version)
    print_success "Node.js found: $NODE_VERSION"
else
    print_error "Node.js is required but not installed"
    exit 1
fi

# Check npm version
if command -v npm &> /dev/null; then
    NPM_VERSION=$(npm --version)
    print_success "npm found: $NPM_VERSION"
else
    print_error "npm is required but not installed"
    exit 1
fi

# Create necessary directories
print_status "Creating project directories..."
mkdir -p logs
mkdir -p uploads
mkdir -p backend
mkdir -p frontend
mkdir -p contracts
mkdir -p migrations
mkdir -p test
mkdir -p scripts
mkdir -p config
mkdir -p docs

print_success "Directories created successfully"

# Install Python dependencies
print_status "Installing Python dependencies..."
if [ -f "requirements.txt" ]; then
    pip3 install -r requirements.txt
    print_success "Python dependencies installed"
else
    print_warning "requirements.txt not found, skipping Python dependencies"
fi

# Install Node.js dependencies
print_status "Installing Node.js dependencies..."
if [ -f "package.json" ]; then
    npm install
    print_success "Node.js dependencies installed"
else
    print_warning "package.json not found, skipping Node.js dependencies"
fi

# Install Truffle globally if not already installed
if ! command -v truffle &> /dev/null; then
    print_status "Installing Truffle globally..."
    npm install -g truffle
    print_success "Truffle installed globally"
else
    print_success "Truffle already installed"
fi

# Install Ganache CLI globally if not already installed
if ! command -v ganache-cli &> /dev/null; then
    print_status "Installing Ganache CLI globally..."
    npm install -g ganache-cli
    print_success "Ganache CLI installed globally"
else
    print_success "Ganache CLI already installed"
fi

# Create environment file
print_status "Creating environment configuration..."
cat > .env << EOF
# Blockchain Configuration
GANACHE_URL=http://127.0.0.1:7545
NETWORK_ID=5777

# Security Configuration
SECRET_KEY=$(openssl rand -hex 32)
ENCRYPTION_KEY=$(openssl rand -base64 32)

# Database Configuration
DATABASE_PATH=backend/evidence.db

# File Upload Configuration
MAX_FILE_SIZE=104857600
UPLOAD_FOLDER=uploads

# Logging Configuration
LOG_LEVEL=INFO
LOG_FILE=logs/backend.log

# Kathmandu Valley Specific Configuration
CASE_NUMBER_PREFIX=KV
LOCATION_DEFAULT=Kathmandu Valley
EOF

print_success "Environment file created"

# Create systemd service file for production deployment
print_status "Creating systemd service file..."
sudo tee /etc/systemd/system/evidence-storage.service > /dev/null << EOF
[Unit]
Description=Blockchain Digital Evidence Storage System
After=network.target

[Service]
Type=simple
User=$USER
WorkingDirectory=$(pwd)
Environment=PATH=$(pwd)/node_modules/.bin:/usr/local/bin:/usr/bin:/bin
ExecStart=/usr/bin/python3 backend/app.py
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
EOF

print_success "Systemd service file created"

# Create startup script
print_status "Creating startup script..."
cat > start.sh << 'EOF'
#!/bin/bash

# Blockchain Digital Evidence Storage System - Startup Script

set -e

echo "Starting Blockchain Digital Evidence Storage System..."

# Check if Ganache is running
if ! pgrep -f "ganache-cli" > /dev/null; then
    echo "Starting Ganache..."
    ganache-cli --port 7545 --network-id 5777 --accounts 10 --defaultBalanceEther 1000 &
    sleep 5
fi

# Deploy smart contracts
echo "Deploying smart contracts..."
truffle migrate --reset --network development

# Start backend server
echo "Starting backend server..."
python3 backend/app.py &
BACKEND_PID=$!

# Wait for backend to start
sleep 3

# Open frontend in browser
echo "Opening frontend..."
if command -v xdg-open &> /dev/null; then
    xdg-open frontend/index.html
elif command -v open &> /dev/null; then
    open frontend/index.html
else
    echo "Please open frontend/index.html in your browser"
fi

echo "System started successfully!"
echo "Backend PID: $BACKEND_PID"
echo "Frontend: frontend/index.html"
echo "Ganache: http://localhost:7545"

# Wait for user to stop
echo "Press Ctrl+C to stop the system"
trap "echo 'Stopping system...'; kill $BACKEND_PID; pkill -f ganache-cli; exit" INT
wait
EOF

chmod +x start.sh
print_success "Startup script created"

# Create stop script
print_status "Creating stop script..."
cat > stop.sh << 'EOF'
#!/bin/bash

echo "Stopping Blockchain Digital Evidence Storage System..."

# Stop backend
pkill -f "python3 backend/app.py" || true

# Stop Ganache
pkill -f "ganache-cli" || true

echo "System stopped successfully!"
EOF

chmod +x stop.sh
print_success "Stop script created"

# Create backup script
print_status "Creating backup script..."
cat > backup.sh << 'EOF'
#!/bin/bash

# Backup script for evidence storage system

BACKUP_DIR="backups/$(date +%Y%m%d_%H%M%S)"
mkdir -p "$BACKUP_DIR"

echo "Creating backup in $BACKUP_DIR..."

# Backup database
if [ -f "backend/evidence.db" ]; then
    cp backend/evidence.db "$BACKUP_DIR/"
    echo "Database backed up"
fi

# Backup uploaded files
if [ -d "uploads" ]; then
    cp -r uploads "$BACKUP_DIR/"
    echo "Uploaded files backed up"
fi

# Backup logs
if [ -d "logs" ]; then
    cp -r logs "$BACKUP_DIR/"
    echo "Logs backed up"
fi

# Create backup info
cat > "$BACKUP_DIR/backup_info.txt" << BACKUP_INFO
Backup created: $(date)
System version: 1.0.0
Backup location: $BACKUP_DIR
BACKUP_INFO

echo "Backup completed successfully!"
echo "Backup location: $BACKUP_DIR"
EOF

chmod +x backup.sh
print_success "Backup script created"

# Create security configuration
print_status "Creating security configuration..."
cat > config/security.json << EOF
{
    "rate_limiting": {
        "requests_per_minute": 100,
        "burst_size": 20
    },
    "file_validation": {
        "allowed_extensions": [".pdf", ".doc", ".docx", ".jpg", ".jpeg", ".png", ".mp4", ".avi", ".mp3", ".wav", ".log", ".txt"],
        "max_file_size_mb": 100,
        "scan_for_malware": true
    },
    "authentication": {
        "session_timeout_minutes": 30,
        "max_failed_attempts": 5,
        "lockout_duration_minutes": 15
    },
    "encryption": {
        "algorithm": "AES-256-GCM",
        "key_rotation_days": 90
    },
    "audit_logging": {
        "enabled": true,
        "retention_days": 365,
        "log_level": "INFO"
    }
}
EOF

print_success "Security configuration created"

# Create documentation
print_status "Creating documentation..."
cat > docs/SETUP.md << 'EOF'
# Setup Documentation

## System Requirements

- Python 3.8+
- Node.js 16+
- npm 8+
- 4GB RAM minimum
- 10GB free disk space

## Installation

1. Clone the repository
2. Run the setup script: `./setup.sh`
3. Start the system: `./start.sh`

## Configuration

The system uses the following configuration files:

- `.env`: Environment variables
- `config/security.json`: Security settings
- `truffle-config.js`: Blockchain configuration

## Usage

### Starting the System

```bash
./start.sh
```

### Stopping the System

```bash
./stop.sh
```

### Creating Backups

```bash
./backup.sh
```

## Security Features

- Role-based access control
- File encryption
- Audit logging
- Rate limiting
- Attack detection

## Legal Compliance

This system is designed to meet digital evidence standards for court admissibility in Kathmandu Valley.
EOF

print_success "Documentation created"

# Set proper permissions
print_status "Setting file permissions..."
chmod 600 .env
chmod 644 config/security.json
chmod 755 *.sh

print_success "File permissions set"

# Final setup verification
print_status "Verifying setup..."

# Check if all required files exist
REQUIRED_FILES=(
    "backend/app.py"
    "frontend/index.html"
    "frontend/styles.css"
    "frontend/script.js"
    "contracts/EvidenceStorage.sol"
    "truffle-config.js"
    "package.json"
    "requirements.txt"
)

for file in "${REQUIRED_FILES[@]}"; do
    if [ -f "$file" ]; then
        print_success "✓ $file"
    else
        print_warning "⚠ $file (not found)"
    fi
done

print_status "Setup verification completed"

echo ""
echo "=========================================="
echo "Setup completed successfully!"
echo "=========================================="
echo ""
echo "Next steps:"
echo "1. Start the system: ./start.sh"
echo "2. Open frontend/index.html in your browser"
echo "3. Configure additional users and roles"
echo "4. Review security settings in config/security.json"
echo ""
echo "For more information, see docs/SETUP.md"
echo ""
echo "System will be available at:"
echo "- Frontend: file://$(pwd)/frontend/index.html"
echo "- Backend API: http://localhost:5000"
echo "- Ganache: http://localhost:7545"
echo "" 