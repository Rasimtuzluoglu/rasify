#rasify: yerel ag IP'sini .env dosyasina yazar (QR / telefondan erisim icin)
$ErrorActionPreference = "SilentlyContinue"

$root = Split-Path -Parent $PSScriptRoot
$envFile = Join-Path $root ".env"

$ip = Get-NetIPConfiguration |
  Where-Object {
    $_.IPv4Address -and
    $_.NetAdapter.Status -eq "Up" -and
    $_.InterfaceAlias -notmatch "Loopback|vEthernet|VPN|Virtual|Bluetooth|WSL"
  } |
  ForEach-Object { $_.IPv4Address.IPAddress } |
  Where-Object { $_ -notlike "169.254.*" -and $_ -ne "127.0.0.1" } |
  Select-Object -First 1

if (-not $ip) { exit 0 }

$lines = @()
if (Test-Path $envFile) { $lines = @(Get-Content $envFile) }

$updated = $false
$out = @()
foreach ($line in $lines) {
  if ($line -match '^\s*LAN_IP\s*=') {
    $updated = $true
    $out += "LAN_IP=$ip"
  } else {
    $out += $line
  }
}
if (-not $updated) { $out += "LAN_IP=$ip" }

[IO.File]::WriteAllLines($envFile, $out, (New-Object Text.UTF8Encoding($false)))
Write-Host "LAN_IP=$ip"
