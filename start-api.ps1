# Start the Clip Strategist API server
# Run this from the workspace root: .\start-api.ps1

Write-Host "Starting Clip Strategist API..."
Write-Host ""

# Navigate to workspace root
Set-Location $PSScriptRoot

# Activate virtual environment
& ".\.venv\Scripts\Activate.ps1"

# Install local packages in editable mode (run once, or when packages change)
Write-Host "Ensuring local packages are installed..."
pip install -q -e packages\schemas
pip install -q -e packages\agent

# Navigate to API directory
Set-Location apps\api

# Start the server
Write-Host ""
Write-Host "API server starting at http://localhost:8000"
Write-Host "API documentation at http://localhost:8000/docs"
Write-Host "Press CTRL+C to stop"
Write-Host ""

python -m uvicorn main:app --host 0.0.0.0 --port 8000 --reload
