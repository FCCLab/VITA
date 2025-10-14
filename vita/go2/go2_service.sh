#!/bin/bash

# =============================================================================
# VITA Go2 Service Management Script
# =============================================================================

set -e  # Exit on any error

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Configuration
SERVICE_NAME="vita-go2"
SERVICE_FILE="vita-go2.service"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SERVICE_PATH="/etc/systemd/system/${SERVICE_FILE}"
PYTHON_PATH="/usr/bin/python3"
MAIN_SCRIPT="${SCRIPT_DIR}/go2_main.py"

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

# Function to check if running as root
check_root() {
    if [[ $EUID -ne 0 ]]; then
        print_error "This script must be run as root (use sudo)"
        exit 1
    fi
}

# Function to check prerequisites
check_prerequisites() {
    print_status "Checking prerequisites..."
    
    # Check if Python 3 is installed
    if ! command -v python3 &> /dev/null; then
        print_error "Python 3 is not installed. Please install it first."
        exit 1
    fi
    
    # Check if the main script exists
    if [[ ! -f "$MAIN_SCRIPT" ]]; then
        print_error "Main script not found: $MAIN_SCRIPT"
        exit 1
    fi
    
    # Check if the service file exists
    if [[ ! -f "$SCRIPT_DIR/$SERVICE_FILE" ]]; then
        print_error "Service file not found: $SCRIPT_DIR/$SERVICE_FILE"
        exit 1
    fi
    
    # Check if systemd is available
    if ! command -v systemctl &> /dev/null; then
        print_error "systemd is not available. This script requires systemd."
        exit 1
    fi
    
    print_success "All prerequisites met"
}

# Function to create necessary directories
create_directories() {
    print_status "Creating necessary directories..."
    
    # Create logs directory
    mkdir -p "$SCRIPT_DIR/logs"
    chown unitree:unitree "$SCRIPT_DIR/logs" 2>/dev/null || true
    chmod 755 "$SCRIPT_DIR/logs"
    
    # Create ROS logs directory
    mkdir -p "$SCRIPT_DIR/logs/ros"
    chown unitree:unitree "$SCRIPT_DIR/logs/ros" 2>/dev/null || true
    chmod 755 "$SCRIPT_DIR/logs/ros"
    
    # Create recordings directory
    mkdir -p "$SCRIPT_DIR/recordings"
    chown unitree:unitree "$SCRIPT_DIR/recordings" 2>/dev/null || true
    chmod 755 "$SCRIPT_DIR/recordings"
    
    # Create pulse runtime directory
    mkdir -p /tmp/pulse-runtime
    chown unitree:unitree /tmp/pulse-runtime 2>/dev/null || true
    chmod 755 /tmp/pulse-runtime
    
    print_success "Directories created with proper permissions"
}

# Function to install the service
install_service() {
    print_status "Installing systemd service..."
    
    # Copy service file to systemd directory
    cp "$SCRIPT_DIR/$SERVICE_FILE" "$SERVICE_PATH"
    
    # Reload systemd to recognize the new service
    systemctl daemon-reload
    
    # Enable the service to start on boot
    systemctl enable "$SERVICE_NAME"
    
    # Verify the service is enabled
    if systemctl is-enabled --quiet "$SERVICE_NAME"; then
        print_success "Service installed and enabled for automatic startup on boot"
    else
        print_error "Failed to enable service for automatic startup"
        exit 1
    fi
}

# Function to setup log rotation
setup_log_rotation() {
    print_status "Setting up log rotation..."
    
    # Check if logrotate config exists
    if [[ -f "$SCRIPT_DIR/vita-go2-logrotate.conf" ]]; then
        # Copy logrotate config to system directory
        cp "$SCRIPT_DIR/vita-go2-logrotate.conf" "/etc/logrotate.d/vita-go2"
        print_success "Log rotation configured"
    else
        print_warning "Log rotation config not found, skipping..."
    fi
}

# Function to configure the service
configure_service() {
    print_status "Configuring service..."
    
    # Update the service file with correct paths
    sed -i "s|/home/unitree/vlaa/vita/go2|$SCRIPT_DIR|g" "$SERVICE_PATH"
    sed -i "s|/usr/bin/python3|$PYTHON_PATH|g" "$SERVICE_PATH"
    
    # Ensure startup script is executable
    if [[ -f "$SCRIPT_DIR/start_vita_go2.sh" ]]; then
        chmod +x "$SCRIPT_DIR/start_vita_go2.sh"
        print_status "Startup script permissions updated"
    fi
    
    # Reload systemd after configuration changes
    systemctl daemon-reload
    
    print_success "Service configured"
}

