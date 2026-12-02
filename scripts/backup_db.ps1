# Nightly pull of the live Black Bloc DB; notes in docs/info/code-notes.md, runbook in docs/access/RECOVERY.md.
param(
    [string]$Flyctl = "$env:LOCALAPPDATA/Microsoft/WinGet/Packages/Fly-io.flyctl_Microsoft.Winget.Source_8wekyb3d8bbwe/flyctl.exe",
    [string]$Dir = "$env:USERPROFILE\black-bloc-backups",
    [string]$Python = (Join-Path (Split-Path $PSScriptRoot -Parent) '.venv\Scripts\python.exe')
)
New-Item -ItemType Directory -Force $Dir | Out-Null
$log = Join-Path $Dir 'backup.log'
function Write-Log([string]$line) { Add-Content $log "$(Get-Date -Format o) $line" }
Get-ChildItem $Dir -File | Where-Object { $_.Name -like 'backup-*.part' -or $_.Name -like 'guides-*.part' } | Remove-Item -Force -Confirm:$false
$stamp = Get-Date -Format 'yyyy-MM-dd'
$out = Join-Path $Dir "backup-$stamp.sqlite3"
$part = Join-Path $Dir "backup-$stamp.$([guid]::NewGuid().ToString('N')).part"
$remote = "/data/black_bloc-nightly-snapshot.sqlite3"
$tokenFile = Join-Path $Dir 'fly-backup-token.txt'
if (Test-Path $tokenFile) {
    $env:FLY_ACCESS_TOKEN = (Get-Content $tokenFile -Raw).Trim()
    $auth = 'token'
} else {
    $auth = 'login'
}
& $Flyctl status --app black-bloc 2>&1 | Out-Null
if ($LASTEXITCODE -ne 0) {
    Write-Log "FAILED (flyctl cannot reach black-bloc by $auth - token file missing or revoked, or the login lapsed; nothing was pulled)"
    exit 1
}
$kept = if (Test-Path $out) { '; the earlier copy for today was kept' } else { '' }
& $Flyctl ssh console --app black-bloc -C "rm -f $remote" 2>&1 | Out-Null
$said = (& $Flyctl ssh console --app black-bloc -C "python3 -m black_bloc.dbsnapshot" 2>&1 | Out-String)
if ($said -notmatch 'snapshot written to') {
    Write-Log "FAILED (snapshot step did not report success by $auth; nothing was pulled$kept)"
    exit 1
}
& $Flyctl ssh sftp get $remote $part --app black-bloc 2>&1 | Out-Null
& $Flyctl ssh console --app black-bloc -C "rm -f $remote" 2>&1 | Out-Null

$shots = Join-Path $Dir "guides-$stamp.tar"
$shotsPart = Join-Path $Dir "guides-$stamp.$([guid]::NewGuid().ToString('N')).part"
$remoteTar = "/data/guides-backup.tar"
$tar = Join-Path $env:SystemRoot 'System32\tar.exe'
& $Flyctl ssh console --app black-bloc -C "rm -f $remoteTar" 2>&1 | Out-Null
& $Flyctl ssh console --app black-bloc -C "sh -c 'cd /data && tar cf $remoteTar guides 2>/dev/null || true'" 2>&1 | Out-Null
& $Flyctl ssh sftp get $remoteTar $shotsPart --app black-bloc 2>&1 | Out-Null
& $Flyctl ssh console --app black-bloc -C "rm -f $remoteTar" 2>&1 | Out-Null
$tarOk = $false
if ((Test-Path $shotsPart) -and ((Get-Item $shotsPart).Length -gt 0) -and (Test-Path $tar)) {
    & $tar -tf $shotsPart 2>&1 | Out-Null
    $tarOk = ($LASTEXITCODE -eq 0)
}
if ($tarOk) {
    Move-Item -Force $shotsPart $shots
    Write-Log "shots $shots $((Get-Item $shots).Length) bytes"
    Get-ChildItem $Dir -Filter 'guides-*.tar' | Sort-Object Name -Descending | Select-Object -Skip 14 | Remove-Item -Force -Confirm:$false
} else {
    if (Test-Path $shotsPart) { Remove-Item -Force -Confirm:$false $shotsPart }
    Write-Log "NO SHOTS (/data/guides did not come back - normal before the first capture session)"
}

$reason = $null
$integrity = 'integrity not run'
if (-not (Test-Path $part)) {
    $reason = 'no file came back from the pull'
} elseif ((Get-Item $part).Length -le 10000) {
    $reason = "the pulled file is $((Get-Item $part).Length) bytes - too small"
} else {
    $head = New-Object byte[] 16
    $fs = [System.IO.File]::OpenRead($part)
    try { $read = $fs.Read($head, 0, 16) } finally { $fs.Close() }
    $magic = [System.Text.Encoding]::ASCII.GetBytes("SQLite format 3`0")
    if ($read -ne 16 -or [Convert]::ToBase64String($head) -ne [Convert]::ToBase64String($magic)) {
        $reason = 'the pulled file is not a SQLite database'
    } elseif (Test-Path $Python) {
        $check = 'import sqlite3,sys,pathlib;c=sqlite3.connect(pathlib.Path(sys.argv[1]).as_uri()+''?mode=ro&immutable=1'',uri=True);print(c.execute(''PRAGMA integrity_check'').fetchone()[0]);c.close()'
        $said = @(& $Python -c $check $part 2>$null)
        $rc = $LASTEXITCODE
        $first = if ($said.Count) { "$($said[0])".Trim() } else { '' }
        if ($rc -eq 0 -and $first -eq 'ok') {
            $integrity = 'integrity ok'
        } else {
            $reason = "integrity check failed (exit $rc, said: $first)"
        }
    }
}
if ($reason) {
    if (Test-Path $part) { Remove-Item -Force -Confirm:$false $part }
    Write-Log "FAILED ($reason$kept)"
    exit 1
}
Move-Item -Force $part $out
Write-Log "ok by $auth $out $((Get-Item $out).Length) bytes $integrity"
Get-ChildItem $Dir -Filter 'backup-*.sqlite3' | Sort-Object Name -Descending | Select-Object -Skip 14 | Remove-Item -Force -Confirm:$false
