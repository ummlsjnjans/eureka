[CmdletBinding()]
param([string]$PackageName = "com.eureka.keyflawx")

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$Stamp = Get-Date -Format "yyyyMMdd-HHmmss"
$OutDir = Join-Path $Root "KeyflawX-Diagnostics-$Stamp"
New-Item -ItemType Directory -Path $OutDir -Force | Out-Null

function Run-Adb([string[]]$AdbArguments, [string]$OutputFile) {
    $result = & $script:AdbPath @AdbArguments 2>&1
    $result | Out-File -FilePath $OutputFile -Encoding utf8
    return $LASTEXITCODE
}

try {
    $script:AdbPath = Join-Path $Root "platform-tools\adb.exe"
    if (-not (Test-Path $script:AdbPath)) {
        Write-Host "Downloading Google's official Android Platform Tools (ADB)..."
        $zip = Join-Path $env:TEMP "platform-tools-latest-windows.zip"
        $toolsRoot = Join-Path $Root "platform-tools-download"
        Invoke-WebRequest -Uri "https://dl.google.com/android/repository/platform-tools-latest-windows.zip" -OutFile $zip
        if (Test-Path $toolsRoot) { Remove-Item $toolsRoot -Recurse -Force }
        Expand-Archive -Path $zip -DestinationPath $toolsRoot -Force
        $script:AdbPath = Join-Path $toolsRoot "platform-tools\adb.exe"
    }
    if (-not (Test-Path $script:AdbPath)) { throw "ADB download did not contain adb.exe." }

    Write-Host "Starting ADB..."
    & $script:AdbPath start-server | Out-Null
    $deviceLines = & $script:AdbPath devices
    $deviceLines | Out-File (Join-Path $OutDir "adb-devices.txt") -Encoding utf8
    $connected = @($deviceLines | Select-String '^\S+\s+device$')
    if ($connected.Count -eq 0) {
        throw "No authorized phone found. Enable USB debugging, connect the phone, unlock it, accept the USB debugging prompt, then run this file again."
    }
    if ($connected.Count -gt 1) { throw "More than one Android device is connected. Disconnect the others and run this file again." }
    $serial = ($connected[0].Line -split '\s+')[0]

    Write-Host "Connected device: $serial"
    Write-Host "Clearing old logcat entries, then launching $PackageName..."
    & $script:AdbPath -s $serial logcat -c
    & $script:AdbPath -s $serial shell am force-stop $PackageName 2>$null | Out-Null
    $launchOutput = & $script:AdbPath -s $serial shell monkey -p $PackageName -c android.intent.category.LAUNCHER 1 2>&1
    $launchOutput | Out-File (Join-Path $OutDir "launch-command.txt") -Encoding utf8

    Start-Sleep -Seconds 2
    $pidText = (& $script:AdbPath -s $serial shell pidof -s $PackageName 2>$null | Out-String).Trim()
    $pidText | Out-File (Join-Path $OutDir "app-pid.txt") -Encoding utf8

    $liveLog = Join-Path $OutDir "app-process-live.log"
    $logcatProcess = $null
    if ($pidText -match '^\d+$') {
        Write-Host "App process PID: $pidText. Capturing its logs now."
        $logcatProcess = Start-Process -FilePath $script:AdbPath -ArgumentList @("-s", $serial, "logcat", "--pid=$pidText", "-v", "threadtime") -PassThru -WindowStyle Hidden -RedirectStandardOutput $liveLog
    } else {
        Write-Host "App process not running after launch. Crash-buffer logs will still be collected."
        "No live app PID found after launch." | Out-File $liveLog -Encoding utf8
    }

    Write-Host ""
    Write-Host "Look at your phone. Leave the gray screen visible (or let the app close)." -ForegroundColor Yellow
    Write-Host "After 20-30 seconds, return here and press ENTER."
    [void](Read-Host)

    if ($logcatProcess -and -not $logcatProcess.HasExited) {
        Stop-Process -Id $logcatProcess.Id -Force
        Start-Sleep -Milliseconds 500
    }

    Write-Host "Collecting Android crash buffer..."
    Run-Adb @("-s", $serial, "logcat", "-b", "crash", "-d", "-v", "threadtime") (Join-Path $OutDir "android-crash-buffer.log") | Out-Null
    Run-Adb @("-s", $serial, "logcat", "-d", "-v", "threadtime", "-s", "AndroidRuntime:E", "ActivityTaskManager:W", "WindowManager:W", "SurfaceFlinger:W", "OpenGLRenderer:E", "libc:F", "DEBUG:E") (Join-Path $OutDir "android-system-errors.log") | Out-Null

    Write-Host "Collecting app and device state..."
    Run-Adb @("-s", $serial, "shell", "dumpsys", "package", $PackageName) (Join-Path $OutDir "package-state.txt") | Out-Null
    Run-Adb @("-s", $serial, "shell", "getprop") (Join-Path $OutDir "device-properties.txt") | Out-Null

    $activities = & $script:AdbPath -s $serial shell dumpsys activity activities 2>&1
    $activities | Select-String -Pattern $PackageName -Context 8,20 | Out-File (Join-Path $OutDir "activity-state.txt") -Encoding utf8
    $windows = & $script:AdbPath -s $serial shell dumpsys window windows 2>&1
    $windows | Select-String -Pattern $PackageName -Context 8,20 | Out-File (Join-Path $OutDir "window-state.txt") -Encoding utf8

    @"
KeyflawX startup diagnostic
Package: $PackageName
Device serial: $serial
Collection time: $(Get-Date -Format o)
App PID after launch: $pidText

Files:
- app-process-live.log: logcat entries from the app PID while the gray screen was visible.
- android-crash-buffer.log: Android crash/exception buffer.
- activity-state.txt: Activity Manager entries matching the app.
- window-state.txt: Window Manager entries matching the app.
- package-state.txt: installed package/version information.
- device-properties.txt: Android build/device properties.
"@ | Out-File (Join-Path $OutDir "README.txt") -Encoding utf8

    $zipPath = "$OutDir.zip"
    Compress-Archive -Path (Join-Path $OutDir "*") -DestinationPath $zipPath -Force
    Write-Host ""
    Write-Host "DONE. Send this ZIP back in ChatGPT:" -ForegroundColor Green
    Write-Host $zipPath -ForegroundColor Green
    Write-Host "Review the logs first and remove anything private before sharing." -ForegroundColor Yellow
    Start-Process explorer.exe -ArgumentList $OutDir
}
catch {
    Write-Host ""
    Write-Host "DIAGNOSTIC COLLECTION FAILED: $($_.Exception.Message)" -ForegroundColor Red
    Write-Host "Check USB debugging and run this again." -ForegroundColor Yellow
    Read-Host "Press ENTER to close"
    exit 1
}
