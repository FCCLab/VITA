#!/bin/bash

# =============================================================================
# VITA Go2 Control ROS2 Service Management Script
# =============================================================================

set -e  # Exit on any error

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Configuration
SERVICE_NAME="vita-go2-control"
SERVICE_FILE="vita-go2-control.service"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SERVICE_PATH="$HOME/.config/systemd/user/${SERVICE_FILE}"
LAUNCHER_SCRIPT="${SCRIPT_DIR}/run_vita_go2_service.sh"
ROS2_WS="/home/unitree/vlaa/ros2_ws"
UNITREE_ROS2_PATH="/home/unitree/vlaa/3thrdparties/unitree_ros2"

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

# Function to check if running as unitree user
check_user() {
    if [[ "$USER" != "unitree" ]]; then
        print_error "This script must be run as the unitree user"
        exit 1
    fi
}

# Function to check prerequisites
check_prerequisites() {
    print_status "Checking prerequisites..."
    
    # Check if ROS2 is installed
    if [[ ! -d "/opt/ros/humble" ]]; then
        print_error "ROS2 Humble is not installed. Please install it first."
        exit 1
    fi
    
    # Check if unitree_ros2 workspace exists
    if [[ ! -d "$UNITREE_ROS2_PATH" ]]; then
        print_error "Unitree ROS2 workspace not found: $UNITREE_ROS2_PATH"
        exit 1
    fi
    
    # Check if ros2_ws workspace exists
    if [[ ! -d "$ROS2_WS" ]]; then
        print_error "ROS2 workspace not found: $ROS2_WS"
        exit 1
    fi
    
    # Check if the launcher script exists
    if [[ ! -f "$LAUNCHER_SCRIPT" ]]; then
        print_error "Launcher script not found: $LAUNCHER_SCRIPT"
        exit 1
    fi
    
    # Check if systemd is available
    if ! command -v systemctl &> /dev/null; then
        print_error "systemd is not available. This script requires systemd."
        exit 1
    fi
    
    # Check if ros2 command is available
    if ! command -v ros2 &> /dev/null; then
        print_warning "ros2 command not found in PATH. Will source ROS2 in service."
    fi
    
    print_success "All prerequisites met"
}

# Function to create necessary directories
create_directories() {
    print_status "Creating necessary directories..."
    
    # Create logs directory
    mkdir -p "$ROS2_WS/logs"
    chmod 755 "$ROS2_WS/logs"
    
    # Create ROS logs directory
    mkdir -p "/home/unitree/.ros/service_logs"
    chmod 755 "/home/unitree/.ros/service_logs"
    
    # Create PulseAudio runtime directory
    mkdir -p "/tmp/pulse-runtime"
    chmod 755 "/tmp/pulse-runtime"
    
    # Create user systemd directory
    mkdir -p "$HOME/.config/systemd/user"
    chmod 755 "$HOME/.config/systemd/user"
    
    print_success "Directories created with proper permissions"
}

# Function to copy the existing service file
copy_service_file() {
    print_status "Copying service file to user systemd directory..."
    
    # Copy the existing service file to the user systemd directory
    cp "$ROS2_WS/vita-go2-control.service" "$SERVICE_PATH"
    
    print_success "Service file copied to user systemd directory"
}

# Function to install the service
install_service() {
    print_status "Installing user systemd service..."
    
    # Reload user systemd to recognize the new service
    systemctl --user daemon-reload
    
    # Enable the service to start on boot
    systemctl --user enable "$SERVICE_NAME"
    
    # Enable lingering for the user to allow services to start at boot
    sudo loginctl enable-linger unitree
    
    # Verify the service is enabled
    if systemctl --user is-enabled --quiet "$SERVICE_NAME"; then
        print_success "Service installed and enabled for automatic startup on boot"
    else
        print_error "Failed to enable service for automatic startup"
        exit 1
    fi
}

# Function to start the service
start_service() {
    print_status "Starting service..."
    
    # Start the service
    systemctl --user start "$SERVICE_NAME"
    
    # Wait a moment for the service to start
    sleep 3
    
    # Check if the service is running
    if systemctl --user is-active --quiet "$SERVICE_NAME"; then
        print_success "Service started successfully"
    else
        print_error "Failed to start service"
        print_status "Checking service status..."
        systemctl --user status "$SERVICE_NAME" --no-pager
        exit 1
    fi
}

# Function to show service status
show_status() {
    print_status "Service status:"
    systemctl --user status "$SERVICE_NAME" --no-pager
    
    echo ""
    print_status "Service logs (last 20 lines):"
    journalctl --user -u "$SERVICE_NAME" --no-pager -n 20
}

