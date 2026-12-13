#rasify: kullanilabilir portu bulur ve .env dosyasina HOST_PORT olarak yazar
$ErrorActionPreference = "SilentlyContinue"

$root = Split-Path -Parent $PSScriptRoot
$envFile = Join-Path $root ".env"

function Test-Free([int]$port) {
  -not (Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue)
}

function Read-EnvPort {
  if (-not (Test-Path $envFile)) { return $null }
  foreach ($line in (Get-Content $envFile)) {
    if ($line -match '^\s*HOST_PORT\s*=\s*(\d+)') { return [int]$Matches[1] }
  }
  return $null
}

function Write-EnvPort([int]$port) {
  $out = @()
  $updated = $false
  if (Test-Path $envFile) {
    foreach ($line in (Get-Content $envFile)) {
      if ($line -match '^\s*HOST_PORT\s*=') {
        $out += "HOST_PORT=$port"
        $updated = $true
      } else {
        $out += $line
      }
    }
  }
  if (-not $updated) { $out += "HOST_PORT=$port" }
  [IO.File]::WriteAllLines($envFile, $out, (New-Object Text.UTF8Encoding($false)))
}

# 1) Kendi container'imiz calisiyorsa gercek eslemeyi kullan
$running = (docker ps --filter "name=rasify" --filter "status=running" --format "{{.Names}}")
if ($running -eq "rasify") {
  $mapping = (docker port rasify 8765/tcp) | Select-Object -First 1
  if ($mapping -match ':(\d+)\s*$') {
    $livePort = [int]$Matches[1]
    Write-EnvPort $livePort
    Write-Output $livePort
    exit 0
  }
}

# 2) .env'deki port bos mu?
$current = Read-EnvPort
if ($current -and (Test-Free $current)) {
  Write-EnvPort $current
  Write-Output $current
  exit 0
}

# 3) Ilk bos portu bul
$port = 8765
for ($p = 8765; $p -le 8799; $p++) {
  if (Test-Free $p) { $port = $p; break }
}

Write-EnvPort $port
Write-Output $port
