# PFS v1.4.0 — One-Line Windows 10/11 PowerShell Installer
# Usage:
#   irm https://raw.githubusercontent.com/preecology/google-flow-image/main/windows/install.ps1 | iex

$ErrorActionPreference = "Stop"

$RepoUrl = "https://github.com/preecology/google-flow-image.git"
$InstallRoot = Join-Path $env:LOCALAPPDATA "PFS"
$RepoDir = Join-Path $InstallRoot "repo"
$VenvDir = Join-Path $InstallRoot ".venv"
$VenvPython = Join-Path $VenvDir "Scripts\python.exe"

function Add-PathEntry {
    param([string]$Dir)
    if (-not $Dir) { return }
    $parts = $env:PATH -split ";"
    if ($parts -notcontains $Dir) {
        $env:PATH = "$Dir;$env:PATH"
    }
}

Write-Host ""
Write-Host "============================================================" -ForegroundColor Cyan
Write-Host "  PFS v1.4.0 — Windows Creative Studio (Neural 4-Layer + Canva)" -ForegroundColor Cyan
Write-Host "============================================================" -ForegroundColor Cyan
Write-Host ""

# Ensure common user tool dirs are visible in current session
Add-PathEntry (Join-Path $env:USERPROFILE ".local\bin")
Add-PathEntry (Join-Path $env:USERPROFILE ".cargo\bin")
Add-PathEntry (Join-Path $env:LOCALAPPDATA "Programs\uv")
Add-PathEntry (Join-Path $env:ProgramFiles "Git\cmd")

# Check Chromium-family browser availability (non-fatal hint)
$BrowserPaths = @(
    "$env:ProgramFiles\Google\Chrome\Application\chrome.exe",
    "${env:ProgramFiles(x86)}\Google\Chrome\Application\chrome.exe",
    "$env:LOCALAPPDATA\Google\Chrome\Application\chrome.exe",
    "$env:ProgramFiles\BraveSoftware\Brave-Browser\Application\brave.exe",
    "${env:ProgramFiles(x86)}\Microsoft\Edge\Application\msedge.exe",
    "$env:ProgramFiles\Microsoft\Edge\Application\msedge.exe"
)
if (-not ($BrowserPaths | Where-Object { Test-Path $_ } | Select-Object -First 1)) {
    Write-Host "[i] Khuyen cai san Chrome / Brave / Edge de dang nhap Google Flow thuan tien." -ForegroundColor Yellow
}

# 1. Install uv if missing
if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
    Write-Host "> [1/6] Dang cai dat uv..." -ForegroundColor White
    powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
    Add-PathEntry (Join-Path $env:USERPROFILE ".local\bin")
    Add-PathEntry (Join-Path $env:USERPROFILE ".cargo\bin")
    Add-PathEntry (Join-Path $env:LOCALAPPDATA "Programs\uv")
}
if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
    throw "Khong tim thay uv sau khi cai dat. Hay mo lai PowerShell va thu lai."
}
Write-Host "v [1/6] Da co uv: $(uv --version)" -ForegroundColor Green

# 2. Check / install Git if needed
if (-not (Get-Command git -ErrorAction SilentlyContinue)) {
    Write-Host "> [2/6] Dang cai dat Git..." -ForegroundColor White
    if (Get-Command winget -ErrorAction SilentlyContinue) {
        winget install --id Git.Git -e --source winget --accept-package-agreements --accept-source-agreements
        Add-PathEntry (Join-Path $env:ProgramFiles "Git\cmd")
        Add-PathEntry (Join-Path ${env:ProgramFiles(x86)} "Git\cmd")
    } else {
        throw "Chua co Git va khong tim thay winget. Hay cai Git tu https://git-scm.com/download/win roi chay lai."
    }
}
if (-not (Get-Command git -ErrorAction SilentlyContinue)) {
    throw "Khong tim thay git sau khi cai dat. Hay mo lai PowerShell va thu lai."
}
Write-Host "v [2/6] Da co git: $(git --version)" -ForegroundColor Green

