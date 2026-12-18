@echo off
setlocal
cd /d "%~dp0\.."
set "APK=KeyflawX-1.0-package-identity-fixed.apk"
set "OUT=%~dp0KeyflawX-install-diagnostic.txt"
if not exist "%APK%" (
  echo Put %APK% in the repository root.
  pause
  exit /b 1
)
where adb >nul 2>&1
if errorlevel 1 (
  echo Android Platform Tools adb.exe are not on PATH.
  echo Install Google's Android SDK Platform-Tools, then run this file again.
  pause
  exit /b 1
)
(
  echo ==== APK local file ====
  for %%I in ("%APK%") do echo Size: %%~zI bytes
  certutil -hashfile "%APK%" SHA256
  echo ==== Connected Android devices ====
  adb devices
) > "%OUT%" 2>&1
findstr /R /C:"^[A-Za-z0-9][A-Za-z0-9._:-]*[ ]device$" "%OUT%" >nul
if errorlevel 1 (
  echo No authorized device detected. Enable USB debugging, connect USB and accept the RSA prompt.
  echo Device list saved to %OUT%
  pause
  exit /b 1
)
(
  echo ==== APK install result ====
  adb install -r "%APK%"
  echo ==== Recent Package Manager log ====
  adb logcat -d -b all -t 3000 -v time
) >> "%OUT%" 2>&1
echo.
echo Diagnostic complete. Open:
echo %OUT%
echo.
type "%OUT%"
pause
