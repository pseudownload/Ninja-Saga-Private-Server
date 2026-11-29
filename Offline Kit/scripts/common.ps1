# Shared paths and helpers for the Ninja Sage offline kit.
# Works with Windows PowerShell 5.1 (built into Windows 10/11).

$ErrorActionPreference = 'Stop'
$ProgressPreference    = 'SilentlyContinue'   # makes Invoke-WebRequest much faster
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12

$Kit       = Split-Path -Parent $PSScriptRoot
$Repo      = Split-Path -Parent $Kit
$App       = Join-Path $Repo 'Database\Laragon\ninjasage'
$Client    = Join-Path $Repo 'Custom Client\NS Custom Client V1'
$Runtime   = Join-Path $Kit 'runtime'
$Downloads = Join-Path $Runtime 'downloads'
$DataDir   = Join-Path $Kit 'data\mysql'
$CertDir   = Join-Path $Kit 'certs'
$LogDir    = Join-Path $Kit 'logs'
$PidFile   = Join-Path $Runtime 'pids.txt'

$PhpDir     = Join-Path $Runtime 'php'
$MariaDir   = Join-Path $Runtime 'mariadb'
$NodeDir    = Join-Path $Runtime 'node'
$Php        = Join-Path $PhpDir 'php.exe'
$Node       = Join-Path $NodeDir 'node.exe'
$Composer   = Join-Path $Runtime 'composer.phar'
$MariaD     = Join-Path $MariaDir 'bin\mariadbd.exe'
$MariaCli   = Join-Path $MariaDir 'bin\mariadb.exe'
$MariaAdmin = Join-Path $MariaDir 'bin\mariadb-admin.exe'

# Ports. MariaDB uses 3307 so it never collides with an existing MySQL on 3306.
$DbPort   = 3307
$PhpPort  = 8000
$PvpPort  = 3000
$ChatPort = 3002

$GameHosts = @('ninjasage.test', 'clan.ninjasage.id', 'crew.ninjasage.id',
               'clan-dev.ninjasage.id', 'crew-dev.ninjasage.id')
$HostsMarker = '# ninja-sage-offline'

function Say($msg, $color = 'Gray') { Write-Host $msg -ForegroundColor $color }
function Step($msg) { Write-Host ''; Write-Host "==> $msg" -ForegroundColor Cyan }
function Ok($msg)   { Write-Host "    $msg" -ForegroundColor Green }
function Warn($msg) { Write-Host "    $msg" -ForegroundColor Yellow }
function Fail($msg) { Write-Host ''; Write-Host "ERROR: $msg" -ForegroundColor Red; throw $msg }

function Test-Admin {
    $id = [Security.Principal.WindowsIdentity]::GetCurrent()
    (New-Object Security.Principal.WindowsPrincipal $id).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
}

function Test-Port([int]$port) {
    $c = New-Object Net.Sockets.TcpClient
    try {
        $iar = $c.BeginConnect('127.0.0.1', $port, $null, $null)
        if ($iar.AsyncWaitHandle.WaitOne(300) -and $c.Connected) { return $true }
        return $false
    } catch { return $false } finally { $c.Close() }
}

function Wait-Port([int]$port, [string]$name, [int]$seconds = 60) {
    $deadline = (Get-Date).AddSeconds($seconds)
    while ((Get-Date) -lt $deadline) {
        if (Test-Port $port) { Ok "$name is up (port $port)"; return }
        Start-Sleep -Milliseconds 500
    }
    Fail "$name did not start on port $port within $seconds s. See the logs folder: $LogDir"
}

function Invoke-Exe([string]$exe, [string[]]$arguments, [string]$workDir = $null) {
    $old = Get-Location
    if ($workDir) { Set-Location $workDir }
    try {
        & $exe @arguments
        if ($LASTEXITCODE -ne 0) { Fail "'$([IO.Path]::GetFileName($exe)) $($arguments -join ' ')' exited with code $LASTEXITCODE" }
    } finally { Set-Location $old }
}

function Start-Bg([string]$name, [string]$exe, [string[]]$arguments, [string]$workDir, [hashtable]$envVars = @{}) {
    New-Item -ItemType Directory -Force -Path $LogDir | Out-Null
    foreach ($k in $envVars.Keys) { [Environment]::SetEnvironmentVariable($k, [string]$envVars[$k], 'Process') }
    # Start-Process needs each argument quoted when it contains spaces
    $argLine = ($arguments | ForEach-Object { if ($_ -match '\s') { '"' + $_ + '"' } else { $_ } }) -join ' '
    $p = Start-Process -FilePath $exe -ArgumentList $argLine -WorkingDirectory $workDir -WindowStyle Hidden -PassThru `
         -RedirectStandardOutput (Join-Path $LogDir "$name.log") -RedirectStandardError (Join-Path $LogDir "$name.err.log")
    foreach ($k in $envVars.Keys) { [Environment]::SetEnvironmentVariable($k, $null, 'Process') }
    Add-Content -Path $PidFile -Value "$name=$($p.Id)"
    return $p
}

function Stop-All {
    if (Test-Path $PidFile) {
        foreach ($line in Get-Content $PidFile) {
            $parts = $line -split '=', 2
            if ($parts.Count -eq 2) {
                # /T kills child processes too (e.g. php artisan workers)
                & taskkill.exe /PID $parts[1] /T /F 2>$null | Out-Null
            }
        }
        Remove-Item $PidFile -Force -ErrorAction SilentlyContinue
    }
    # Make sure MariaDB is down even if it was started outside this session
    if ((Test-Path $MariaD) -and (Test-Port $DbPort)) {
        & $MariaAdmin -uroot -h127.0.0.1 "-P$DbPort" shutdown 2>$null | Out-Null
    }
}

function Assert-Layout {
    if (-not (Test-Path (Join-Path $App 'artisan'))) {
        Fail "Laravel app not found at $App. Put the 'Offline Kit' folder in the root of the Ninja-Saga-Private-Server repository (next to 'Database' and 'Custom Client')."
    }
    if (-not (Test-Path (Join-Path $Client 'NinjaSage.swf'))) {
        Fail "Game client not found at $Client."
    }
}

function Get-ClientExe {
    $exe = Get-ChildItem -Path $Client -Filter *.exe -File | Where-Object { $_.Name -notmatch 'rcedit|unins' } | Select-Object -First 1
    if (-not $exe) { Fail "No client .exe found in $Client" }
    return $exe.FullName
}
