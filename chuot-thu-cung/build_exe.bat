@echo off
chcp 65001 >nul
title Dong goi Chuot Thu Cung (.exe)

echo ==================================================
echo   DONG GOI PHAN MEM CHUOT THU CUNG THANH FILE .EXE
echo ==================================================
echo.

cd /d "%~dp0"

where python >nul 2>&1
if errorlevel 1 (
    echo [LOI] Khong tim thay Python trong PATH.
    echo Vui long cai dat Python 3.10 tro len va tich chon "Add Python to PATH".
    pause
    exit /b 1
)

echo [1/3] Kiem tra PyInstaller...
python -m pip show pyinstaller >nul 2>&1
if errorlevel 1 (
    echo Chua co PyInstaller. Dang tien hanh cai dat...
    python -m pip install --upgrade pyinstaller
    if errorlevel 1 (
        echo [LOI] Khong the cai dat PyInstaller. Vui long kiem tra ket noi mang.
        pause
        exit /b 1
    )
)

echo [2/3] Dang dong goi ChuotThuCung.exe...
python -m PyInstaller --noconfirm --onefile --windowed --name ChuotThuCung --icon assets\app_icon.ico --add-data "assets;assets" --clean main.py
if errorlevel 1 (
    echo [LOI] Dong goi that bai.
    pause
    exit /b 1
)

echo [3/3] Hoan tat!
echo File thuc thi da duoc tao tai: %~dp0dist\ChuotThuCung.exe
echo.
pause
