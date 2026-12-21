# Start the Clip Strategist frontend
# Run this from the workspace root: .\start-web.ps1

Write-Host "Starting Clip Strategist Frontend..."
Write-Host ""

Set-Location "$PSScriptRoot\apps\web"

# Check if node_modules exists
if (-not (Test-Path "node_modules")) {
    Write-Host "Installing npm packages (first time only)..."
    npm install
}

Write-Host ""
Write-Host "Frontend starting at http://localhost:3000"
Write-Host "Press CTRL+C to stop"
Write-Host ""

npm run dev
