# KeyflawX 1.0 — empty Tools toolbar, DEX alignment repair

- Input: confirmed working `KeyflawX-1.0-gray-screen-root-fixed.apk`
- Input SHA-256: `a82bc0df3eb493d1598e8746c41d1c861bff221f46511fdc472cb3e5c951add5`
- Output: `KeyflawX-1.0-tools-toolbar-fixed.apk`
- Output SHA-256: `5ab9e0fbad2ee812de3db43e29c067215b87cf56930d57ae21892afaad28741a`
- Output size: 128,825,939 bytes
- Package: `com.eureka.keyflawy`
- Version name/code: `1.0` / `9`
- Launcher activity: `com.angkin.keyflow.MainActivity`
- Signing certificate SHA-256: `777b37eba0f32ea08f193ecd74c0f7b2a5b761ebb742549f43608fdcc85feb90`
- APK signature schemes: v2 + v3

## Feature

Version 9 retains an empty **Tools** entry in the editor's top toolbar. It uses the generic Layer3D cube icon. Tapping shows a **Coming Soon** toast and does not invoke any individual tool or the Scripts picker. Both existing left/right Scripts panels remain separate and unchanged.

## Crash correction

Version 8's code-item insertion shifted later DEX data sections by 106 bytes (2 modulo 4), breaking alignment of later sections such as type lists and annotation sets. The final APK still contained `LF2hTx;` in `classes2.dex`, but Android reported it could not resolve the class during Mobile Ads provider startup.

Version 9 adds 2 bytes before the new 4-byte-aligned code item and leaves the code item at its natural 102-byte length. Total insertion is 104 bytes, preserving the alignment of all later 4-byte-aligned sections. The patcher asserts that the total delta must be divisible by four.

## Preserved startup and identity

- Package ID and signing certificate unchanged from working versionCode 7 and erroring versionCode 8.
- Launcher remains `com.angkin.keyflow.MainActivity`.
- Original Compose root remains initialized and installed before `setContentView()`.
- Only `classes2.dex` and `AndroidManifest.xml` changed in the unsigned APK.
- Version code increased from 8 to 9 so it can be installed over the faulty version 8 without uninstalling or clearing data.

## Checks on final signed APK

- APK v2 and v3 signatures independently verified; embedded certificate matches the known working version 7/8 signer.
- APK content digest recomputed and matches the signed digest.
- Manifest package/version/SDK/launcher and `resources.arsc` package identity checked.
- Tools method code, method IDs, placeholder click callback and both top-bar invoke sites checked.
- Static DEX comparison found only the two intended method bodies changed; all other 49,709 method bodies are unchanged from version 7.
- All 45,796 code items in `classes2.dex` parsed sequentially, ending exactly at the debug-info section.
- Type-list, annotation-set, code-item and annotation-directory section offsets requiring 4-byte alignment all retain correct alignment.
- `F2hTx` remains defined in the secondary DEX.
- Compose root proof passed; all DEX code offsets/map references range-checked.
- Both DEX SHA-1 / Adler checksums and ZIP CRC pass.
- 135 stored ZIP entries are 4-byte aligned; 16 native libraries are 16-KiB aligned.

The target phone has not yet tested version 9. Static verification is not a substitute for device-side confirmation.

## Remote rebuild limitation

The GitHub Actions workflow now includes the corrected 104-byte-aligned Tools patcher and regression tests. A clean rebuild still needs the exact Release source asset `keyflawx-1.7.2-universal.apk` with SHA-256 `3ee02a7e81a92b9cc895d2c65d08414bce2d1423d0b2f795c926084acd9cf59a`; that asset is not currently present in Releases.
