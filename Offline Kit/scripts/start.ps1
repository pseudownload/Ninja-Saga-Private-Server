# Starts the local server stack, launches the game client, and shuts the stack
# down again when the client closes. No internet connection is used.
#   -ServerOnly   start the servers but don't launch the client (Stop.bat stops them)

param([switch]$ServerOnly)

. (Join-Path $PSScriptRoot 'common.ps1')

Say ''
Say '  Ninja Sage - offline' 'White'
Say '  --------------------' 'White'
Assert-Layout
if (-not (Test-Path $Php) -or -not (Test-Path $MariaD) -or -not (Test-Path $Node) -or -not (Test-Path (Join-Path $Kit 'data\.seeded'))) {
    Fail 'Setup has not been completed yet. Run Setup.bat first.'
}

$hostsPath = Join-Path $env:SystemRoot 'System32\drivers\etc\hosts'
if (-not (Select-String -Path $hostsPath -Pattern ([regex]::Escape($HostsMarker)) -Quiet)) {
    Warn 'Hosts entries are missing - the client will not find the server. Run Setup.bat again.'
}

Stop-All   # clean up anything left from a previous crash
foreach ($p in @(80, 443, $PhpPort, $DbPort, $PvpPort, $ChatPort)) {
    if (Test-Port $p) { Fail "Port $p is already in use by another program (IIS, Skype, Laragon, XAMPP, another MySQL...). Close it and try again." }
}

try {
    Step 'Starting servers'
    Start-Bg 'mariadb' $MariaD @("--defaults-file=$DataDir\my.ini", '--console') $MariaDir | Out-Null
    Wait-Port $DbPort 'Database'

    # Apply any new migrations (e.g. after pulling repo updates). Fast when nothing changed.
    & $Php (Join-Path $App 'artisan') migrate --force *> (Join-Path $LogDir 'migrate.log')

    $router = Join-Path $App 'vendor\laravel\framework\src\Illuminate\Foundation\resources\server.php'
    # The router script resolves index.php from the working directory, so run inside public\
    Start-Bg 'php' $Php @('-S', "127.0.0.1:$PhpPort", '-t', '.', $router) (Join-Path $App 'public') | Out-Null
    Wait-Port $PhpPort 'Game server (PHP)'

    Start-Bg 'gateway' $Node @((Join-Path $PSScriptRoot 'gateway.js')) $Kit | Out-Null
    Wait-Port 443 'HTTPS gateway'

    Start-Bg 'chat' $Node @('index.js') (Join-Path $App 'chat-server') | Out-Null
    Start-Bg 'pvp'  $Node @('index.js') (Join-Path $App 'pvp-server')  | Out-Null
    Wait-Port $ChatPort 'Chat server'
    Wait-Port $PvpPort 'PvP server'

    # Laravel scheduler: rotates timed events and crew phases
    Start-Bg 'scheduler' $Php @('artisan', 'schedule:work') $App | Out-Null

    # Quick self-test through the same HTTPS path the client uses
    try {
        $r = Invoke-WebRequest -Uri 'https://ninjasage.test/game_data/library.json' -UseBasicParsing -Method Head -TimeoutSec 15
        Ok "Self-test OK (HTTPS $($r.StatusCode))"
    } catch {
        Warn "Self-test failed: $($_.Exception.Message)"
        Warn 'If this is a certificate error, run Setup.bat again. The game may not connect.'
    }

    if ($ServerOnly) {
        Say ''
        Say '  Servers running. Admin panel: https://ninjasage.test/admin' 'Green'
        Say '  Run Stop.bat to shut them down.' 'Green'
        return
    }

    Step 'Launching the game'
    $exe = Get-ClientExe
    Say "    $exe"
    Say '    (Leave this window open. Closing the game stops the servers.)' 'DarkGray'
    $game = Start-Process -FilePath $exe -WorkingDirectory $Client -PassThru
    $game.WaitForExit()
    Say '    Game closed.'
}
finally {
    if (-not $ServerOnly) {
        Step 'Stopping servers'
        Stop-All
        Ok 'Stopped'
    }
}
