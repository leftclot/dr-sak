# Installs DR SAK - edit into DaVinci Resolve's script folders for the current user.
$ErrorActionPreference = "Stop"

$fusion  = Join-Path $env:APPDATA "Blackmagic Design\DaVinci Resolve\Support\Fusion"
$utility = Join-Path $fusion "Scripts\Utility"
$lib     = Join-Path $fusion "DR SAK"

New-Item -ItemType Directory -Force $utility, $lib | Out-Null
Copy-Item (Join-Path $PSScriptRoot "DR SAK - edit.py") $utility -Force
Copy-Item (Join-Path $PSScriptRoot "sak_edit_actions.py") $lib -Force
Copy-Item (Join-Path $PSScriptRoot "icons") $lib -Recurse -Force

Write-Host "Installed:"
Write-Host "  $utility\DR SAK - edit.py"
Write-Host "  $lib\sak_edit_actions.py"
Write-Host "  $lib\icons\"

# Remove the pre-2.0 QuickBar install so it no longer shows in the Scripts menu.
$oldScript = Join-Path $utility "QuickBar.py"
$oldLib    = Join-Path $fusion "QuickBar"
if (Test-Path $oldScript) { Remove-Item $oldScript; Write-Host "Removed old $oldScript" }
if (Test-Path $oldLib)    { Remove-Item $oldLib -Recurse; Write-Host "Removed old $oldLib" }

# Resolve needs a separately installed 64-bit Python 3 to run .py scripts.
$py = Get-Command python, py -ErrorAction SilentlyContinue | Select-Object -First 1
if ($py) {
    Write-Host "Python found: $($py.Source)"
} else {
    Write-Warning "No Python found on PATH. Install 64-bit Python 3 from python.org, then restart Resolve."
}
Write-Host "Open it in Resolve: Workspace > Scripts > DR SAK - edit"
