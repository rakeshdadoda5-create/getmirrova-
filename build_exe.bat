@echo off
setlocal
cd /d "%~dp0"
title Getmirrova - build Windows app

echo ============================================
echo   Getmirrova - make a ready Windows app
echo   Needs: Python 3.10+ and internet
echo ============================================
echo.

if not exist app.py (
  echo ERROR: app.py not found. Put this file in the same folder as app.py
  goto :err
)

echo [1/4] Installing PyInstaller...
python -m pip install --upgrade pyinstaller || goto :err

echo.
echo [2/4] Building Getmirrova.exe...
if exist getmirrova.ico (
  python -m PyInstaller --onefile --noconsole --name Getmirrova --icon getmirrova.ico --add-data "getmirrova.ico;." app.py || goto :err
) else (
  echo NOTE: getmirrova.ico not found - building without an icon.
  python -m PyInstaller --onefile --noconsole --name Getmirrova app.py || goto :err
)

echo.
echo [3/4] Downloading core files (scrcpy + adb)...
powershell -NoProfile -ExecutionPolicy Bypass -Command "$ErrorActionPreference='Stop'; $r=Invoke-RestMethod 'https://api.github.com/repos/Genymobile/scrcpy/releases/latest' -Headers @{'User-Agent'='getmirrova'}; $a=$r.assets | Where-Object { $_.name -like 'scrcpy-win64-*.zip' } | Select-Object -First 1; if(-not $a){ throw 'scrcpy win64 zip not found' }; Invoke-WebRequest $a.browser_download_url -OutFile scrcpy_core.zip" || goto :err

echo.
echo [4/4] Packing everything together...
powershell -NoProfile -ExecutionPolicy Bypass -Command "$ErrorActionPreference='Stop'; Remove-Item scrcpy_tmp,dist\Getmirrova -Recurse -Force -ErrorAction SilentlyContinue; Expand-Archive scrcpy_core.zip scrcpy_tmp -Force; $d=Get-ChildItem scrcpy_tmp -Directory | Select-Object -First 1; if($d){ $src=$d.FullName } else { $src='scrcpy_tmp' }; New-Item -ItemType Directory dist\Getmirrova\core -Force | Out-Null; Copy-Item ($src+'\*') dist\Getmirrova\core -Recurse -Force; Move-Item dist\Getmirrova.exe dist\Getmirrova\Getmirrova.exe -Force; if(Test-Path LICENSE){ Copy-Item LICENSE dist\Getmirrova\LICENSE -Force }; Compress-Archive dist\Getmirrova\* dist\Getmirrova-Windows.zip -Force" || goto :err

del scrcpy_core.zip >nul 2>&1
rmdir /s /q scrcpy_tmp >nul 2>&1

echo.
echo ============================================
echo   DONE!
echo   App folder : dist\Getmirrova\Getmirrova.exe
echo   Share this : dist\Getmirrova-Windows.zip
echo ============================================
pause
exit /b 0

:err
echo.
echo Something went wrong. Check the message above.
pause
exit /b 1