# PFS — Windows Uninstaller
# Removes Desktop/Start Menu shortcuts and %LOCALAPPDATA%\PFS while preserving Pictures\PFS.

$ErrorActionPreference = "Stop"

$InstallRoot = Join-Path $env:LOCALAPPDATA "PFS"
$PicturesPfs = Join-Path $env:USERPROFILE "Pictures\PFS"
$Shortcuts = @(
    (Join-Path ([Environment]::GetFolderPath("Desktop")) "PFS.lnk"),
    (Join-Path ([Environment]::GetFolderPath("Programs")) "PFS.lnk")
)

Write-Host ""
Write-Host "Dang go cai dat PFS..." -ForegroundColor Cyan

# Stop any running PFS desktop process launched from %LOCALAPPDATA%\PFS
Get-CimInstance Win32_Process -ErrorAction SilentlyContinue |
    Where-Object {
        $_.CommandLine -and (
            $_.CommandLine -like "*google_flow_image.desktop*" -or
            $_.ExecutablePath -like "$InstallRoot*"
        )
    } |
    ForEach-Object {
        try {
            Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue
        } catch {}
    }

foreach ($lnk in $Shortcuts) {
    if (Test-Path $lnk) {
        Remove-Item -Path $lnk -Force -ErrorAction SilentlyContinue
        Write-Host "Da xoa shortcut: $lnk" -ForegroundColor Gray
    }
}

if (Test-Path $InstallRoot) {
    Remove-Item -Path $InstallRoot -Recurse -Force
    Write-Host "Da xoa thu muc ung dung: $InstallRoot" -ForegroundColor Gray
}

Write-Host ""
Write-Host "Hoan tat go cai dat PFS." -ForegroundColor Green
Write-Host "Thu muc anh & co so du lieu SQLite (pfs.db) duoc giu nguyen an toan tai:" -ForegroundColor Green
Write-Host "  $PicturesPfs" -ForegroundColor White
Write-Host ""
