# Build a standalone Windows EXE: dist\ExponentialIdleSolver.exe
# Run from the project folder:  .\build_exe.ps1
$ErrorActionPreference = "Stop"
Set-Location -LiteralPath $PSScriptRoot

$python = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
if (-not (Test-Path -LiteralPath $python)) {
    throw "No .venv\Scripts\python.exe. Create a venv and install requirements-dev.txt."
}

$platformTools = $env:ANDROID_PLATFORM_TOOLS
if (-not $platformTools) {
    $candidates = @(
        "C:\platform-tools",
        (Join-Path $env:LOCALAPPDATA "Android\Sdk\platform-tools")
    )
    $platformTools = $candidates | Where-Object { Test-Path -LiteralPath (Join-Path $_ "adb.exe") } | Select-Object -First 1
}
if (-not $platformTools -or -not (Test-Path -LiteralPath (Join-Path $platformTools "adb.exe"))) {
    throw "adb.exe not found. Set ANDROID_PLATFORM_TOOLS to the platform-tools folder."
}

$adbFiles = @("adb.exe", "AdbWinApi.dll", "AdbWinUsbApi.dll")
$extra = @()
foreach ($name in $adbFiles) {
    $path = Join-Path $platformTools $name
    if (-not (Test-Path -LiteralPath $path)) { throw "Missing $path" }
    $extra += @("--add-binary", "$path;platform-tools")
}

$argsList = @(
    "-m", "PyInstaller",
    "--noconfirm", "--clean",
    "--onefile", "--windowed",
    "--name", "ExponentialIdleSolver",
    "--icon", "assets\icon.ico",
    "--version-file", "version_info.txt",
    "--add-data", "assets\icon.ico;assets"
) + $extra + @("gui.py")

$oldPreference = $ErrorActionPreference
$ErrorActionPreference = "Continue"
& $python @argsList 2>&1 | ForEach-Object { Write-Host $_ }
$code = $LASTEXITCODE
$ErrorActionPreference = $oldPreference
if ($code -ne 0) { throw "PyInstaller failed." }
Write-Host "Done: $(Join-Path $PSScriptRoot 'dist\ExponentialIdleSolver.exe')"
