param(
    [ValidateSet("", "tests", "lint", "site")][string]$Only = "",
    [switch]$Rebuild,
    [string]$FakeNow = "",
    [string]$Ref = "",
    [int]$Cpus = 0,
    [string]$DockerHost = $env:BB_CI_DOCKER_HOST
)
$ErrorActionPreference = "Continue"
$repo = Split-Path $PSScriptRoot -Parent
Set-Location $repo

if (-not $DockerHost) { $DockerHost = "$(git config --get bb.ciDockerHost)".Trim() }
if ($DockerHost) {
    $env:DOCKER_HOST = $DockerHost
    $env:PATH = "$env:SystemRoot\System32\OpenSSH;$env:PATH"
    Write-Host "== Docker host: $DockerHost (nothing runs in a Docker VM on this machine)"
}

docker info --format "{{.OSType}}" 2>$null | Out-Null
if ($LASTEXITCODE -ne 0) {
    if ($DockerHost) { Write-Host "CI MIRROR NOT RUN: Docker at $DockerHost is not answering (is that machine up, and does ssh reach it?)." }
    else { Write-Host "CI MIRROR NOT RUN: Docker is not answering. Start Docker Desktop and run again, or set git config bb.ciDockerHost." }
    exit 3
}

$hash = (Get-FileHash -Algorithm SHA256 (Join-Path $repo "pyproject.toml")).Hash.Substring(0, 12).ToLower()
$dockerfileHash = ((Get-FileHash -Algorithm SHA256 (Join-Path $repo "Dockerfile.ci")).Hash.Substring(0, 4) + (Get-FileHash -Algorithm SHA256 (Join-Path $repo "constraints.txt")).Hash.Substring(0, 4)).ToLower()
$image = "black-bloc-ci:$hash$dockerfileHash"
docker image inspect $image 2>$null | Out-Null
if ($Rebuild -or $LASTEXITCODE -ne 0) {
    Write-Host "== Building $image (pyproject.toml or Dockerfile.ci changed, or -Rebuild)"
    $t0 = Get-Date
    $env:DOCKER_BUILDKIT = "1"
    docker build -f Dockerfile.ci -t $image .
    if ($LASTEXITCODE -ne 0) { Write-Host "CI MIRROR NOT RUN: the image did not build (output above)."; exit 3 }
    Write-Host ("== Built $image in {0:N0}s" -f ((Get-Date) - $t0).TotalSeconds)
}

