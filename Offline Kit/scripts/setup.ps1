# One-time setup for the Ninja Sage offline kit. Needs internet ONCE (to download
# PHP, MariaDB, Node and the PHP libraries); after that the game runs fully offline.
# Must run as administrator (hosts file + certificate trust). Setup.bat handles that.
#
# Already have the zips? Drop them in "Offline Kit\runtime\downloads" first and
# setup will use them instead of downloading:
#   php-8.4.*-nts-Win32-vs17-x64.zip, mariadb-11.4.*-winx64.zip,
#   node-v22.*-win-x64.zip, composer.phar

param([switch]$SkipHosts, [switch]$SkipCert, [switch]$ResetDatabase)

. (Join-Path $PSScriptRoot 'common.ps1')

$MariaVersion = '11.4.4'
$NodeVersion  = '22.11.0'

function Get-Download([string]$pattern, [string[]]$urls, [string]$fileName) {
    New-Item -ItemType Directory -Force -Path $Downloads | Out-Null
    $existing = Get-ChildItem -Path $Downloads -Filter $pattern -File -ErrorAction SilentlyContinue | Sort-Object Name -Descending | Select-Object -First 1
    if ($existing -and $existing.Length -gt 1MB -or ($existing -and $pattern -like '*.phar')) {
        Ok "Using $($existing.Name) from downloads folder"
        return $existing.FullName
    }
    foreach ($u in $urls) {
        $name = if ($fileName) { $fileName } else { [IO.Path]::GetFileName(([Uri]$u).AbsolutePath) }
        $dest = Join-Path $Downloads $name
        try {
            Say "    Downloading $u"
            Invoke-WebRequest -Uri $u -OutFile $dest -UseBasicParsing
            return $dest
        } catch {
            Warn "    failed: $($_.Exception.Message)"
            Remove-Item $dest -Force -ErrorAction SilentlyContinue
        }
    }
    Fail "Could not download $pattern. Download it manually into $Downloads and run Setup again."
}

function Expand-To([string]$zip, [string]$target) {
    $tmp = Join-Path $Runtime ('_extract_' + [Guid]::NewGuid().ToString('N'))
    Expand-Archive -Path $zip -DestinationPath $tmp -Force
    $items = @(Get-ChildItem $tmp)
    # Zips that wrap everything in one top-level folder: use that folder
    $src = if ($items.Count -eq 1 -and $items[0].PSIsContainer) { $items[0].FullName } else { $tmp }
    if (Test-Path $target) { Remove-Item $target -Recurse -Force }
    Move-Item $src $target
    if (Test-Path $tmp) { Remove-Item $tmp -Recurse -Force }
}

# ─────────────────────────────────────────────────────────────────────────────
Say ''
Say '  Ninja Sage - offline setup' 'White'
Say '  ---------------------------' 'White'
Assert-Layout
if (-not (Test-Admin)) { Fail 'Setup must run as administrator. Use Setup.bat.' }
New-Item -ItemType Directory -Force -Path $Runtime, $LogDir | Out-Null
Stop-All

