# Writes dist\twiggy-genie.zip without dependencies, secrets, VCS data or macOS metadata.
$ErrorActionPreference = "Stop"
Add-Type -AssemblyName System.IO.Compression, System.IO.Compression.FileSystem
$root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$skip = "node_modules", ".venv", "venv", ".git", "__MACOSX", ".next", "__pycache__", ".pytest_cache", "dist", ".vercel"
New-Item -ItemType Directory -Force (Join-Path $root "dist") | Out-Null
$out = Join-Path $root "dist\twiggy-genie.zip"
if (Test-Path $out) { Remove-Item $out }
$zip = [System.IO.Compression.ZipFile]::Open($out, "Create")
try {
  Get-ChildItem -LiteralPath $root -Recurse -File -Force | ForEach-Object {
    $rel = $_.FullName.Substring($root.Length + 1).Replace("\", "/")
    $dirs = @($rel.Split("/") | Select-Object -SkipLast 1)
    if ($dirs | Where-Object { $skip -contains $_ -or $_ -like "*.egg-info" }) { return }
    if ($_.Name -eq ".env" -or ($_.Name -like ".env.*" -and $_.Name -ne ".env.example")) { return }
    if ($_.Name -match '\.(pyc|db|db-wal|db-shm|zip|tsbuildinfo)$' -or $_.Name -eq ".DS_Store") { return }
    [System.IO.Compression.ZipFileExtensions]::CreateEntryFromFile($zip, $_.FullName, "twiggy-genie/$rel") | Out-Null
  }
} finally { $zip.Dispose() }
Write-Host "Wrote $out"
