$ErrorActionPreference = 'Stop'
$manifest = Get-Content installer/release.json -Raw | ConvertFrom-Json
$setup = Join-Path (Resolve-Path dist/installer) "GElandManager-Setup-$($manifest.version).exe"
$target = Join-Path $env:LOCALAPPDATA 'Programs\GElandManager'
if (Test-Path -LiteralPath $target) { throw 'QA requires an unused installer target' }
$data = Join-Path $env:LOCALAPPDATA 'GElandManager'
New-Item -ItemType Directory -Path $data -Force | Out-Null
$sentinel = Join-Path $data 'installer-preservation-test.txt'
Set-Content -LiteralPath $sentinel -Value 'keep existing player data'
$desktop = [Environment]::GetFolderPath('Desktop')
$shortcut = Join-Path $desktop 'GEland 漢化管理器.lnk'
if (Test-Path -LiteralPath $shortcut) { throw 'QA must not replace an existing desktop shortcut' }
function Install-Manager {
  $p = Start-Process -FilePath $setup -ArgumentList @('/VERYSILENT','/SUPPRESSMSGBOXES','/NORESTART','/SP-','/TASKS=desktopicon') -WindowStyle Hidden -PassThru -Wait
  if ($p.ExitCode -ne 0) { throw "Installation failed: $($p.ExitCode)" }
}
Install-Manager
$exe = Join-Path $target 'GEland 漢化管理器.exe'
if ((Get-FileHash -LiteralPath $exe -Algorithm SHA256).Hash.ToLowerInvariant() -ne $manifest.sha256) { throw 'Installed binary differs' }
if (!(Test-Path -LiteralPath $shortcut)) { throw 'Desktop shortcut missing' }
$readback = python scripts/read_shortcut.py $shortcut
if ($LASTEXITCODE -ne 0) { throw 'Native Unicode shortcut read failed' }
$link = $readback | ConvertFrom-Json
python -c "import os,sys; sys.exit(0 if os.path.samefile(sys.argv[1],sys.argv[2]) and os.path.samefile(sys.argv[3],sys.argv[4]) else 1)" $link.target $exe $link.working $target
if ($LASTEXITCODE -ne 0) { throw "Desktop shortcut points elsewhere: $($link.target) / $($link.working)" }
$menu = Join-Path ([Environment]::GetFolderPath('Programs')) 'GEland\GEland 漢化管理器.lnk'
if (!(Test-Path -LiteralPath $menu)) { throw 'Start menu shortcut missing' }
$smoke = Join-Path (Resolve-Path dist/installer) 'installed-startup.json'
$p = Start-Process -FilePath $exe -ArgumentList @('--smoke-test',"`"$smoke`"") -WindowStyle Hidden -PassThru -Wait
if ($p.ExitCode -ne 0 -or !(Test-Path -LiteralPath $smoke)) { throw 'Installed executable failed to start' }
$started = Get-Content -LiteralPath $smoke -Raw | ConvertFrom-Json
if ($started.version -ne $manifest.version -or !$started.frozen -or !$started.production_api_configured) { throw 'Installed executable configuration differs' }
$registration = Get-Content -LiteralPath (Join-Path $data 'desktop-shortcut.json') -Raw | ConvertFrom-Json
if ($registration.target -ne $exe -or !$registration.notified) { throw 'Installer did not register the current desktop entry' }
$normal = Start-Process -FilePath $exe -PassThru
try {
  $maintenance = Join-Path $data 'maintenance-last.json'
  $deadline = (Get-Date).AddSeconds(40)
  while (!(Test-Path -LiteralPath $maintenance) -and (Get-Date) -lt $deadline) { Start-Sleep -Milliseconds 200 }
  if (!(Test-Path -LiteralPath $maintenance)) { throw 'Installed first launch did not finish maintenance' }
  $result = Get-Content -LiteralPath $maintenance -Raw | ConvertFrom-Json
  if ($result.shortcut.status -ne 'already_initialized') { throw 'First launch unexpectedly recreated desktop shortcut' }
  if ((Get-ChildItem -LiteralPath $desktop -Filter 'GEland *.lnk').Count -ne 1) { throw 'First launch duplicated desktop shortcut' }
} finally {
  # Only the installed QA executable is stopped, including its frozen child.
  Get-CimInstance Win32_Process | Where-Object { $_.ExecutablePath -eq $exe } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
  $normal.WaitForExit(10000) | Out-Null
}
Install-Manager
if ((Get-ChildItem -LiteralPath $target -Filter 'GEland*.exe').Count -ne 1) { throw 'Reinstall accumulated executable copies' }
$uninstaller = Join-Path $target 'unins000.exe'
$p = Start-Process -FilePath $uninstaller -ArgumentList @('/VERYSILENT','/SUPPRESSMSGBOXES','/NORESTART') -WindowStyle Hidden -PassThru -Wait
if ($p.ExitCode -ne 0) { throw 'Uninstall failed' }
$deadline = (Get-Date).AddSeconds(20)
while ((Test-Path -LiteralPath $exe) -and (Get-Date) -lt $deadline) { Start-Sleep -Milliseconds 200 }
if ((Test-Path -LiteralPath $exe) -or (Test-Path -LiteralPath $shortcut) -or (Test-Path -LiteralPath $menu)) { throw 'Uninstall left program or shortcuts' }
if (!(Test-Path -LiteralPath $sentinel)) { throw 'Uninstall deleted existing player data' }
$report = @{version=$manifest.version; install=$true; desktop_shortcut_current=$true; start_menu=$true; frozen_startup=$true; normal_first_launch_no_duplicate_shortcut=$true; reinstall_no_duplicate=$true; uninstall=$true; existing_data_preserved=$true; installed_sha256=$manifest.sha256}
$report | ConvertTo-Json | Set-Content dist/installer/verification.json -Encoding utf8
$hash = (Get-FileHash -LiteralPath $setup -Algorithm SHA256).Hash.ToLowerInvariant()
"$hash  $([IO.Path]::GetFileName($setup))" | Set-Content dist/installer/SHA256SUMS-Setup.txt -Encoding ascii