# ── 1. PHP 8.4 ───────────────────────────────────────────────────────────────
Step '1/9  PHP 8.4'
if (-not (Test-Path $Php)) {
    $phpUrls = @()
    try {
        $rel = Invoke-RestMethod -Uri 'https://windows.php.net/downloads/releases/releases.json' -UseBasicParsing
        $entry = $rel.'8.4'
        $zipName = $entry.'nts-vs17-x64'.zip.path
        if ($zipName) { $phpUrls += "https://windows.php.net/downloads/releases/$zipName" }
    } catch { Warn "Could not read PHP release list: $($_.Exception.Message)" }
    # Fallbacks (archived builds stay at these URLs permanently)
    foreach ($v in @('8.4.14', '8.4.13', '8.4.12', '8.4.10')) {
        $phpUrls += "https://windows.php.net/downloads/releases/archives/php-$v-nts-Win32-vs17-x64.zip"
    }
    $zip = Get-Download 'php-8.4*-nts-Win32-vs17-x64.zip' $phpUrls
    Expand-To $zip $PhpDir

    # php.ini: enable the extensions Laravel + Filament need
    $ini = Get-Content (Join-Path $PhpDir 'php.ini-production') -Raw
    foreach ($ext in 'curl', 'fileinfo', 'gd', 'intl', 'mbstring', 'mysqli', 'openssl', 'pdo_mysql', 'sodium', 'zip', 'exif') {
        $ini = $ini -replace (";extension=$ext\b"), "extension=$ext"
    }
    $ini = $ini -replace ';extension_dir = "ext"', 'extension_dir = "ext"'
    $ini = $ini -replace 'memory_limit = \d+M', 'memory_limit = 1024M'
    $ini = $ini -replace 'max_execution_time = \d+', 'max_execution_time = 300'
    $ini += "`r`n[Date]`r`ndate.timezone = UTC`r`n[opcache]`r`nopcache.enable_cli=0`r`n"
    $ini += "zend_extension=opcache`r`nopcache.enable=1`r`n"
    $ini += "[curl]`r`ncurl.cainfo = `"$CertDir\ca.crt`"`r`n"
    Set-Content -Path (Join-Path $PhpDir 'php.ini') -Value $ini -Encoding ASCII
}
& $Php -v 2>$null | Out-Null
if ($LASTEXITCODE -ne 0) {
    Warn 'PHP did not start - installing the Microsoft Visual C++ runtime it needs...'
    $vc = Get-Download 'vc_redist.x64.exe' @('https://aka.ms/vs/17/release/vc_redist.x64.exe') 'vc_redist.x64.exe'
    Start-Process $vc -ArgumentList '/install', '/passive', '/norestart' -Wait
    & $Php -v | Out-Null
    if ($LASTEXITCODE -ne 0) { Fail 'PHP still does not run. Install the Visual C++ 2015-2022 x64 redistributable and retry.' }
}
Ok ((& $Php -r 'echo "PHP ".PHP_VERSION;'))

# ── 2. MariaDB ───────────────────────────────────────────────────────────────
Step '2/9  MariaDB'
if (-not (Test-Path $MariaD)) {
    $zip = Get-Download 'mariadb-*-winx64.zip' @(
        "https://archive.mariadb.org/mariadb-$MariaVersion/winx64-packages/mariadb-$MariaVersion-winx64.zip",
        "https://downloads.mariadb.org/rest-api/mariadb/$MariaVersion/mariadb-$MariaVersion-winx64.zip")
    Expand-To $zip $MariaDir
}
Ok 'MariaDB ready'

# ── 3. Node.js ───────────────────────────────────────────────────────────────
Step '3/9  Node.js'
if (-not (Test-Path $Node)) {
    $zip = Get-Download 'node-v*-win-x64.zip' @("https://nodejs.org/dist/v$NodeVersion/node-v$NodeVersion-win-x64.zip")
    Expand-To $zip $NodeDir
}
Ok ("Node " + (& $Node -v))

# ── 4. Certificates ──────────────────────────────────────────────────────────
Step '4/9  Local HTTPS certificate'
Invoke-Exe $Php @((Join-Path $PSScriptRoot 'make-certs.php'), $CertDir)
if (-not $SkipCert) {
    $ca = New-Object Security.Cryptography.X509Certificates.X509Certificate2 (Join-Path $CertDir 'ca.crt')
    $store = New-Object Security.Cryptography.X509Certificates.X509Store 'Root', 'LocalMachine'
    $store.Open('ReadWrite')
    $already = $store.Certificates | Where-Object { $_.Thumbprint -eq $ca.Thumbprint }
    if (-not $already) { $store.Add($ca); Ok 'Local CA added to Trusted Root store' } else { Ok 'Local CA already trusted' }
    $store.Close()
}

# ── 5. Hosts file ────────────────────────────────────────────────────────────
Step '5/9  Hosts file'
if (-not $SkipHosts) {
    $hostsPath = Join-Path $env:SystemRoot 'System32\drivers\etc\hosts'
    $lines = @(Get-Content $hostsPath -ErrorAction SilentlyContinue | Where-Object { $_ -notmatch [regex]::Escape($HostsMarker) })
    foreach ($h in $GameHosts) { $lines += "127.0.0.1`t$h`t$HostsMarker" }
    Set-Content -Path $hostsPath -Value $lines -Encoding ASCII
    & ipconfig.exe /flushdns | Out-Null
    Ok ("Pointed " + ($GameHosts -join ', ') + ' at 127.0.0.1')
}

# ── 6. Database server ───────────────────────────────────────────────────────
Step '6/9  Database'
if ($ResetDatabase -and (Test-Path $DataDir)) {
    Warn 'Resetting database (all accounts and progress will be deleted)'
    Remove-Item $DataDir -Recurse -Force
    Remove-Item (Join-Path $Kit 'data\.seeded') -Force -ErrorAction SilentlyContinue
}
if (-not (Test-Path (Join-Path $DataDir 'my.ini'))) {
    New-Item -ItemType Directory -Force -Path (Split-Path $DataDir) | Out-Null
    Invoke-Exe (Join-Path $MariaDir 'bin\mariadb-install-db.exe') @("--datadir=$DataDir", "--port=$DbPort")
    Add-Content (Join-Path $DataDir 'my.ini') "`r`n[mysqld]`r`nbind-address=127.0.0.1`r`ncharacter-set-server=utf8mb4`r`ncollation-server=utf8mb4_unicode_ci`r`n"
}
New-Item -ItemType Directory -Force -Path (Split-Path $PidFile) | Out-Null
Start-Bg 'mariadb' $MariaD @("--defaults-file=$DataDir\my.ini", '--console') $MariaDir | Out-Null
Wait-Port $DbPort 'MariaDB'
Invoke-Exe $MariaCli @('-uroot', '-h127.0.0.1', "-P$DbPort", '-e',
    'CREATE DATABASE IF NOT EXISTS ninjasage CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;')

# ── 7. Laravel app ───────────────────────────────────────────────────────────
Step '7/9  Game server (Laravel)'
& (Join-Path $PSScriptRoot 'configure-app.ps1')

if (-not (Test-Path (Join-Path $App 'vendor\autoload.php'))) {
    if (-not (Test-Path $Composer)) {
        $c = Get-Download 'composer.phar' @('https://getcomposer.org/download/latest-stable/composer.phar') 'composer.phar'
        Copy-Item $c $Composer -Force
    }
    Say '    Installing PHP libraries (composer) - this takes a few minutes...'
    Invoke-Exe $Php @($Composer, 'install', '--no-dev', '--no-interaction', '--prefer-dist', '--optimize-autoloader') $App
}
Ok 'PHP libraries installed'
& (Join-Path $PSScriptRoot 'configure-app.ps1') | Out-Null   # now that vendor exists: per-install APP_KEY

# ── 8. Migrate + seed ────────────────────────────────────────────────────────
Step '8/9  Database tables and game data'
Invoke-Exe $Php @('artisan', 'config:clear') $App
Invoke-Exe $Php @('artisan', 'migrate', '--force') $App
$seeded = Join-Path $Kit 'data\.seeded'
if (-not (Test-Path $seeded)) {
    Invoke-Exe $Php @('artisan', 'db:seed', '--force') $App
    Set-Content $seeded (Get-Date -Format o)
    Ok 'Game data seeded'
} else { Ok 'Game data already seeded (use Setup.bat -ResetDatabase to start over)' }

# ── 9. Node servers (chat + PvP) ─────────────────────────────────────────────
Step '9/9  Chat and PvP servers'
foreach ($svc in 'chat-server', 'pvp-server') {
    $dir = Join-Path $App $svc
    if (-not (Test-Path (Join-Path $dir 'node_modules\socket.io'))) {
        Say "    npm install in $svc"
        $npm = Join-Path $NodeDir 'npm.cmd'
        Invoke-Exe $npm @('install', '--omit=dev', '--no-audit', '--no-fund') $dir
    }
}
Ok 'Node dependencies present'

Stop-All
Say ''
Say '  Setup complete. Run Play.bat to start the game (no internet needed).' 'Green'
Say '  Admin panel while playing: https://ninjasage.test/admin  (admin@admin.test / admin)' 'Green'
Say ''
