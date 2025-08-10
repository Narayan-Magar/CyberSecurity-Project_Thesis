#!/bin/bash

# Blockchain Evidence Storage System - Deployment Script
# For Kathmandu Valley Cybercrime Investigation Unit

set -e  # Exit on any error

echo "🚀 Starting Blockchain Evidence Storage System Deployment..."
echo "=================================================="

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Function to print colored output
print_status() {
    echo -e "${GREEN}[INFO]${NC} $1"
}

print_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

print_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

print_header() {
    echo -e "${BLUE}$1${NC}"
}

# Check if Node.js is installed
check_nodejs() {
    if ! command -v node &> /dev/null; then
        print_error "Node.js is not installed. Please install Node.js 16+ first."
        exit 1
    fi
    
    NODE_VERSION=$(node --version | cut -d'v' -f2)
    print_status "Node.js version: $NODE_VERSION"
}

# Check if Python is installed
check_python() {
    if ! command -v python3 &> /dev/null; then
        print_error "Python 3 is not installed. Please install Python 3.8+ first."
        exit 1
    fi
    
    PYTHON_VERSION=$(python3 --version | cut -d' ' -f2)
    print_status "Python version: $PYTHON_VERSION"
}

# Install Node.js dependencies
install_node_deps() {
    print_header "📦 Installing Node.js Dependencies..."
    
    if [ ! -f "package.json" ]; then
        print_error "package.json not found!"
        exit 1
    fi
    
    npm install
    
    # Ensure OpenZeppelin is installed
    if [ ! -d "node_modules/@openzeppelin" ]; then
        print_status "Installing OpenZeppelin contracts..."
        npm install @openzeppelin/contracts
    fi
    
    print_status "Node.js dependencies installed successfully"
}

# Install Python dependencies
install_python_deps() {
    print_header "🐍 Installing Python Dependencies..."
    
    # Activate virtual environment if it exists
    if [ -d "venv" ]; then
        source venv/bin/activate
        print_status "Virtual environment activated"
    else
        print_warning "Virtual environment not found. Creating one..."
        python3 -m venv venv
        source venv/bin/activate
        print_status "Virtual environment created and activated"
    fi
    
    if [ -f "requirements.txt" ]; then
        pip install -r requirements.txt
        print_status "Python dependencies installed successfully"
    else
        print_warning "requirements.txt not found"
    fi
}

# Check if Ganache is running
check_ganache() {
    print_header "🔍 Checking Ganache Status..."
    
    if curl -s http://127.0.0.1:8545 > /dev/null 2>&1; then
        print_status "Ganache is running on port 8545"
        return 0
    elif curl -s http://127.0.0.1:7545 > /dev/null 2>&1; then
        print_status "Ganache is running on port 7545"
        return 0
    else
        print_warning "Ganache is not running"
        return 1
    fi
}

# Start Ganache
start_ganache() {
    print_header "🚀 Starting Ganache..."
    
    if check_ganache; then
        print_status "Ganache is already running"
        return 0
    fi
    
    # Try to start ganache-cli
    if command -v ganache-cli &> /dev/null; then
        print_status "Starting ganache-cli..."
        ganache-cli --deterministic --accounts 10 --host 0.0.0.0 --port 8545 &
        GANACHE_PID=$!
        
        # Wait for Ganache to start
        sleep 5
        
        if check_ganache; then
            print_status "Ganache started successfully (PID: $GANACHE_PID)"
            echo $GANACHE_PID > ganache.pid
            return 0
        else
            print_error "Failed to start Ganache"
            return 1
        fi
    else
        print_error "ganache-cli not found. Please install it with: npm install -g ganache-cli"
        return 1
    fi
}

# Compile contracts
compile_contracts() {
    print_header "🔨 Compiling Smart Contracts..."
    
    if [ ! -f "truffle-config.js" ]; then
        print_error "truffle-config.js not found!"
        exit 1
    fi
    
    npx truffle compile
    print_status "Smart contracts compiled successfully"
}

# Deploy contracts
deploy_contracts() {
    print_header "🚀 Deploying Smart Contracts..."
    
    # Check if contracts directory exists
    if [ ! -d "contracts" ]; then
        print_error "contracts directory not found!"
        exit 1
    fi
    
    # Check if migrations directory exists
    if [ ! -d "migrations" ]; then
        print_error "migrations directory not found!"
        exit 1
    fi
    
    # Deploy contracts
    npx truffle migrate --reset --network development
    
    if [ $? -eq 0 ]; then
        print_status "Smart contracts deployed successfully"
        
        # Display deployment info if available
        if [ -f "deployment-info.json" ]; then
            print_status "Deployment information:"
            cat deployment-info.json
        fi
    else
        print_error "Contract deployment failed"
        exit 1
    fi
}

# Setup database
setup_database() {
    print_header "🗄️ Setting Up Database..."
    
    # Activate virtual environment
    if [ -d "venv" ]; then
        source venv/bin/activate
    fi
    
    # Create necessary directories
    mkdir -p uploads logs
    
    # Initialize database (if init script exists)
    if [ -f "backend/init_db.py" ]; then
        python3 backend/init_db.py
        print_status "Database initialized successfully"
    else
        print_status "Database initialization script not found, skipping..."
    fi
}

# Run tests
run_tests() {
    print_header "🧪 Running Tests..."
    
    # Test smart contracts
    if [ -d "test" ] && [ "$(ls -A test)" ]; then
        print_status "Running smart contract tests..."
        npx truffle test
    else
        print_warning "No smart contract tests found"
    fi
    
    # Test backend
    if [ -f "test_system.py" ]; then
        print_status "Running system tests..."
        if [ -d "venv" ]; then
            source venv/bin/activate
        fi
        python3 test_system.py
    else
        print_warning "System tests not found"
    fi
}

# Main deployment function
main() {
    print_header "🌟 Blockchain Evidence Storage System Deployment"
    print_header "=================================================="
    
    # Check prerequisites
    check_nodejs
    check_python
    
    # Install dependencies
    install_node_deps
    install_python_deps
    
    # Start Ganache
    start_ganache
    
    # Compile and deploy contracts
    compile_contracts
    deploy_contracts
    
    # Setup database
    setup_database
    
    # Run tests (optional)
    read -p "Do you want to run tests? (y/n): " -n 1 -r
    echo
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        run_tests
    fi
    
    print_header "✅ Deployment Complete!"
    print_status "Your blockchain evidence storage system is ready!"
    print_status "Next steps:"
    echo "  1. Start the backend server: ./scripts/start.sh"
    echo "  2. Open frontend/index.html in your browser"
    echo "  3. Access the system with the deployed contract address"
    
    if [ -f "deployment-info.json" ]; then
        CONTRACT_ADDRESS=$(cat deployment-info.json | grep -o '"contractAddress":"[^"]*' | cut -d'"' -f4)
        print_status "Contract Address: $CONTRACT_ADDRESS"
    fi
}

# Trap to cleanup on exit
cleanup() {
    if [ -f "ganache.pid" ]; then
        GANACHE_PID=$(cat ganache.pid)
        if kill -0 $GANACHE_PID 2>/dev/null; then
            print_status "Stopping Ganache (PID: $GANACHE_PID)..."
            kill $GANACHE_PID
            rm ganache.pid
        fi
    fi
}

trap cleanup EXIT

# Run main function
main "$@" 