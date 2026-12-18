# Eureka — KeyflawX 1.0 modification workspace

## Latest candidate: empty Tools toolbar section

- APK: `KeyflawX-1.0-tools-toolbar-fixed.apk`
- Package: `com.eureka.keyflawy`
- Display version: `1.0` (versionCode `8`)
- Minimum SDK: `26`; target SDK: `31`
- APK SHA-256: `3b273ac2d1a36e1b7e2c13df992c29503f45629deeb34bb57300e0696bfd10fb`
- Signing certificate SHA-256: `777b37eba0f32ea08f193ecd74c0f7b2a5b761ebb742549f43608fdcc85feb90`
- APK signature schemes: v2 + v3

### What changed

Version 8 adds an **empty Tools entry to the editor's existing top toolbar**. It is not a left/right side panel and does not replace or move the app's existing Scripts panels.

The entry uses the app's generic Layer3D cube icon and the label **Tools**. Tapping it only displays **Coming Soon**. No tool features or individual tools have been added; the user will specify those separately.

The implementation reuses the existing toolbar slot renderer and the existing toolbar item Compose renderer. A placeholder callback displays the toast without opening the Scripts picker. The original side Scripts panel code remains unchanged.

### Installation

Install over the working versionCode 7 build. Package ID and signing certificate are unchanged; versionCode is increased to 8. Do not uninstall the modified app or clear its data. The original `com.alluka.keyflawx` installation is separate and untouched.

### Verification

Static checks passed on the final signed APK:
- The label is Tools, with the generic Layer3D cube icon.
- Both existing editor top-bar branches invoke the Tools entry.
- The click action displays Coming Soon; it does not launch a tool or the Scripts picker.
- Only two method bodies changed: the toolbar entry renderer and its placeholder click callback.
- All other 49,709 method bodies matched version 7; the left/right Scripts panel implementation remains unchanged.
- Launcher remains `com.angkin.keyflow.MainActivity`; the initialized Compose root is installed before `setContentView()`.
- Manifest, resource-table package identity, DEX checksums and offsets were checked.
- APK v2/v3 signatures and content digest independently verified.
- ZIP CRC passed; all 135 stored entries are 4-byte aligned and all 16 native libraries are 16-KiB aligned.

The user confirmed versionCode 7 launches. Version 8's new toolbar entry has not yet been physically tested on the target phone; static checks are not a substitute for that test.

## Confirmed gray-screen fix

VersionCode 7 changed the launcher from `com.alluka.keyflawx.MainActivity`, which supplied a null Compose-content object, to the original editor activity `com.angkin.keyflow.MainActivity`. That activity loads the initialized static Compose root and calls `ComposeView.setContent()` before displaying the view. Version 8 preserves this startup path unchanged.

## GitHub Actions build

Workflow: `.github/workflows/build-keyflawx-1.0.yml`. It now applies the empty Tools toolbar patch and runs its regression test. The patcher and test source files are stored as gzip-compressed Base64 text under `tools/` and unpacked during the workflow.

A clean remote rebuild still requires the exact source asset `keyflawx-1.7.2-universal.apk` with SHA-256 `3ee02a7e81a92b9cc895d2c65d08414bce2d1423d0b2f795c926084acd9cf59a`; that asset is not currently present in Releases. Install-over builds also require the persistent signing secrets `KEYSTORE_BASE64`, `KEYSTORE_PASSWORD`, `KEY_ALIAS`, and `KEY_PASSWORD`. Do not commit signing material.

## Regression tests

- `tools/test_keyflawx_launcher_root.py`: validates that the launcher resolves to the real editor Compose root (accepts the expected version code as an argument).
- `tools/test_keyflawx_tools_toolbar.py.gz.b64`: checks the Tools toolbar entry, placeholder callback and both top-bar callsites; with `--baseline`, it also verifies unchanged method bodies.
- `tools/test_keyflawx_compose_content.py`: validates the JNI Compose startup path before switching launcher activities.
- `tools/test_keyflawx_native_launch.py`: validates the arm64 native launch continuation and signer pins.
- `tools/test_apk_alignment.py`: checks stored-entry and native-library alignment.

These are static checks, not a substitute for testing on the target phone.