if ($DockerHost) {
    if (-not $Ref) { $Ref = "HEAD"; Write-Host "== Remote host: mirroring HEAD (uncommitted changes are not sent)" }
    $sha = (git rev-parse --verify "$Ref^{commit}").Trim()
    if ($LASTEXITCODE -ne 0) { Write-Host "CI MIRROR NOT RUN: $Ref is not a commit."; exit 3 }
    Write-Host "== Mirroring commit $($sha.Substring(0, 12)) (streamed to $DockerHost, no bind mount)"
    $share = 8
    if ($Cpus -gt 0) { $share = $Cpus }
    $there = [int](docker info --format "{{.NCPU}}")
    if ($there -lt 1) { $there = $share }
    if ($share -gt $there) { $share = $there }
    $last = $there - 1
    $first = $there - $share
    $envArgs = ""
    if ($FakeNow) { $env:BB_FAKE_NOW = $FakeNow }
    foreach ($var in Get-ChildItem env: | Where-Object { $_.Name -like "BB_*" -and $_.Name -ne "BB_CI_DOCKER_HOST" }) {
        $envArgs += " -e $($var.Name.ToUpper())"
    }
    $gate = "black-bloc-ci-gate"
    $inner = "tar -xf - -C /work && exec python scripts/ci_local.py $Only"
    $line = "git archive $sha | docker run --rm --init -i --name $gate --cpuset-cpus $first-$last --cpu-shares 128 --tmpfs /work:exec,size=1g --tmpfs /tmp:exec,size=4g -e PYTHONPYCACHEPREFIX=/tmp/pycache -e CI=true$envArgs -w /work $image bash -c `"$inner`""
    $waited = 0
    while ("$(docker ps -q --filter "name=^$gate$")".Trim() -or "$(docker ps -q --filter "ancestor=$image")".Trim()) {
        if ($waited -eq 0) { Write-Host "== Another gate is running on $DockerHost. One at a time: waiting for it (up to 20 minutes)." }
        if ($waited -ge 1200) { Write-Host "CI MIRROR NOT RUN: another gate is still running on $DockerHost after 20 minutes. Push again when it has ended."; exit 3 }
        Start-Sleep -Seconds 15
        $waited += 15
    }
    $t0 = Get-Date
    & "$env:SystemRoot\System32\cmd.exe" /d /c $line
    $code = $LASTEXITCODE
    if ($code -eq 125) { Write-Host "CI MIRROR NOT RUN: another gate took the lock on $DockerHost first (container name $gate is in use). Push again when it has ended."; exit 3 }
    Write-Host ("== Wall time {0:N0}s (container start to exit, on $DockerHost)" -f ((Get-Date) - $t0).TotalSeconds)
    exit $code
}

$source = $repo
$scratch = $null
if ($Ref) {
    $sha = (git rev-parse --verify "$Ref^{commit}").Trim()
    if ($LASTEXITCODE -ne 0) { Write-Host "CI MIRROR NOT RUN: $Ref is not a commit."; exit 3 }
    $scratch = Join-Path ([IO.Path]::GetTempPath()) "black-bloc-ci-$($sha.Substring(0, 12))-$PID"
    New-Item -ItemType Directory -Force -Path $scratch | Out-Null
    git archive -o "$scratch.tar" $sha
    & "$env:SystemRoot\System32\tar.exe" -xf "$scratch.tar" -C $scratch
    $unpacked = $LASTEXITCODE
    Remove-Item -LiteralPath "$scratch.tar" -Force
    if ($unpacked -ne 0) { Write-Host "CI MIRROR NOT RUN: could not unpack $sha into $scratch."; exit 3 }
    $source = $scratch
    Write-Host "== Mirroring commit $($sha.Substring(0, 12)) (exported, not the working tree)"
}

$runArgs = @(
    "run", "--rm", "--init",
    "-v", "${source}:/src:ro",
    "--tmpfs", "/work:exec,size=1g",
    "--tmpfs", "/tmp:exec,size=4g",
    "-e", "PYTHONPYCACHEPREFIX=/tmp/pycache",
    "-e", "CI=true",
    "-w", "/work"
)
if ($Cpus -gt 0) { $runArgs += @("--cpuset-cpus", "0-$($Cpus - 1)") }
if ($FakeNow) { $env:BB_FAKE_NOW = $FakeNow }
foreach ($var in Get-ChildItem env: | Where-Object { $_.Name -like "BB_*" }) {
    $runArgs += @("-e", $var.Name.ToUpper())
}
$skip = @("./.git", "./.venv*", "./.claude", "./data/*", "./scripts/scan", "./.env", "./.env.enc",
    "__pycache__", ".pytest_cache", ".ruff_cache", "./node_modules") | ForEach-Object { "--exclude='$_'" }
$copy = "tar -C /src $($skip -join ' ') -cf - . | tar -xf - -C /work"
$runArgs += @($image, "bash", "-c", "$copy && exec python scripts/ci_local.py $Only")

$t0 = Get-Date
try {
    & docker @runArgs
    $code = $LASTEXITCODE
} finally {
    if ($scratch) { Remove-Item -LiteralPath $scratch -Recurse -Force -ErrorAction SilentlyContinue }
}
Write-Host ("== Wall time {0:N0}s (container start to exit)" -f ((Get-Date) - $t0).TotalSeconds)
exit $code
