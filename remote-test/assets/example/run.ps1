param([string]$Config = "$PSScriptRoot/config.json", [switch]$LogsOnly,
      [ValidatePattern('^[a-f0-9]{32}$')][string]$RunId)
$ErrorActionPreference = 'Stop'
$c = Get-Content -Raw $Config | ConvertFrom-Json
if ($c.user -notmatch '^[a-zA-Z_][a-zA-Z0-9_-]*$' -or
    $c.host -notmatch '^[a-zA-Z0-9][a-zA-Z0-9.-]*$') { throw 'Fill user and host in config.json (hostname or IPv4).' }
foreach ($path in @($c.workDir)) {
    if ($path -notmatch '^/[a-zA-Z0-9_./-]+$' -or $path -match '(^|/)\.\.(/|$)') { throw 'Invalid workDir.' }
}
if ($c.python -notmatch '^[a-zA-Z0-9_./-]+$' -or $c.python.StartsWith('-')) { throw 'Invalid python executable.' }
if ([int]$c.port -lt 1 -or [int]$c.port -gt 65535) { throw 'Invalid SSH port.' }
function Check($step) { if ($LASTEXITCODE -ne 0) { throw "$step failed: exit $LASTEXITCODE" } }
$target = "$($c.user)@$($c.host)"
$opts = @('-o','BatchMode=yes','-o','ConnectTimeout=10','-o','StrictHostKeyChecking=yes')
if (!$RunId) {
    if ($LogsOnly) { throw 'LogsOnly requires RunId.' }
    $RunId = [guid]::NewGuid().ToString('N')
}
$remote = "$($c.workDir)/$RunId"
$local = "$PSScriptRoot/results/$RunId"
New-Item -ItemType Directory -Force $local | Out-Null
$rc = 0
if (!$LogsOnly) {
    & ssh.exe @opts -p $c.port $target "umask 077; mkdir -p $remote"
    Check 'SSH login / remote directory creation'
    Copy-Item $Config "$local/config.json"
    & scp.exe @opts -P $c.port "$local/config.json" "$PSScriptRoot/remote.py" "${target}:$remote/"
    Check 'upload'
    Write-Host "RunId=$RunId remote=$remote"
    & ssh.exe @opts -p $c.port $target "cd $remote && $($c.python) remote.py > driver.log 2>&1"
    $rc = $LASTEXITCODE
}
# Always retrieve diagnostics, including when the remote driver fails.
$lines = @(& ssh.exe @opts -p $c.port $target "cd $remote && if test -s summary.log; then head -n 20 summary.log; else head -n 20 driver.log; fi")
Check 'retrieve summary'
if (!$lines.Count) { throw "No diagnostic output: $remote" }
$lines | Select-Object -First 20 | Set-Content -Encoding UTF8 "$local/summary.log"
Get-Content "$local/summary.log"
if ($rc -ne 0) { throw "Remote run failed (SSH exit $rc); logs: $remote; local summary: $local/summary.log" }
