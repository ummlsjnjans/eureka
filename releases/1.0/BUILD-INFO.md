# KeyflawX 1.0 — empty Tools toolbar section

- Input: confirmed working `KeyflawX-1.0-gray-screen-root-fixed.apk`
- Input SHA-256: `a82bc0df3eb493d1598e8746c41d1c861bff221f46511fdc472cb3e5c951add5`
- Output: `KeyflawX-1.0-tools-toolbar-fixed.apk`
- Output SHA-256: `3b273ac2d1a36e1b7e2c13df992c29503f45629deeb34bb57300e0696bfd10fb`
- Output size: 128,825,937 bytes
- Package: `com.eureka.keyflawy`
- Version name/code: `1.0` / `8`
- Launcher activity: `com.angkin.keyflow.MainActivity`
- Signing certificate SHA-256: `777b37eba0f32ea08f193ecd74c0f7b2a5b761ebb742549f43608fdcc85feb90`
- APK signature schemes: v2 + v3

## Feature added

Version 8 adds an empty **Tools** entry in the editor's top toolbar. It uses the generic Layer3D cube icon. Tapping shows a **Coming Soon** toast and does not invoke any individual tool or the Scripts picker.

The existing left/right Scripts panels are separate UI and their code was not changed. The Scripts toolbar item from the earlier mistaken candidate is not part of this Tools build.

## Preserved startup and identity

- Package ID and signing certificate unchanged from working versionCode 7.
- Launcher remains `com.angkin.keyflow.MainActivity`.
- Original Compose root remains initialized and installed before `setContentView()`.
- Only `classes2.dex` and `AndroidManifest.xml` changed in the unsigned APK; APK re-signing adds v2/v3 blocks.
- Version code increased from 7 to 8 to permit install-over update without clearing user data.

## Checks on final signed APK

- APK v2 and v3 signatures independently verified; embedded certificate matches the working build.
- APK content digest recomputed and matches the signed digest.
- Manifest package/version/SDK/launcher and `resources.arsc` package identity checked.
- Tools method code, method IDs, placeholder click callback and both top-bar invoke sites checked.
- Static DEX comparison found only the two intended method bodies changed; all other 49,709 method bodies are unchanged from version 7.
- Compose root proof passed; all DEX code offsets/map references range-checked.
- Both DEX SHA-1 / Adler checksums and ZIP CRC pass.
- 135 stored ZIP entries are 4-byte aligned; 16 native libraries are 16-KiB aligned.

The user verified versionCode 7 launches successfully. Version 8's new Tools entry has not yet been tested on the physical phone.

## Remote rebuild limitation

The GitHub Actions workflow now includes the Tools toolbar patch and test. A clean rebuild still needs the exact Release source asset `keyflawx-1.7.2-universal.apk` with SHA-256 `3ee02a7e81a92b9cc895d2c65d08414bce2d1423d0b2f795c926084acd9cf59a`. The asset is not currently present in Releases.
