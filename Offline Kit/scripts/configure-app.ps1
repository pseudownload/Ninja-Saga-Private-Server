# Writes the Laravel .env for offline play and applies small fixes the repo needs
# to install cleanly on a fresh database. Safe to run repeatedly.

. (Join-Path $PSScriptRoot 'common.ps1')

$envFile = Join-Path $App '.env'
if (-not (Test-Path $envFile)) { Copy-Item (Join-Path $App '.env.example') $envFile }

function Set-EnvValue([string]$text, [string]$key, [string]$value) {
    $line = "$key=$value"
    $pattern = "(?m)^$([regex]::Escape($key))=[^\r\n]*"
    if ($text -match $pattern) { return [regex]::Replace($text, $pattern, [Text.RegularExpressions.MatchEvaluator] { param($m) $line }, 1) }
    return $text.TrimEnd() + "`r`n$line`r`n"
}

$skills = (Join-Path $Client 'skills') -replace '\\', '/'
$enemy  = (Join-Path $Client 'enemy')  -replace '\\', '/'

# Keep the chat admin secret stable across runs
$text = Get-Content $envFile -Raw
$secret = $null
if ($text -match '(?m)^CHAT_ADMIN_SECRET=(.+)$' -and $Matches[1] -notmatch 'change-me') { $secret = $Matches[1].Trim() }
if (-not $secret) { $secret = [Guid]::NewGuid().ToString('N') }

$values = [ordered]@{
    'APP_ENV'           = 'local'
    'APP_DEBUG'         = 'false'
    'APP_URL'           = 'https://ninjasage.test'
    'DB_CONNECTION'     = 'mysql'
    'DB_HOST'           = '127.0.0.1'
    'DB_PORT'           = "$DbPort"
    'DB_DATABASE'       = 'ninjasage'
    'DB_USERNAME'       = 'root'
    'DB_PASSWORD'       = ''
    'QUEUE_CONNECTION'  = 'sync'            # no queue worker needed offline
    'LOG_LEVEL'         = 'warning'
    'PVP_SOCKET_URL'    = "http://127.0.0.1:$PvpPort/pvp"
    'CHAT_SOCKET_URL'   = "http://127.0.0.1:$ChatPort"
    'CHAT_INTERNAL_URL' = "http://127.0.0.1:$ChatPort"
    'CHAT_ADMIN_SECRET' = $secret
    'SKILL_SWF_PATH'    = "`"$skills`""
    'ENEMY_SWF_PATH'    = "`"$enemy`""
}
foreach ($k in $values.Keys) { $text = Set-EnvValue $text $k $values[$k] }
[IO.File]::WriteAllText($envFile, $text, (New-Object Text.UTF8Encoding $false))
Ok '.env written for offline play'

# APP_KEY: the example ships a shared key; give this install its own.
if ($text -match 'dMdUDJZDeNQAZ2vurPKmdOWnqoMDeY2xCyWDnESWGcQ=' -and (Test-Path (Join-Path $App 'vendor\autoload.php'))) {
    Invoke-Exe $Php @('artisan', 'key:generate', '--force') $App
}

# Fix: game_events.image_url is NOT NULL, but a later seeding migration inserts rows
# without it, which aborts "migrate" on a fresh MySQL/MariaDB database.
$mig = Join-Path $App 'database\migrations\2026_01_01_000004_create_game_data_table.php'
if (Test-Path $mig) {
    $m = Get-Content $mig -Raw
    $fixed = $m -replace "\`$table->string\('image_url'\);", "`$table->string('image_url')->nullable();"
    if ($fixed -ne $m) { [IO.File]::WriteAllText($mig, $fixed, (New-Object Text.UTF8Encoding $false)); Ok 'Patched game_events.image_url migration' }
}

# Fix: GameDataSeeder reads storage/app/private/game_data/*.json, but the repo keeps
# those files in public/game_data. Without this copy, no items/skills/pets are seeded.
$src = Join-Path $App 'public\game_data'
$dst = Join-Path $App 'storage\app\private\game_data'
New-Item -ItemType Directory -Force -Path $dst | Out-Null
Copy-Item (Join-Path $src '*.json') $dst -Force
Ok 'Game data files staged for seeding'

# Node servers read their DB settings from their own .env files
foreach ($svc in 'chat-server', 'pvp-server') {
    $f = Join-Path $App "$svc\.env"
    $port = if ($svc -eq 'chat-server') { $ChatPort } else { $PvpPort }
    $content = @(
        "PORT=$port",
        'DB_HOST=127.0.0.1',
        "DB_PORT=$DbPort",
        'DB_NAME=ninjasage',
        'DB_USER=root',
        'DB_PASS=',
        "CHAT_ADMIN_SECRET=$secret"
    )
    Set-Content -Path $f -Value $content -Encoding ASCII
}
Ok 'Chat/PvP server settings written'
