# Eureka — KeyflawX 1.0 modification workspace

## Latest candidate: gray-screen root UI repair

- APK: `KeyflawX-1.0-gray-screen-root-fixed.apk`
- Application ID: `com.eureka.keyflawy`
- Display version: `1.0` (versionCode `7`)
- Minimum SDK: `26`; target SDK: `31`
- APK SHA-256: `a82bc0df3eb493d1598e8746c41d1c861bff221f46511fdc472cb3e5c951add5`
- Signing certificate SHA-256: `777b37eba0f32ea08f193ecd74c0f7b2a5b761ebb742549f43608fdcc85feb90`
- Signature schemes: APK v2 + v3

### Actual gray-screen cause

The manifest was launching `com.alluka.keyflawx.MainActivity`. That activity created a `ComposeView` but passed a null Compose-content argument into its native `CreditsBridge.launch()` setup. The native function returns when that argument is null, so `ComposeView.setContent()` is never called and the app displays an empty/gray view.

The APK also contains the original editor activity, `com.angkin.keyflow.MainActivity`. Its `onCreate()` loads the initialized static Compose root (`Luz.whjgU`), which implements the app's `LHZG6iE9` Compose-content interface. It calls `ComposeView.setContent()` for both the existing-view and newly-created-view paths before calling `Activity.setContentView()`.

The launcher now points to `com.angkin.keyflow.MainActivity`. The modified application ID remains `com.eureka.keyflawy`; the resource table, DEX payloads and native libraries are retained. This routes startup through the app's real editor UI rather than the empty wrapper.

### Install behaviour

This candidate uses the same package ID and signing certificate as the previously installed Android-12 candidate, with versionCode increased from 6 to 7. It is intended to install as an update without uninstalling that modified app. The original `com.alluka.keyflawx` installation is not changed.

### Verification status

Checked on the final signed APK:

- Manifest launcher is `com.angkin.keyflow.MainActivity`; package/version/SDK values are correct.
- The launcher class and `onCreate()` method exist in primary DEX.
- The Compose root field is loaded; its class implements `LHZG6iE9`.
- Two `ComposeView.setContent()` calls precede `Activity.setContentView()`.
- APK v2 and v3 signatures were independently verified with OpenSSL; the content digest was recomputed.
- ZIP CRC, resource-table package, DEX SHA-1/Adler checksums, native signer pins, 4-byte stored-entry alignment and 16-KiB native-library alignment pass.

These are static checks. The APK has not yet been launched on the user's physical phone, so runtime success is not claimed.

## GitHub Actions build

The workflow is `.github/workflows/build-keyflawx-1.0.yml`. It now includes the launcher-root patch and regression test. A remote build still requires the exact source APK Release asset named `keyflawx-1.7.2-universal.apk` with the pinned SHA-256 `3ee02a7e81a92b9cc895d2c65d08414bce2d1423d0b2f795c926084acd9cf59a`. That asset is not currently present in Releases, so the full workflow cannot yet reproduce this candidate from a clean GitHub runner.

For install-over updates from CI, configure the four repository signing secrets: `KEYSTORE_BASE64`, `KEYSTORE_PASSWORD`, `KEY_ALIAS`, and `KEY_PASSWORD`. A one-run temporary CI key is not compatible with an already-installed build signed by a different key. Never commit keystores or passwords.

## Retained application work

The modification retains the original closed-source editor payload and its existing scripts, frame-step scrubbing, image Rotobrush and time-remapping implementation. Telegram/account verification UI removal and the earlier timed Credits suppression are in the patch chain. This project patches an existing APK; it is not a source rebuild of the editor.

## Regression tests

- `tools/test_keyflawx_172.py`: checks the pre-merge 1.7.2 patch and identity pins.
- `tools/test_keyflawx_merged_dex.py`: checks the merged secondary DEX.
- `tools/test_keyflawx_compose_content.py`: checks the legacy JNI Compose setup before switching launchers.
- `tools/test_keyflawx_native_launch.py`: checks the AArch64 native launch path and signer pins.
- `tools/test_keyflawx_launcher_root.py`: checks that the manifest launches the editor activity that installs a non-null Compose root.
- `tools/test_apk_alignment.py`: checks stored-entry and native-library alignment.

Static packaging tests do not replace installation and launch testing on the target phone.
