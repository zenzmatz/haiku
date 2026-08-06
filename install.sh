#!/bin/bash
# HAIKU Installation Script
# Home Assistant Immich Kiosk Unified

set -e

echo "========================================="
echo "HAIKU Installation"
echo "Home Assistant Immich Kiosk Unified"
echo "========================================="
echo ""

# Get the directory where the script is located
SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
cd "$SCRIPT_DIR"

# Check if Python 3 is installed
if ! command -v python3 &> /dev/null; then
    echo "Error: Python 3 is not installed"
    echo "Install with: sudo apt install python3 python3-pip python3-venv"
    exit 1
fi

echo "✓ Python 3 found: $(python3 --version)"

# Check Python version (requires 3.9+)
PYTHON_VERSION=$(python3 -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")')
PYTHON_MAJOR=$(echo $PYTHON_VERSION | cut -d. -f1)
PYTHON_MINOR=$(echo $PYTHON_VERSION | cut -d. -f2)

if [ "$PYTHON_MAJOR" -lt 3 ] || ([ "$PYTHON_MAJOR" -eq 3 ] && [ "$PYTHON_MINOR" -lt 9 ]); then
    echo ""
    echo "⚠️  ERROR: Python $PYTHON_VERSION is too old!"
    echo "HAIKU requires Python 3.9 or newer."
    echo ""
    echo "Your Raspberry Pi OS appears to be outdated."
    echo ""
    echo "Options:"
    echo "1. Update to latest Raspberry Pi OS (Recommended)"
    echo "   - Backup your data"
    echo "   - Download latest OS from raspberrypi.com/software"
    echo "   - Fresh install with Python 3.9+"
    echo ""
    echo "2. Install Python 3.9+ manually:"
    echo "   sudo apt-get update"
    echo "   sudo apt-get install -y python3.9 python3.9-venv python3.9-dev"
    echo "   # Then edit this script to use python3.9 instead of python3"
    echo ""
    exit 1
fi

echo "✓ Python version OK: $PYTHON_VERSION"

# Create virtual environment if it doesn't exist
if [ ! -d "venv" ]; then
    echo "Creating Python virtual environment..."
    python3 -m venv venv
    echo "✓ Virtual environment created"
else
    echo "✓ Virtual environment already exists"
fi

# Activate virtual environment
source venv/bin/activate

# Upgrade pip
echo "Upgrading pip..."
pip install --upgrade pip > /dev/null 2>&1

# Install requirements
echo "Installing Python dependencies..."
pip install -r requirements.txt
echo "✓ Dependencies installed"

# Create config file if it doesn't exist
if [ ! -f "config.yaml" ]; then
    echo "Creating default configuration file..."
    cp config.yaml.example config.yaml
    echo "✓ Config file created: config.yaml"
    echo ""
    echo "⚠️  IMPORTANT: Edit config.yaml with your settings:"
    echo "   - Immich server URL and API key"
    echo "   - Home Assistant URL and token"
    echo "   - Timer and camera entity IDs"
    echo ""
else
    echo "✓ Config file already exists"
fi

# Create systemd service file
SERVICE_FILE="haiku.service"
if [ ! -f "$SERVICE_FILE" ]; then
    echo "Creating systemd service file..."
    cat > "$SERVICE_FILE" << EOF
[Unit]
Description=HAIKU - Home Assistant Immich Kiosk Unified
After=network.target

[Service]
Type=simple
User=$USER
WorkingDirectory=$SCRIPT_DIR
Environment="PATH=$SCRIPT_DIR/venv/bin:/usr/local/bin:/usr/bin:/bin"
ExecStart=$SCRIPT_DIR/venv/bin/python $SCRIPT_DIR/main.py
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
EOF
    echo "✓ Service file created"
fi

# Ask if user wants to install as systemd service
echo ""
read -p "Install as systemd service? (y/n) " -n 1 -r
echo ""
if [[ $REPLY =~ ^[Yy]$ ]]; then
    sudo cp "$SERVICE_FILE" /etc/systemd/system/
    sudo systemctl daemon-reload
    sudo systemctl enable haiku.service
    echo "✓ Service installed and enabled"
    echo ""
    echo "Control the service with:"
    echo "  sudo systemctl start haiku"
    echo "  sudo systemctl stop haiku"
    echo "  sudo systemctl restart haiku"
    echo "  sudo systemctl status haiku"
    echo "  sudo journalctl -u haiku -f  # View logs"
fi

# Check if Chromium is installed
echo ""
if ! command -v chromium &> /dev/null; then
    echo "⚠️  Chromium not found"
    read -p "Install Chromium browser? (y/n) " -n 1 -r
    echo ""
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        sudo apt update
        sudo apt install -y chromium
        echo "✓ Chromium installed"
    fi
else
    echo "✓ Chromium found"
fi

echo ""
echo "========================================="
echo "Installation Complete!"
echo "========================================="
echo ""
echo "Next steps:"
echo ""
echo "1. Edit the configuration:"
echo "   nano config.yaml"
echo ""
echo "2. Start the service:"
echo "   sudo systemctl start haiku"
echo ""
echo "3. Access the web configuration:"
echo "   http://localhost:8080/config"
echo ""
echo "4. Set up kiosk mode (optional):"
echo "   Add this to ~/.config/lxsession/LXDE-pi/autostart:"
echo "   @chromium-browser --kiosk --noerrdialogs --disable-infobars --no-first-run --fast --fast-start --disable-features=TranslateUI --disk-cache-dir=/dev/null --password-store=basic http://localhost:8080"
echo ""
echo "For manual testing (without systemd):"
echo "   source venv/bin/activate"
echo "   python main.py"
echo ""
