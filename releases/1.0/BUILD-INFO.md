# KeyflawX 1.0 — gray-screen root UI repair

- Input candidate: `KeyflawX-1.0-Android12-install-fixed.apk`
- Input SHA-256: `bafc6e21f1ef954c1edd7be89d111c96f14d8f80729e12db6e37b171bbb95b805`
- Output: `KeyflawX-1.0-gray-screen-root-fixed.apk`
- Output SHA-256: `a82bc0df3eb493d1598e8746c41d1c861bff221f46511fdc472cb3e5c951add5`
- Output size: 128,826,043 bytes
- Application ID: `com.eureka.keyflawy`
- Version name/code: `1.0` / `7`
- Launcher activity: `com.angkin.keyflow.MainActivity`
- Signing certificate SHA-256: `777b37eba0f32ea08f193ecd74c0f7b2a5b761ebb742549f43608fdcc85feb90`
- APK signature schemes: v2 and v3

## Root cause

The previous manifest launched `com.alluka.keyflawx.MainActivity`. Its ComposeView setup passed null as the native Compose content object, causing the native launch helper to return without calling `ComposeView.setContent()`.

The APK contains the original editor activity `com.angkin.keyflow.MainActivity`, which loads the initialized static Compose root from `Luz.whjgU` and calls `setContent()` before adding the view to the activity. The output manifest now launches this original editor activity. The application ID and signing certificate are unchanged; versionCode is increased to 7.

## Checks

- Manifest package/version/launcher/SDK values checked.
- Resource-table package identity remains `com.eureka.keyflawy`.
- Compose root class implements `LHZG6iE9`; both ComposeView code paths call `setContent()` before `setContentView()`.
- APK v2 and v3 signatures verified independently with OpenSSL; content digest recomputed.
- ZIP CRC, DEX checksums, native signer pins, 4-byte stored-entry alignment and 16-KiB native-library alignment passed.

Physical-device launch remains unverified. This build has not yet been tested on the user's phone.

## Rebuild limitation

The GitHub Actions workflow includes this launcher fix, but a clean remote rebuild still requires the exact `keyflawx-1.7.2-universal.apk` source Release asset at its pinned SHA-256. That asset is not currently present in the repository's Releases.
