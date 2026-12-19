# Back up Logitech G HUB settings, inject Helldivers 2 stratagem macros, then verify.
# Existing Helldivers 2 macro IDs and key assignments are kept. New macros are left unassigned.
#
# Quit G HUB completely before running this script. It will not close G HUB for you.
#
# Examples:
#   powershell -ExecutionPolicy Bypass -File .\apply-hd2-macros.ps1
#   powershell -ExecutionPolicy Bypass -File .\apply-hd2-macros.ps1 -DryRun
#   powershell -ExecutionPolicy Bypass -File .\apply-hd2-macros.ps1 -DbPath "$env:LOCALAPPDATA\LGHUB\settings.db"

[CmdletBinding()]
param(
    [string]$DbPath = "",
    [string]$JsonPath = "",
    [string]$BackupRoot = "",
    [string]$Python = "",
    [ValidateSet("arrows", "wasd")]
    [string]$DirectionKeys = "arrows",
    [switch]$DryRun
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$Patcher = Join-Path $Root "patch_hd2_macros.py"
$Verifier = Join-Path $Root "verify_hd2.py"
$Data = Join-Path $Root "stratagems.json"
$LghubDir = Join-Path $env:LOCALAPPDATA "LGHUB"
if (-not $DbPath) { $DbPath = Join-Path $LghubDir "settings.db" }
if (-not $JsonPath) { $JsonPath = Join-Path $LghubDir "settings.json" }
if (-not $BackupRoot) { $BackupRoot = Join-Path $Root "backups" }
$Stamp = Get-Date -Format "yyyyMMdd-HHmmss"
$BackupDir = Join-Path $BackupRoot $Stamp
$Log = Join-Path $Root "apply-log.txt"

function Write-Log([string]$Message) {
    $line = "{0}  {1}" -f (Get-Date -Format "yyyy-MM-dd HH:mm:ss"), $Message
    Add-Content -LiteralPath $Log -Value $line -Encoding UTF8
    Write-Host $line
}

function Find-Python {
    if ($Python) {
        if (-not (Test-Path -LiteralPath $Python)) { throw "Python not found at $Python" }
        return $Python
    }
    foreach ($candidate in @("py", "python", "python3")) {
        $cmd = Get-Command $candidate -ErrorAction SilentlyContinue
        if ($cmd) { return $cmd.Source }
    }
    throw "Python 3 was not found on PATH. Install Python or pass -Python C:\Path\To\python.exe"
}

function Assert-GhHubClosed {
    $running = @(Get-Process -ErrorAction SilentlyContinue | Where-Object { $_.Name -match "^lghub" })
    if ($running.Count -gt 0) {
        $names = $running | ForEach-Object { "{0} (PID {1})" -f $_.Name, $_.Id }
        Write-Log "REFUSED: G HUB is still running: $($names -join ', ')"
        Write-Host ""
        Write-Host "Quit G HUB completely before running this script:"
        Write-Host "  1. Right-click the G HUB icon in the system tray and choose Quit."
        Write-Host "  2. Confirm Task Manager no longer shows lghub, lghub_agent, lghub_system_tray, or lghub_updater."
        Write-Host "  3. Re-run this script."
        Write-Host ""
        Write-Host "This script will not close G HUB for you."
        exit 2
    }
}

if (-not (Test-Path -LiteralPath $Patcher)) { throw "Missing $Patcher" }
if (-not (Test-Path -LiteralPath $Verifier)) { throw "Missing $Verifier" }
if (-not (Test-Path -LiteralPath $Data)) { throw "Missing $Data" }

$useDb = Test-Path -LiteralPath $DbPath
$useJson = (-not $useDb) -and (Test-Path -LiteralPath $JsonPath)
if (-not $useDb -and -not $useJson) {
    throw "G HUB settings not found. Looked for $DbPath and $JsonPath"
}

$PythonExe = Find-Python
Assert-GhHubClosed

New-Item -ItemType Directory -Force -Path $BackupDir | Out-Null
$sourceDir = if ($useDb) { Split-Path -Parent $DbPath } else { Split-Path -Parent $JsonPath }
foreach ($name in @("settings.db", "settings.db-wal", "settings.db-shm", "settings.json")) {
    $from = Join-Path $sourceDir $name
    if (Test-Path -LiteralPath $from) {
        Copy-Item -LiteralPath $from -Destination (Join-Path $BackupDir $name) -Force
        $item = Get-Item -LiteralPath (Join-Path $BackupDir $name)
        Write-Log ("Backed up {0} ({1} bytes, mtime {2})" -f $name, $item.Length, $item.LastWriteTime)
    }
}
Write-Log "Backup folder: $BackupDir"

Assert-GhHubClosed

$patchArgs = @($Patcher, "--data", $Data, "--direction-keys", $DirectionKeys)
if ($useDb) {
    $patchArgs += @("--db", $DbPath)
} else {
    $patchArgs += @("--json-in", $JsonPath)
}
if ($DryRun) {
    $patchArgs += "--dry-run"
} else {
    $patchArgs += "--write"
}

Write-Log "Patching G HUB settings (existing macros and key assignments are kept)."
$stdout = Join-Path $BackupDir "patch-stdout.txt"
$stderr = Join-Path $BackupDir "patch-stderr.txt"
$p = Start-Process -FilePath $PythonExe -ArgumentList $patchArgs -Wait -PassThru -NoNewWindow -RedirectStandardOutput $stdout -RedirectStandardError $stderr
Get-Content -LiteralPath $stdout -ErrorAction SilentlyContinue | ForEach-Object { Write-Log $_ }
if ($p.ExitCode -ne 0) {
    Get-Content -LiteralPath $stderr -ErrorAction SilentlyContinue | ForEach-Object { Write-Log $_ }
    Write-Log "PATCH FAILED with exit code $($p.ExitCode). Restore from $BackupDir if needed."
    exit $p.ExitCode
}

if ($DryRun) {
    Write-Log "Dry run complete. No settings files were written."
    exit 0
}

$verifyArgs = @($Verifier, "--data", $Data, "--direction-keys", $DirectionKeys)
if ($useDb) {
    $verifyArgs += @("--live", $DbPath, "--backup", (Join-Path $BackupDir "settings.db"))
} else {
    $verifyArgs += @("--live-json", $JsonPath, "--backup-json", (Join-Path $BackupDir "settings.json"))
}
$vOut = Join-Path $BackupDir "verify-stdout.txt"
$vErr = Join-Path $BackupDir "verify-stderr.txt"
$v = Start-Process -FilePath $PythonExe -ArgumentList $verifyArgs -Wait -PassThru -NoNewWindow -RedirectStandardOutput $vOut -RedirectStandardError $vErr
Get-Content -LiteralPath $vOut -ErrorAction SilentlyContinue | ForEach-Object { Write-Log $_ }
if ($v.ExitCode -ne 0) {
    Get-Content -LiteralPath $vErr -ErrorAction SilentlyContinue | ForEach-Object { Write-Log $_ }
    Write-Log "VERIFY FAILED. Restore the backup from $BackupDir before opening G HUB."
    exit $v.ExitCode
}

Write-Log "SUCCESS. Open G HUB, select the Helldivers 2 profile, and look in Macros / Commands."
Write-Log "No new keys were assigned. Bind the new macros yourself if you want them on buttons."
Write-Log "Backup remains at $BackupDir"
exit 0
