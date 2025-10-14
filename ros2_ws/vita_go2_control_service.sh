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
SERVICE_PATH="/etc/systemd/system/${SERVICE_FILE}"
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
    chown unitree:unitree "$ROS2_WS/logs" 2>/dev/null || true
    chmod 755 "$ROS2_WS/logs"
    
    # Create ROS logs directory
    mkdir -p "/home/unitree/.ros/service_logs"
    chown unitree:unitree "/home/unitree/.ros/service_logs" 2>/dev/null || true
    chmod 755 "/home/unitree/.ros/service_logs"
    
    # Create PulseAudio runtime directory
    mkdir -p "/tmp/pulse-runtime"
    chown unitree:unitree "/tmp/pulse-runtime" 2>/dev/null || true
    chmod 755 "/tmp/pulse-runtime"
    
    print_success "Directories created with proper permissions"
}

# Function to setup audio permissions
setup_audio_permissions() {
    print_status "Setting up audio permissions for unitree user and root..."
    
    # Add unitree user to audio groups
    usermod -a -G audio unitree
    usermod -a -G pulse-access unitree
    # Note: pulse-rt group may not exist on all systems
    usermod -a -G pulse-rt unitree 2>/dev/null || echo "pulse-rt group not found, skipping..."
    
    # Add root to audio groups for service management
    usermod -a -G audio root
    usermod -a -G pulse-access root
    
    # Add all regular users to pulse-access group
    print_status "Adding all regular users to pulse-access group..."
    # Get all users with UID >= 1000 (regular users) and add them to pulse-access
    for user in $(awk -F: '$3 >= 1000 && $1 != "nobody" {print $1}' /etc/passwd); do
        usermod -a -G pulse-access "$user" 2>/dev/null || echo "Failed to add user $user to pulse-access group"
    done
    
    # Start PulseAudio system-wide (if not already running)
    print_status "Starting PulseAudio system-wide..."
    systemctl --user start pulseaudio 2>/dev/null || echo "PulseAudio user service not available"
    systemctl --user enable pulseaudio 2>/dev/null || echo "PulseAudio user service not available"
    
    # Start PulseAudio for root user
    print_status "Starting PulseAudio for root user..."
    sudo -u root pulseaudio --start 2>/dev/null || echo "PulseAudio already running or failed to start"
    
    # Check if PulseAudio is running
    print_status "Checking PulseAudio status:"
    ps aux | grep pulseaudio | grep -v grep || echo "No PulseAudio processes found"
    
    # Check if user is in audio groups
    print_status "Checking group membership:"
    groups unitree
    groups root
    
    # Check audio device permissions
    print_status "Checking audio device permissions:"
    ls -la /dev/snd/ 2>/dev/null || echo "No /dev/snd/ directory found"
    ls -la /dev/dsp* 2>/dev/null || echo "No /dev/dsp* devices found"
    ls -la /dev/audio* 2>/dev/null || echo "No /dev/audio* devices found"
    
    print_success "Audio permissions setup complete!"
    print_status "Note: You may need to log out and log back in for group changes to take effect."
}

# Function to copy the existing service file
copy_service_file() {
    print_status "Copying service file to systemd directory..."
    
    # Copy the existing service file to the systemd directory
    cp "$ROS2_WS/vita-go2-control.service" "$SERVICE_PATH"
    
    print_success "Service file copied to systemd directory"
}

