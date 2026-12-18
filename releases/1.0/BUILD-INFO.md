# KeyflawX 1.0 — Scripts toolbar update

- Input: confirmed working `KeyflawX-1.0-gray-screen-root-fixed.apk`
- Input SHA-256: `a82bc0df3eb493d1598e8746c41d1c861bff221f46511fdc472cb3e5c951add5`
- Output: `KeyflawX-1.0-scripts-toolbar-fixed.apk`
- Output SHA-256: `1d6b8695cd67896ab38c332a56dc7e607dfbb077a51678b4bb7229aab3cd0609`
- Output size: 128,825,989 bytes
- Package: `com.eureka.keyflawy`
- Version name/code: `1.0` / `8`
- Launcher activity: `com.angkin.keyflow.MainActivity`
- Signing certificate SHA-256: `777b37eba0f32ea08f193ecd74c0f7b2a5b761ebb742549f43608fdcc85feb90`
- APK signature schemes: v2 + v3

## Feature restored

The prior working build's `PickWhipManager.renderScriptsTopBarButton(LA9wpCYS;)` method was a one-instruction return stub, hiding Scripts from the editor's top bar.

The patch adds a real Compose item using the original methods `LKfScriptEditorBridge.getScriptsIcon()`, `LKfScriptEditorBridge.getScriptsClickAction()` and `PickWhipManager.OoSFfuaRsz(...)`. Both original top-bar callsites remain and now render the Scripts entry. The existing callback invokes `KfScriptUi.showEditorPickerDialog()`, which retains its existing Scripts/dock flow.

Frame-step, Roto Brush and Time Remapping were already in the working versionCode 7 APK and were preserved, not newly implemented here.

## Preserved startup

- Package ID and signing certificate unchanged from working versionCode 7.
- Launcher remains `com.angkin.keyflow.MainActivity`.
- Original Compose root is still initialized and installed before `setContentView()`.
- Only `classes2.dex` and `AndroidManifest.xml` changed in the unsigned APK; APK re-signing adds v2/v3 blocks.
- Version code increased from 7 to 8 to permit install-over update without clearing user data.

## Checks on final signed APK

- APK v2 and v3 signatures independently verified; embedded certificate matches the working build.
- APK content digest recomputed and matches the signed digest.
- Manifest package/version/SDK/launcher and `resources.arsc` package identity checked.
- Scripts method code, method IDs, callback getter, picker/dock methods and both top-bar invoke sites checked.
- Compose root proof passed; all DEX code offsets/map references were range-checked.
- Both DEX SHA-1 / Adler checksums and ZIP CRC pass.
- 135 stored ZIP entries are 4-byte aligned; 16 native libraries are 16-KiB aligned.

The user verified versionCode 7 launches successfully. Version 8's new Scripts UI has not yet been tested on the physical phone.

## Remote rebuild limitation

The GitHub Actions workflow includes both the launcher-root and Scripts patches. A clean rebuild still needs the exact Release source asset `keyflawx-1.7.2-universal.apk` with SHA-256 `3ee02a7e81a92b9cc895d2c65d08414bce2d1423d0b2f795c926084acd9cf59a`. The asset is not currently present in Releases.
