#!/usr/bin/env bash
set -euo pipefail

echo "=== P2P Swarm Setup (Arch Linux) ==="
python3 -m venv --system-site-packages .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/pip install -r requirements.txt
.venv/bin/python -m swarm setup-vendor

echo ""
echo "Setup complete!"
echo "For Mininet backend on Arch Linux, also install system packages:"
echo "  sudo pacman -S --needed python python-pip iproute2 iperf3 traceroute ethtool wireshark-cli tcpdump openvswitch"
echo "  yay -S mininet"
echo "  sudo systemctl enable --now ovsdb-server ovs-vswitchd"
