#!/bin/bash
# Install WeChat Linux native client
set -e

echo "=== Installing WeChat Linux ==="

cd /tmp

# Download official WeChat Linux RPM
if command -v dnf &>/dev/null; then
    echo "Downloading WeChat Linux RPM..."
    wget -q "https://dldir1v6.qq.com/weixin/Universal/Linux/WeChatLinux_x86_64.rpm" -O WeChatLinux_x86_64.rpm
    
    # Install CJK fonts dependency
    dnf install -y google-noto-sans-cjk-ttc-fonts google-noto-cjk-fonts-common 2>&1 | tail -3
    
    # Install WeChat (--nodeps to bypass strict dependency names)
    rpm -i --nodeps WeChatLinux_x86_64.rpm 2>&1 || echo "Already installed or minor error"
    
elif command -v apt-get &>/dev/null; then
    echo "Downloading WeChat Linux DEB..."
    wget -q "https://dldir1v6.qq.com/weixin/Universal/Linux/WeChatLinux_x86_64.deb" -O WeChatLinux_x86_64.deb
    apt-get install -y ./WeChatLinux_x86_64.deb 2>&1 | tail -5
fi

# Verify
if command -v wechat &>/dev/null; then
    echo "=== WeChat installed successfully ==="
    echo "Binary: $(which wechat)"
    rpm -qa 2>/dev/null | grep wechat || dpkg -l 2>/dev/null | grep wechat
else
    echo "ERROR: WeChat installation failed"
    exit 1
fi
