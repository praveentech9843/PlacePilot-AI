[CmdletBinding()]
param([switch] $DeveloperPilot)
$ErrorActionPreference = 'Stop'
if (-not $DeveloperPilot) { throw 'Use -DeveloperPilot to opt in to the local practice pilot.' }

$root = Split-Path -Parent $PSScriptRoot
$api = Join-Path $root 'apps\api'
$web = Join-Path $root 'apps\web'
$python = Join-Path $api '.venv\Scripts\python.exe'
$private = Join-Path $root '.private\pilot'
$compose = Join-Path $root 'compose.pilot.yaml'
$credential = Join-Path $private 'db.env'
$oldMode = $env:PLACEPILOT_PILOT
$oldOrigin = $env:PLACEPILOT_WEB_ORIGIN
$children = @()

function Invoke-PilotPython {
    param([string[]] $Arguments)
    & $python @Arguments
    if ($LASTEXITCODE -ne 0) { throw "Pilot command failed. $($Arguments -join ' ')" }
}

function Wait-PilotService {
    param([string] $Address, [System.Diagnostics.Process] $Process)
    for ($i = 0; $i -lt 60; $i++) {
        if ($Process.HasExited) { throw "Pilot service exited. Check the private logs in $private" }
        try {
            $mode = Invoke-RestMethod -Uri "$Address/health/mode" -TimeoutSec 3
            $health = Invoke-RestMethod -Uri "$Address/health/ready" -TimeoutSec 3
            if ($mode.developer_pilot -and $health.status -eq 'ready') { return }
        } catch { Start-Sleep -Milliseconds 500 }
    }
    throw "Pilot service failed to become ready at $Address"
}

function Start-PilotService {
    param([string] $Name, [string] $Program, [string] $Directory, [string[]] $Arguments)
    Start-Process -FilePath $Program -WorkingDirectory $Directory -ArgumentList $Arguments -WindowStyle Hidden -RedirectStandardOutput (Join-Path $private "$Name.out.log") -RedirectStandardError (Join-Path $private "$Name.err.log") -PassThru
}

Push-Location $api
try {
    $env:PLACEPILOT_PILOT = '1'
    $env:PLACEPILOT_WEB_ORIGIN = 'http://127.0.0.1:5176'
    if ($env:PLACEPILOT_PILOT_PASSWORD) { throw 'Use only the private pilot credential file.' }
    Invoke-PilotPython -Arguments @('-m','app.pilot','init')
    $ports = [System.Net.NetworkInformation.IPGlobalProperties]::GetIPGlobalProperties().GetActiveTcpListeners()
    if ($ports.Port -contains 8010 -or $ports.Port -contains 5176) { throw 'Pilot API or frontend port already in use.' }
    if ($ports.Port -contains 55436) {
        $existing = docker compose --env-file $credential -f $compose ps --status running -q pilot-db
        if ($LASTEXITCODE -ne 0 -or -not $existing) { throw 'Port 55436 belongs to another service.' }
    }
    docker compose --env-file $credential -f $compose up -d --wait pilot-db
    if ($LASTEXITCODE -ne 0) { throw 'Pilot database startup failed.' }
    Invoke-PilotPython -Arguments @('-m','alembic','-x','target=pilot','upgrade','head')
    Invoke-PilotPython -Arguments @('-m','alembic','-x','target=pilot','check')
    Invoke-PilotPython -Arguments @('-m','app.pilot','import')
    foreach ($check in 'verify','references') {
        for ($tries = 1; $tries -le 3; $tries++) {
            & $python -m app.pilot $check
            if ($LASTEXITCODE -eq 0) { break }
            if ($tries -eq 3) { throw "Pilot $check did not pass." }
            Start-Sleep -Seconds 3
        }
    }
    npm.cmd --prefix $web run build
    if ($LASTEXITCODE -ne 0) { throw 'Frontend build failed.' }
    $children += Start-PilotService -Name api -Program $python -Directory $api -Arguments @('-m','app.pilot','api')
    Wait-PilotService -Address 'http://127.0.0.1:8010' -Process $children[0]
    $children += Start-PilotService -Name worker -Program $python -Directory $api -Arguments @('-m','app.pilot','worker')
    $node = (Get-Command node.exe).Source
    $children += Start-PilotService -Name web -Program $node -Directory $web -Arguments @('node_modules/vite/bin/vite.js','preview','--mode','pilot','--host','127.0.0.1','--port','5176','--strictPort')
    Wait-PilotService -Address $env:PLACEPILOT_WEB_ORIGIN -Process $children[2]
    Invoke-PilotPython -Arguments @('-m','app.pilot','status','--wait')
    $children.Id | Set-Content -LiteralPath (Join-Path $private 'services.pid')
    Write-Host 'Developer Pilot ready at http://127.0.0.1:5176/register'
    Write-Host "API, worker and frontend process IDs $($children.Id -join ', ')"
} catch {
    foreach ($child in $children) {
        if (-not $child.HasExited) { Stop-Process -InputObject $child }
    }
    throw
} finally {
    $env:PLACEPILOT_PILOT = $oldMode
    $env:PLACEPILOT_WEB_ORIGIN = $oldOrigin
    Pop-Location
}
