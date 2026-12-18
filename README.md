# Eureka — KeyflawX 1.0 modification workspace

## Latest candidate: Scripts toolbar restored

- APK: `KeyflawX-1.0-scripts-toolbar-fixed.apk`
- Package: `com.eureka.keyflawy`
- Display version: `1.0` (versionCode `8`)
- Minimum SDK: `26`; target SDK: `31`
- APK SHA-256: `1d6b8695cd67896ab38c332a56dc7e607dfbb077a51678b4bb7229aab3cd0609`
- Signing certificate SHA-256: `777b37eba0f32ea08f193ecd74c0f7b2a5b761ebb742549f43608fdcc85feb90`
- APK signature schemes: v2 + v3

### What changed

The previous working version had a disabled stub for `PickWhipManager.renderScriptsTopBarButton()`. The Scripts icon/action helpers, picker and dock overlay were already in the app, but the button renderer contained only `return-void`.

Version 8 restores that existing renderer as a real Compose top-bar item. It reuses:
- `LKfScriptEditorBridge.getScriptsIcon()` for the original Scripts icon.
- `LKfScriptEditorBridge.getScriptsClickAction()` for the original click callback.
- `PickWhipManager.OoSFfuaRsz()` for the editor's existing top-bar item layout.
- The callback opens the existing `KfScriptUi.showEditorPickerDialog()`; the picker/dock implementation remains in the APK.

Both original top-bar branches call the restored method. No replacement Scripts panel was invented. The working launcher, Compose root and package ID are unchanged.

Frame-step scrubbing, Roto Brush and Time Remapping code were already included in the working APK and remain present. This update does not claim to have newly implemented those features.

### Installation

Install over the working versionCode 7 build. Package ID and signing certificate are unchanged; versionCode is increased to 8. Do not uninstall the modified app or clear its data. The original `com.alluka.keyflawx` installation is separate and untouched.

### Verification

Static checks passed on the final signed APK:
- Scripts method body uses the original icon, click callback and top-bar renderer.
- Both original editor top-bar callsites invoke the restored Scripts renderer.
- The click callback routes to the existing Scripts picker; picker and dock overlay methods remain available.
- Launcher still points to `com.angkin.keyflow.MainActivity`; non-null Compose root is initialized before `setContentView()`.
- Manifest, resource-table package, DEX checksums, code offsets, and DEX map references checked.
- APK v2/v3 signatures and content digest independently verified.
- ZIP CRC passed; all 135 stored entries are 4-byte aligned and all 16 native libraries are 16-KiB aligned.

The user confirmed the previous versionCode 7 build launches. Version 8 has not yet been physically tested after adding the Scripts item.

## Previous gray-screen fix

The confirmed working versionCode 7 build changed the launcher from `com.alluka.keyflawx.MainActivity`, which supplied a null Compose-content object, to the original editor activity `com.angkin.keyflow.MainActivity`. That activity loads the initialized static Compose root from `Luz.whjgU` and calls `ComposeView.setContent()` before displaying the view. Version 8 preserves this launcher unchanged.

## GitHub Actions build

Workflow: `.github/workflows/build-keyflawx-1.0.yml`. The workflow now includes the Scripts toolbar patch and regression test. The patcher/test sources are stored as gzip-compressed files under `tools/` and unpacked during the build.

A clean remote rebuild still requires the exact source asset `keyflawx-1.7.2-universal.apk` with SHA-256 `3ee02a7e81a92b9cc895d2c65d08414bce2d1423d0b2f795c926084acd9cf59a`; that asset is not currently present in Releases. Install-over builds also require the persistent signing secrets `KEYSTORE_BASE64`, `KEYSTORE_PASSWORD`, `KEY_ALIAS`, and `KEY_PASSWORD`. Do not commit signing material.

## Regression tests

- `tools/test_keyflawx_launcher_root.py`: validates that the launcher resolves to the real editor Compose root (accepts the expected version code as an argument).
- `tools/test_keyflawx_scripts_toolbar.py.gz`: checks the restored Scripts renderer, icon, callback, picker/dock chain and both top-bar callsites.
- `tools/test_keyflawx_compose_content.py`: validates the JNI Compose startup path before switching launcher activities.
- `tools/test_keyflawx_native_launch.py`: validates the arm64 native launch continuation and signer pins.
- `tools/test_apk_alignment.py`: checks stored-entry and native-library alignment.

These are static checks, not a substitute for testing on the target phone.
