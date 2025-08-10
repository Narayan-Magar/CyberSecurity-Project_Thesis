#!/bin/bash

# Blockchain Evidence Storage System - Stop Script
# For Kathmandu Valley Cybercrime Investigation Unit

echo "🛑 Stopping Blockchain Evidence Storage System..."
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

# Stop backend server
stop_backend() {
    print_header "🐍 Stopping Backend Server..."
    
    if [ -f "backend.pid" ]; then
        BACKEND_PID=$(cat backend.pid)
        if kill -0 $BACKEND_PID 2>/dev/null; then
            print_status "Stopping backend server (PID: $BACKEND_PID)..."
            kill $BACKEND_PID
            
            # Wait for process to stop
            sleep 2
            
            if kill -0 $BACKEND_PID 2>/dev/null; then
                print_warning "Backend server still running, force killing..."
                kill -9 $BACKEND_PID
            fi
            
            rm backend.pid
            print_status "Backend server stopped"
        else
            print_warning "Backend server not running"
            rm backend.pid
        fi
    else
        print_warning "Backend PID file not found"
    fi
}

# Stop Ganache
stop_ganache() {
    print_header "⛓️  Stopping Ganache..."
    
    if [ -f "ganache.pid" ]; then
        GANACHE_PID=$(cat ganache.pid)
        if kill -0 $GANACHE_PID 2>/dev/null; then
            print_status "Stopping Ganache (PID: $GANACHE_PID)..."
            kill $GANACHE_PID
            
            # Wait for process to stop
            sleep 2
            
            if kill -0 $GANACHE_PID 2>/dev/null; then
                print_warning "Ganache still running, force killing..."
                kill -9 $GANACHE_PID
            fi
            
            rm ganache.pid
            print_status "Ganache stopped"
        else
            print_warning "Ganache not running"
            rm ganache.pid
        fi
    else
        print_warning "Ganache PID file not found"
    fi
}

# Stop any remaining processes
stop_remaining_processes() {
    print_header "🧹 Cleaning up remaining processes..."
    
    # Kill any remaining ganache processes
    GANACHE_PIDS=$(pgrep -f "ganache-cli" || true)
    if [ ! -z "$GANACHE_PIDS" ]; then
        print_status "Killing remaining ganache processes..."
        echo $GANACHE_PIDS | xargs kill -9 2>/dev/null || true
    fi
    
    # Kill any remaining backend processes
    BACKEND_PIDS=$(pgrep -f "python.*app.py" || true)
    if [ ! -z "$BACKEND_PIDS" ]; then
        print_status "Killing remaining backend processes..."
        echo $BACKEND_PIDS | xargs kill -9 2>/dev/null || true
    fi
}

# Main stop function
main() {
    print_header "🛑 Blockchain Evidence Storage System Shutdown"
    print_header "=============================================="
    
    # Stop services
    stop_backend
    stop_ganache
    stop_remaining_processes
    
    # Clean up any remaining PID files
    if [ -f "backend.pid" ]; then
        rm backend.pid
    fi
    
    if [ -f "ganache.pid" ]; then
        rm ganache.pid
    fi
    
    print_header "✅ All services stopped successfully!"
    print_status "System shutdown complete"
}

# Run main function
main "$@" 