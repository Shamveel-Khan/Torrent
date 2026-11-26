$ErrorActionPreference = "Stop"

Write-Host "=== P2P Swarm Setup (Windows) ==="
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\pip.exe install -r requirements.txt
.\.venv\Scripts\python.exe -m swarm setup-vendor

Write-Host ""
Write-Host "Setup complete! Run the dashboard with:"
Write-Host "  .\.venv\Scripts\python.exe -m swarm dashboard --backend emulation"
