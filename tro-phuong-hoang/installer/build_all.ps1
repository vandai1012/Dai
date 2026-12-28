$ErrorActionPreference = "Stop"

$ProjectRoot = Split-Path -Parent $PSScriptRoot
Push-Location $ProjectRoot
try {
    Write-Host "==> Cleaning previous build outputs..."
    foreach ($dir in @("build\pyinstaller", "build\pyinstaller_onefile", "dist", "release")) {
        if (Test-Path $dir) {
            Remove-Item -Recurse -Force $dir
        }
    }
    New-Item -ItemType Directory -Force -Path "release" | Out-Null

    Write-Host "==> Running unit tests..."
    python -B -m unittest discover -s tests -v
    if ($LASTEXITCODE -ne 0) { throw "Unit tests failed." }

    Write-Host "==> Building PyInstaller onedir bundle..."
    $env:BUILD_ONEFILE = "0"
    python -m PyInstaller --noconfirm --clean --workpath "build\pyinstaller" --distpath "dist" "installer\TroPhuongHoang.spec"
    if ($LASTEXITCODE -ne 0) { throw "PyInstaller onedir build failed." }

    $onedirExe = "dist\TroPhuongHoang\TroPhuongHoang.exe"
    if (-not (Test-Path $onedirExe)) { throw "Missing $onedirExe" }

    Write-Host "==> Locating Inno Setup compiler (ISCC.exe)..."
    $isccCmd = Get-Command iscc.exe -ErrorAction SilentlyContinue
    if ($isccCmd) {
        $iscc = $isccCmd.Source
    } elseif (Test-Path "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe") {
        $iscc = "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe"
    } elseif (Test-Path "${env:LOCALAPPDATA}\Programs\Inno Setup 6\ISCC.exe") {
        $iscc = "${env:LOCALAPPDATA}\Programs\Inno Setup 6\ISCC.exe"
    } elseif (Get-Command choco.exe -ErrorAction SilentlyContinue) {
        Write-Host "==> Installing Inno Setup via Chocolatey..."
        choco install innosetup -y --no-progress
        if ($LASTEXITCODE -ne 0) { throw "Failed to install Inno Setup." }
        $iscc = "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe"
        if (-not (Test-Path $iscc)) { throw "ISCC.exe still not found after Chocolatey install." }
    } else {
        throw "ISCC.exe (Inno Setup 6) not found. Please install Inno Setup 6."
    }

    Write-Host "==> Building Inno Setup installer with $iscc..."
    & $iscc "installer\installer.iss"
    if ($LASTEXITCODE -ne 0) { throw "Inno Setup build failed." }

    Write-Host "==> Building standalone portable onefile executable..."
    $env:BUILD_ONEFILE = "1"
    python -m PyInstaller --noconfirm --clean --workpath "build\pyinstaller_onefile" --distpath "release" "installer\TroPhuongHoang.spec"
    if ($LASTEXITCODE -ne 0) { throw "PyInstaller onefile build failed." }

    $installerExe = "release\Cai_Dat_Tro_Phuong_Hoang.exe"
    $portableExe = "release\TroPhuongHoang.exe"
    if (-not (Test-Path $installerExe)) { throw "Missing $installerExe" }
    if (-not (Test-Path $portableExe)) { throw "Missing $portableExe" }

    Write-Host "==> Build completed successfully:"
    Get-Item $installerExe, $portableExe | Format-Table Name, @{Label="Size (MB)"; Expression={[math]::Round($_.Length / 1MB, 2)}}, LastWriteTime -AutoSize
}
finally {
    Pop-Location
}
