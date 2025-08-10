#!/bin/bash

# Blockchain Evidence Storage System - Start Script
# For Kathmandu Valley Cybercrime Investigation Unit

set -e  # Exit on any error

echo "🚀 Starting Blockchain Evidence Storage System..."
echo "================================================"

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

# Check if system is deployed
check_deployment() {
    print_header "🔍 Checking System Deployment..."
    
    # Check if contracts are compiled
    if [ ! -d "build/contracts" ]; then
        print_error "Contracts not compiled. Please run ./scripts/deploy.sh first."
        exit 1
    fi
    
    # Check if deployment info exists
    if [ ! -f "deployment-info.json" ]; then
        print_warning "Deployment info not found. System may not be properly deployed."
        print_status "Running deployment script..."
        ./scripts/deploy.sh
    fi
    
    print_status "System deployment verified"
}

# Check if Ganache is running
check_ganache() {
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

# Start Ganache if not running
start_ganache() {
    print_header "🚀 Starting Ganache..."
    
    if check_ganache; then
        print_status "Ganache is already running"
        return 0
    fi
    
    # Try to start ganache-cli
    if command -v ganache-cli &> /dev/null; then
        print_status "Starting ganache-cli..."
        ganache-cli --deterministic --accounts 10 --host 0.0.0.0 --port 8545 > logs/ganache.log 2>&1 &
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

# Start backend server
start_backend() {
    print_header "🐍 Starting Backend Server..."
    
    # Check if backend exists
    if [ ! -f "backend/working_app.py" ] && [ ! -f "backend/app.py" ]; then
        print_error "Backend application not found!"
        exit 1
    fi
    
    # Activate virtual environment
    if [ -d "venv" ]; then
        source venv/bin/activate
        print_status "Virtual environment activated"
    else
        print_error "Virtual environment not found. Please run ./scripts/deploy.sh first."
        exit 1
    fi
    
    # Create logs directory
    mkdir -p logs
    
    # Determine which backend file to use
    BACKEND_FILE="backend/app.py"
    if [ -f "backend/working_app.py" ]; then
        BACKEND_FILE="backend/working_app.py"
        print_status "Using working_app.py"
    fi
    
    # Start backend server
    print_status "Starting backend server..."
    python3 $BACKEND_FILE > logs/backend.log 2>&1 &
    BACKEND_PID=$!
    
    # Wait for backend to start
    sleep 3
    
    # Check if backend is running
    if curl -s http://127.0.0.1:5000/api/health > /dev/null 2>&1; then
        print_status "Backend server started successfully (PID: $BACKEND_PID)"
        echo $BACKEND_PID > backend.pid
        return 0
    else
        print_error "Failed to start backend server"
        print_status "Check logs/backend.log for details"
        return 1
    fi
}

# Display system information
display_system_info() {
    print_header "📊 System Information"
    print_header "===================="
    
    # Contract information
    if [ -f "deployment-info.json" ]; then
        CONTRACT_ADDRESS=$(cat deployment-info.json | grep -o '"contractAddress":"[^"]*' | cut -d'"' -f4)
        NETWORK=$(cat deployment-info.json | grep -o '"network":"[^"]*' | cut -d'"' -f4)
        DEPLOYED_AT=$(cat deployment-info.json | grep -o '"deployedAt":"[^"]*' | cut -d'"' -f4)
        
        print_status "Contract Address: $CONTRACT_ADDRESS"
        print_status "Network: $network"
        print_status "Deployed At: $DEPLOYED_AT"
    fi
    
    # Service URLs
    print_status "🌐 WEB APPLICATION READY!"
    echo "  ┌─────────────────────────────────────────────────────────────┐"
    echo "  │                                                             │"
    echo "  │  🔗 ACCESS YOUR SYSTEM AT: http://localhost:5000           │"
    echo "  │                                                             │"
    echo "  │  📱 Also accessible from network: http://0.0.0.0:5000      │"
    echo "  │                                                             │"
    echo "  └─────────────────────────────────────────────────────────────┘"
    echo ""
    print_status "Additional Service URLs:"
    echo "  🔍 Health Check: http://localhost:5000/api/health"
    echo "  ⛓️  Ganache RPC: http://localhost:8545"
    
    # Log files
    print_status "Log Files:"
    echo "  📊 Backend Logs: logs/backend.log"
    echo "  ⛓️  Ganache Logs: logs/ganache.log"
    echo "  🔒 Security Logs: logs/security.log"
}

# Health check
health_check() {
    print_header "🏥 Running Health Check..."
    
    # Check Ganache
    if check_ganache; then
        print_status "✅ Ganache: Running"
    else
        print_error "❌ Ganache: Not running"
        return 1
    fi
    
    # Check Backend
    if curl -s http://127.0.0.1:5000/api/health > /dev/null 2>&1; then
        print_status "✅ Backend: Running"
    else
        print_error "❌ Backend: Not running"
        return 1
    fi
    
    # Check contract deployment
    if [ -f "deployment-info.json" ]; then
        print_status "✅ Smart Contract: Deployed"
    else
        print_error "❌ Smart Contract: Not deployed"
        return 1
    fi
    
    print_status "🎉 All services are running successfully!"
    return 0
}

# Open web application
open_web_app() {
    print_header "🌐 Opening Web Application..."
    
    WEB_URL="http://localhost:5000"
    
    # Try to open in default browser
    if command -v xdg-open &> /dev/null; then
        xdg-open "$WEB_URL"
        print_status "Web application opened in browser"
    elif command -v open &> /dev/null; then
        open "$WEB_URL"
        print_status "Web application opened in browser"
    else
        print_status "Please open the following URL in your browser:"
        echo "  $WEB_URL"
    fi
}

# Main start function
main() {
    print_header "🌟 Blockchain Evidence Storage System Startup"
    print_header "=============================================="
    
    # Check deployment
    check_deployment
    
    # Start services
    start_ganache
    start_backend
    
    # Run health check
    if health_check; then
        display_system_info
        
        # Ask if user wants to open web application
        echo
        read -p "Do you want to open the web application in your browser? (y/n): " -n 1 -r
        echo
        if [[ $REPLY =~ ^[Yy]$ ]]; then
            open_web_app
        fi
        
        print_header "✅ System Started Successfully!"
        print_status "Your blockchain evidence storage system is now running!"
        print_status "Press Ctrl+C to stop all services"
        
        # Keep script running
        while true; do
            sleep 10
            # Check if services are still running
            if ! check_ganache || ! curl -s http://127.0.0.1:5000/api/health > /dev/null 2>&1; then
                print_warning "One or more services stopped running"
                break
            fi
        done
    else
        print_error "Health check failed. Please check the logs."
        exit 1
    fi
}

# Cleanup function
cleanup() {
    print_header "🧹 Cleaning up..."
    
    # Stop backend
    if [ -f "backend.pid" ]; then
        BACKEND_PID=$(cat backend.pid)
        if kill -0 $BACKEND_PID 2>/dev/null; then
            print_status "Stopping backend server (PID: $BACKEND_PID)..."
            kill $BACKEND_PID
            rm backend.pid
        fi
    fi
    
    # Stop Ganache
    if [ -f "ganache.pid" ]; then
        GANACHE_PID=$(cat ganache.pid)
        if kill -0 $GANACHE_PID 2>/dev/null; then
            print_status "Stopping Ganache (PID: $GANACHE_PID)..."
            kill $GANACHE_PID
            rm ganache.pid
        fi
    fi
    
    print_status "All services stopped"
}

# Set up signal handlers
trap cleanup EXIT INT TERM

# Run main function
main "$@" 