# 3. Install / upgrade gflow-cli[pptx] + Playwright Chromium
Write-Host "> [3/6] Dang cai / cap nhat gflow-cli[pptx] & Chromium headless..." -ForegroundColor White
try {
    uv tool install --with "gflow-cli[pptx]" --upgrade gflow-cli
} catch {
    uv tool install --upgrade gflow-cli
}
uv tool run --from gflow-cli playwright install chromium

# 4. Clone or update PFS repo into %LOCALAPPDATA%\PFS\repo
Write-Host "> [4/6] Dang tai ma nguon PFS moi nhat..." -ForegroundColor White
New-Item -ItemType Directory -Path $InstallRoot -Force | Out-Null

$LocalRepo = $null
if ($PSScriptRoot) {
    $Candidate = Resolve-Path (Join-Path $PSScriptRoot "..") -ErrorAction SilentlyContinue
    if ($Candidate -and (Test-Path (Join-Path $Candidate.Path "pyproject.toml"))) {
        $LocalRepo = $Candidate.Path
    }
}

if ($LocalRepo -and ($LocalRepo -ne $RepoDir)) {
    if (Test-Path $RepoDir) { Remove-Item -Recurse -Force $RepoDir }
    New-Item -ItemType Directory -Path $RepoDir -Force | Out-Null
    Copy-Item -Path (Join-Path $LocalRepo "pyproject.toml") -Destination $RepoDir -Force
    Copy-Item -Path (Join-Path $LocalRepo "README.md") -Destination $RepoDir -Force
    Copy-Item -Path (Join-Path $LocalRepo "src") -Destination $RepoDir -Recurse -Force
    Copy-Item -Path (Join-Path $LocalRepo "macos") -Destination $RepoDir -Recurse -Force
    Copy-Item -Path (Join-Path $LocalRepo "windows") -Destination $RepoDir -Recurse -Force
} elseif (Test-Path (Join-Path $RepoDir ".git")) {
    git -C $RepoDir fetch --depth 1 origin main
    git -C $RepoDir reset --hard FETCH_HEAD
} else {
    if (Test-Path $RepoDir) { Remove-Item -Recurse -Force $RepoDir }
    git clone --depth 1 $RepoUrl $RepoDir
}

# 5. Create Python 3.12 venv and install package with Windows desktop extra (pywebview)
Write-Host "> [5/6] Dang cai moi truong ung dung Windows (Python 3.12 + pywebview + FastAPI)..." -ForegroundColor White
uv venv --python 3.12 --clear $VenvDir
uv pip install --python $VenvPython -e "$RepoDir[windows]"

# 6. Build PFS.ico, PFS.bat, PFS.vbs, Desktop & Start Menu shortcuts
Write-Host "> [6/6] Dang tao launcher & shortcut tren Desktop / Start Menu..." -ForegroundColor White
& $VenvPython (Join-Path $RepoDir "windows\build_app.py") --dest $InstallRoot --venv $VenvDir

Write-Host ""
Write-Host "============================================================" -ForegroundColor Green
Write-Host "  Cai dat thanh cong PFS v1.3.0!" -ForegroundColor Green
Write-Host "  Ung dung : $InstallRoot\PFS.vbs" -ForegroundColor Green
Write-Host "  Shortcut : Desktop\PFS & Start Menu\PFS" -ForegroundColor Green
Write-Host "  Du lieu  : $env:USERPROFILE\Pictures\PFS (SQLite: pfs.db)" -ForegroundColor Green
Write-Host "============================================================" -ForegroundColor Green
Write-Host ""

# Optional one-time interactive Flow sign-in if not already authenticated
$GflowAuthed = $false
if (Get-Command gflow -ErrorAction SilentlyContinue) {
    try {
        gflow auth status | Out-Null
        if ($LASTEXITCODE -eq 0) { $GflowAuthed = $true }
    } catch {}
}
if (-not $GflowAuthed) {
    Write-Host "[i] Ban chua dang nhap Google Flow tren may nay." -ForegroundColor Yellow
    Write-Host "    Sau khi mo app PFS, bam nut 'Dang nhap bang Google (1 lan)' o goc tren ben phai." -ForegroundColor Yellow
}

Write-Host ""
Write-Host "Dang khoi dong PFS..." -ForegroundColor Cyan
Start-Process -FilePath "wscript.exe" -ArgumentList ('"' + (Join-Path $InstallRoot "PFS.vbs") + '"')