# Function to start the service
start_service() {
    print_status "Restarting service..."
    
    # Start the service
    systemctl restart "$SERVICE_NAME"
    
    # Wait a moment for the service to start
    sleep 2
    
    # Check if the service is running
    if systemctl is-active --quiet "$SERVICE_NAME"; then
        print_success "Service restarted successfully"
    else
        print_error "Failed to restart service"
        print_status "Checking service status..."
        systemctl status "$SERVICE_NAME" --no-pager
        exit 1
    fi
}

# Function to show service status
show_status() {
    print_status "Service status:"
    systemctl status "$SERVICE_NAME" --no-pager
    
    echo ""
    print_status "Service logs (last 20 lines):"
    journalctl -u "$SERVICE_NAME" --no-pager -n 20
}

# Function to show usage information
show_usage() {
    echo ""
    print_status "Service management commands:"
    echo "  sudo systemctl start $SERVICE_NAME     # Start the service"
    echo "  sudo systemctl stop $SERVICE_NAME      # Stop the service"
    echo "  sudo systemctl restart $SERVICE_NAME   # Restart the service"
    echo "  sudo systemctl status $SERVICE_NAME    # Check service status"
    echo "  sudo systemctl enable $SERVICE_NAME    # Enable service on boot (already enabled)"
    echo "  sudo systemctl disable $SERVICE_NAME   # Disable service on boot"
    echo ""
    print_status "Logging commands:"
    echo "  journalctl -u $SERVICE_NAME -f         # Follow service logs"
    echo "  journalctl -u $SERVICE_NAME --since today  # Show today's logs"
    echo "  tail -f $SCRIPT_DIR/logs/Go2Main.log   # Follow main application logs"
    echo "  tail -f $SCRIPT_DIR/logs/Go2ROS.log    # Follow robot control logs"
    echo "  tail -f $SCRIPT_DIR/logs/*.log         # Follow all application logs"
    echo ""
    print_status "Configuration file: $SERVICE_PATH"
    print_status "Log files location: $SCRIPT_DIR/logs/"
    print_status "Service will start automatically on boot"
}

# Function to uninstall the service
uninstall_service() {
    print_status "Uninstalling service..."
    
    # Stop the service if it's running
    if systemctl is-active --quiet "$SERVICE_NAME"; then
        systemctl stop "$SERVICE_NAME"
    fi
    
    # Disable the service
    systemctl disable "$SERVICE_NAME"
    
    # Remove the service file
    rm -f "$SERVICE_PATH"
    
    # Reload systemd
    systemctl daemon-reload
    
    print_success "Service uninstalled"
}

# Main installation function
main() {
    echo "============================================================================="
    echo "VITA Go2 Service Management Script"
    echo "============================================================================="
    echo ""
    
    check_root
    check_prerequisites
    create_directories
    setup_log_rotation
    install_service
    configure_service
    start_service
    show_status
    show_usage
    
    echo ""
    print_success "Installation completed successfully!"
    print_status "The VITA Go2 service is now running and will start automatically on boot."
    
    # Show enabled status
    if systemctl is-enabled --quiet "$SERVICE_NAME"; then
        print_success "✓ Service is enabled for automatic startup on boot"
    else
        print_warning "⚠ Service is not enabled for automatic startup"
    fi
    
    # Show current status
    if systemctl is-active --quiet "$SERVICE_NAME"; then
        print_success "✓ Service is currently running"
    else
        print_warning "⚠ Service is not currently running"
    fi
}

# Handle command line arguments
case "${1:-install}" in
    install)
        main
        ;;
    uninstall)
        check_root
        uninstall_service
        print_success "Service uninstalled successfully!"
        ;;
    status)
        show_status
        ;;
    *)
        echo "Usage: $0 [install|uninstall|status]"
        echo ""
        echo "  install   - Install and start the service (default)"
        echo "  uninstall - Remove the service"
        echo "  status    - Show service status and logs"
        echo ""
        echo "Examples:"
        echo "  sudo ./go2_service.sh           # Install and start service"
        echo "  sudo ./go2_service.sh uninstall # Remove service"
        echo "  sudo ./go2_service.sh status    # Check service status"
        exit 1
        ;;
esac
