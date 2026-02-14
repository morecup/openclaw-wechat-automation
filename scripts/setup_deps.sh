#!/bin/bash
# Setup dependencies for WeChat automation
set -e

echo "=== Installing WeChat Automation Dependencies ==="

# Detect package manager
if command -v dnf &>/dev/null; then
    PKG="dnf install -y"
elif command -v apt-get &>/dev/null; then
    PKG="apt-get install -y"
else
    echo "Unsupported package manager" && exit 1
fi

# X11 tools
echo "[1/4] Installing X11 tools..."
$PKG xdotool ImageMagick xclip 2>&1 | tail -3

# Python deps
echo "[2/4] Installing Python dependencies..."
pip3 install Pillow python-xlib 2>&1 | tail -3

# Fonts (for CJK rendering)
echo "[3/4] Installing CJK fonts..."
if command -v dnf &>/dev/null; then
    dnf install -y google-noto-sans-cjk-ttc-fonts 2>&1 | tail -3
else
    apt-get install -y fonts-noto-cjk 2>&1 | tail -3
fi

echo "[4/4] Checking Xvfb..."
if ! command -v Xvfb &>/dev/null && ! command -v Xvnc &>/dev/null; then
    echo "WARNING: No virtual display server found. Install Xvfb if running headless."
fi

echo "=== Dependencies ready ==="