# Function to install the service
install_service() {
    print_status "Installing systemd service..."
    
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
    
    cat > "/etc/logrotate.d/vita-go2-control" << EOF
/home/unitree/.ros/service_logs/*.log {
    daily
    missingok
    rotate 7
    compress
    delaycompress
    notifempty
    create 644 unitree unitree
    postrotate
        systemctl reload-or-restart $SERVICE_NAME > /dev/null 2>&1 || true
    endscript
}
EOF
    
    print_success "Log rotation configured"
}

# Function to start the service
start_service() {
    print_status "Starting service..."
    
    # Start the service
    systemctl start "$SERVICE_NAME"
    
    # Wait a moment for the service to start
    sleep 3
    
    # Check if the service is running
    if systemctl is-active --quiet "$SERVICE_NAME"; then
        print_success "Service started successfully"
    else
        print_error "Failed to start service"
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
    if systemctl is-active --quiet "$SERVICE_NAME"; then
        systemctl stop "$SERVICE_NAME"
    fi
    
    # Disable the service
    systemctl disable "$SERVICE_NAME"
    
    # Remove the service file
    rm -f "$SERVICE_PATH"
    
    # Remove log rotation config
    rm -f "/etc/logrotate.d/vita-go2-control"
    
    # Reload systemd
    systemctl daemon-reload
    
    print_success "Service uninstalled"
}

# Function to update the service with audio access
update_service() {
    print_status "Updating service with audio access..."
    
    # Stop the current service if it's running
    if systemctl is-active --quiet "$SERVICE_NAME"; then
        print_status "Stopping current service..."
        systemctl stop "$SERVICE_NAME"
    fi
    
    # Copy the updated service file
    copy_service_file
    
    # Reload systemd
    systemctl daemon-reload
    
    # Enable the service
    systemctl enable "$SERVICE_NAME"
    
    # Start the service
    systemctl start "$SERVICE_NAME"
    
    # Wait a moment for the service to start
    sleep 3
    
    # Check if the service is running
    if systemctl is-active --quiet "$SERVICE_NAME"; then
        print_success "Service updated and started successfully with audio access"
    else
        print_error "Failed to start updated service"
        print_status "Checking service status..."
        systemctl status "$SERVICE_NAME" --no-pager
        exit 1
    fi
    
    # Show status
    show_status
}

# Function to check if service is installed
is_service_installed() {
    systemctl list-unit-files | grep -q "^$SERVICE_NAME.service" 2>/dev/null
}

# Main installation function
main() {
    echo "============================================================================="
    echo "VITA Go2 Control ROS2 Service Management Script"
    echo "============================================================================="
    echo ""
    
    check_root
    check_prerequisites
    create_directories
    setup_audio_permissions
    copy_service_file
    install_service
    setup_log_rotation
    start_service
    show_status
    show_usage
    
    echo ""
    print_success "Installation completed successfully!"
    print_status "The VITA Go2 Control ROS2 service is now running and will start automatically on boot."
    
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
        if is_service_installed; then
            print_warning "Service is already installed. Reinstalling..."
            # Stop the existing service
            systemctl stop "$SERVICE_NAME" 2>/dev/null || true
            # Remove the existing service file
            rm -f "$SERVICE_PATH"
            # Reload systemd
            systemctl daemon-reload
        fi
        main
        ;;
    update)
        check_root
        if ! is_service_installed; then
            print_error "Service is not installed. Run 'install' first."
            exit 1
        fi
        update_service
        print_success "Service updated successfully with audio access!"
        ;;
    uninstall)
        check_root
        if ! is_service_installed; then
            print_warning "Service is not installed."
            exit 1
        fi
        uninstall_service
        print_success "Service uninstalled successfully!"
        ;;
    restart)
        check_root
        if ! is_service_installed; then
            print_error "Service is not installed. Run 'install' first."
            exit 1
        fi
        print_status "Restarting service..."
        systemctl restart "$SERVICE_NAME"
        sleep 2
        if systemctl is-active --quiet "$SERVICE_NAME"; then
            print_success "Service restarted successfully"
        else
            print_error "Failed to restart service"
            systemctl status "$SERVICE_NAME" --no-pager
            exit 1
        fi
        ;;
    audio-permissions)
        check_root
        setup_audio_permissions
        print_success "Audio permissions setup completed!"
        ;;
    status)
        if ! is_service_installed; then
            print_warning "Service is not installed."
            exit 1
        fi
        show_status
        ;;
    *)
        echo "Usage: $0 [install|update|uninstall|restart|status|audio-permissions]"
        echo ""
        echo "  install   - Install and start the service (default)"
        echo "  update    - Update the service with audio access enabled"
        echo "  uninstall - Remove the service"
        echo "  restart   - Restart the service"
        echo "  status    - Show service status and logs"
        echo ""
        echo "Examples:"
        echo "  sudo ./vita_go2_control_service.sh           # Install and start service"
        echo "  sudo ./vita_go2_control_service.sh update    # Update service with audio access"
        echo "  sudo ./vita_go2_control_service.sh uninstall # Remove service"
        echo "  sudo ./vita_go2_control_service.sh restart   # Restart service"
        echo "  sudo ./vita_go2_control_service.sh status    # Check service status"
        exit 1
        ;;
esac
