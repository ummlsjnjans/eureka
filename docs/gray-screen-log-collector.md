# KeyflawX gray-screen log collector

This collects diagnostics from the installed com.eureka.keyflawx test build. It does not modify the APK.

## Steps

1. Download collect_gray_screen_logs.bat and collect_gray_screen_logs.ps1 into the same folder.
2. On the phone, enable Developer options and USB debugging.
3. Connect the phone to the Windows PC with a USB data cable, unlock it, and accept the Allow USB debugging? prompt.
4. Double-click collect_gray_screen_logs.bat.
5. The script downloads Google's official ADB platform-tools if they are not already beside the script. It launches KeyflawX and starts capturing the app process logs.
6. Leave the gray screen visible for 20–30 seconds. Return to the PC and press Enter.
7. The script creates a KeyflawX-Diagnostics ZIP file and opens its folder.
8. Attach that ZIP in the ChatGPT conversation.

If Windows says no phone is authorized, check the phone screen for the USB debugging authorization prompt. Choose Allow and run the BAT file again.

The ZIP includes the app process log, Android crash buffer, and the activity/window state for KeyflawX. It does not intentionally collect photos, documents, or other app files. Logs can still contain personal details, so review them before sending and redact anything private.

If the app package has changed, run the PowerShell script with the PackageName parameter from PowerShell.