# Function to show usage information
show_usage() {
    echo ""
    print_status "Service management commands:"
    echo "  systemctl --user start $SERVICE_NAME     # Start the service"
    echo "  systemctl --user stop $SERVICE_NAME      # Stop the service"
    echo "  systemctl --user restart $SERVICE_NAME   # Restart the service"
    echo "  systemctl --user status $SERVICE_NAME    # Check service status"
    echo "  systemctl --user enable $SERVICE_NAME    # Enable service on boot (already enabled)"
    echo "  systemctl --user disable $SERVICE_NAME   # Disable service on boot"
    echo ""
    print_status "Logging commands:"
    echo "  journalctl --user -u $SERVICE_NAME -f         # Follow service logs"
    echo "  journalctl --user -u $SERVICE_NAME --since today  # Show today's logs"
    echo "  tail -f /home/unitree/.ros/service_logs/vita_go2_control.log  # Follow application logs"
    echo ""
    print_status "Configuration file: $SERVICE_PATH"
    print_status "Launcher script: $LAUNCHER_SCRIPT"
    print_status "Log files location: /home/unitree/.ros/service_logs/"
    print_status "Service will start automatically on boot"
}

# Function to uninstall the service
uninstall_service() {
    print_status "Uninstalling service..."
    
    # Stop the service if it's running
    if systemctl --user is-active --quiet "$SERVICE_NAME"; then
        systemctl --user stop "$SERVICE_NAME"
    fi
    
    # Disable the service
    systemctl --user disable "$SERVICE_NAME"
    
    # Remove the service file
    rm -f "$SERVICE_PATH"
    
    # Remove log rotation config (if we have permission)
    rm -f "/etc/logrotate.d/vita-go2-control" 2>/dev/null || true
    
    # Reload user systemd
    systemctl --user daemon-reload
    
    print_success "Service uninstalled"
}


# Function to check if service is installed
is_service_installed() {
    systemctl --user list-unit-files | grep -q "^$SERVICE_NAME.service" 2>/dev/null
}

# Main installation function
main() {
    echo "============================================================================="
    echo "VITA Go2 Control ROS2 Service Management Script"
    echo "============================================================================="
    echo ""
    
    check_user
    check_prerequisites
    create_directories
    copy_service_file
    install_service
    start_service
    show_status
    show_usage
    
    echo ""
    print_success "Installation completed successfully!"
    print_status "The VITA Go2 Control ROS2 service is now running and will start automatically on boot."
    
    # Show enabled status
    if systemctl --user is-enabled --quiet "$SERVICE_NAME"; then
        print_success "✓ Service is enabled for automatic startup on boot"
    else
        print_warning "⚠ Service is not enabled for automatic startup"
    fi
    
    # Show current status
    if systemctl --user is-active --quiet "$SERVICE_NAME"; then
        print_success "✓ Service is currently running"
    else
        print_warning "⚠ Service is not currently running"
    fi
}

# Handle command line arguments
case "${1:-install}" in
    install)
        if is_service_installed; then
            print_warning "Service is already installed. Reinstalling..."
            # Stop the existing service
            systemctl --user stop "$SERVICE_NAME" 2>/dev/null || true
            # Remove the existing service file
            rm -f "$SERVICE_PATH"
            # Reload user systemd
            systemctl --user daemon-reload
        fi
        main
        ;;
    uninstall)
        check_user
        if ! is_service_installed; then
            print_warning "Service is not installed."
            exit 1
        fi
        uninstall_service
        print_success "Service uninstalled successfully!"
        ;;
    restart)
        check_user
        if ! is_service_installed; then
            print_error "Service is not installed. Run 'install' first."
            exit 1
        fi
        print_status "Restarting service..."
        systemctl --user restart "$SERVICE_NAME"
        sleep 2
        if systemctl --user is-active --quiet "$SERVICE_NAME"; then
            print_success "Service restarted successfully"
        else
            print_error "Failed to restart service"
            systemctl --user status "$SERVICE_NAME" --no-pager
            exit 1
        fi
        ;;
    status)
        if ! is_service_installed; then
            print_warning "Service is not installed."
            exit 1
        fi
        show_status
        ;;
    *)
        echo "Usage: $0 [install|uninstall|restart|status]"
        echo ""
        echo "  install   - Install and start the service (default)"
        echo "  uninstall - Remove the service"
        echo "  restart   - Restart the service"
        echo "  status    - Show service status and logs"
        echo ""
        echo "Examples:"
        echo "  ./vita_go2_control_service.sh           # Install and start service"
        echo "  ./vita_go2_control_service.sh uninstall # Remove service"
        echo "  ./vita_go2_control_service.sh restart   # Restart service"
        echo "  ./vita_go2_control_service.sh status    # Check service status"
        exit 1
        ;;
esac
