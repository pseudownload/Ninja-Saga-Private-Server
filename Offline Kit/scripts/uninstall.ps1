# Undoes the system changes Setup made: hosts entries and the trusted local CA.
# Your downloaded runtimes and save data stay in the "Offline Kit" folder; delete
# the folder to remove them too.

. (Join-Path $PSScriptRoot 'common.ps1')
if (-not (Test-Admin)) { Fail 'Run Uninstall.bat (it asks for administrator rights).' }

Stop-All

Step 'Removing hosts entries'
$hostsPath = Join-Path $env:SystemRoot 'System32\drivers\etc\hosts'
$lines = @(Get-Content $hostsPath | Where-Object { $_ -notmatch [regex]::Escape($HostsMarker) })
Set-Content -Path $hostsPath -Value $lines -Encoding ASCII
& ipconfig.exe /flushdns | Out-Null
Ok 'Hosts file restored'

Step 'Removing the local certificate authority'
$store = New-Object Security.Cryptography.X509Certificates.X509Store 'Root', 'LocalMachine'
$store.Open('ReadWrite')
$ours = @($store.Certificates | Where-Object { $_.Subject -like '*Ninja Sage Offline Local CA*' })
foreach ($c in $ours) { $store.Remove($c) }
$store.Close()
Ok "Removed $($ours.Count) certificate(s)"
