# Eureka — KeyflawX 1.0 modification workspace

## Latest candidate: empty Tools toolbar section — DEX alignment corrected

- APK: `KeyflawX-1.0-tools-toolbar-fixed.apk`
- Package: `com.eureka.keyflawy`
- Display version: `1.0` (versionCode `9`)
- Minimum SDK: `26`; target SDK: `31`
- APK SHA-256: `5ab9e0fbad2ee812de3db43e29c067215b87cf56930d57ae21892afaad28741a`
- Signing certificate SHA-256: `777b37eba0f32ea08f193ecd74c0f7b2a5b761ebb742549f43608fdcc85feb90`
- APK signature schemes: v2 + v3

### What changed

Version 9 is a rebuild of the empty **Tools** entry in the editor's existing top toolbar. It is not a side panel and does not replace or move either existing Scripts panel.

The entry uses the generic Layer3D cube icon and the label **Tools**. Tapping it displays **Coming Soon**. No individual tool feature has been added; the user will specify those separately.

### Crash fix

Version 8's DEX patch inserted a new code item with a 2-byte net shift, which misaligned later DEX sections that require 4-byte alignment. That could prevent Android from resolving `F2hTx` in the secondary DEX during Mobile Ads provider startup.

Version 9 starts the inserted code item on a 4-byte boundary and makes the total insertion delta 104 bytes (a multiple of four). The later DEX sections therefore retain their required alignment. The patcher now rejects any insertion whose total delta is not divisible by four.

### Installation

Install version 9 directly over version 8. Package ID and signing certificate are unchanged; versionCode is increased from 8 to 9. Do not uninstall the modified app or clear its data. The original `com.alluka.keyflawx` installation is separate and untouched.

### Verification

Static checks passed on the final signed APK:
- The label is Tools, with the generic Layer3D cube icon.
- Both existing editor top-bar branches invoke the Tools entry.
- The tap action only displays Coming Soon; it does not launch a tool or the Scripts picker.
- Only two method bodies changed relative to version 7: the toolbar entry renderer and its placeholder click callback. The other 49,709 method bodies remain unchanged.
- The secondary DEX map sections retain 4-byte alignment where required.
- All 45,796 code items parse sequentially and end exactly at the debug-info section boundary.
- The `F2hTx` class is defined in `classes2.dex`; the startup provider's class/method reference is still present.
- Launcher remains `com.angkin.keyflow.MainActivity`; the initialized Compose root is installed before `setContentView()`.
- APK v2/v3 signatures, content digest, native signer pins, ZIP CRC, and stored-entry/native-library alignment verified.

These are static checks. They do not prove execution on the target phone; version 9 still needs to be installed and tested on-device.

## Confirmed gray-screen fix

VersionCode 7 changed the launcher from `com.alluka.keyflawx.MainActivity`, which supplied a null Compose-content object, to the original editor activity `com.angkin.keyflow.MainActivity`. Version 9 preserves that startup path unchanged.

## GitHub Actions build

Workflow: `.github/workflows/build-keyflawx-1.0.yml`. It applies the empty Tools toolbar patch, checks the versionCode 7 baseline for unintended method changes, validates DEX code-item layout/alignment, and expects versionCode 9 in final verification.

A clean remote rebuild still requires the exact source asset `keyflawx-1.7.2-universal.apk` with SHA-256 `3ee02a7e81a92b9cc895d2c65d08414bce2d1423d0b2f795c926084acd9cf59a`; that asset is not currently present in Releases. Install-over builds also require the persistent signing secrets `KEYSTORE_BASE64`, `KEYSTORE_PASSWORD`, `KEY_ALIAS`, and `KEY_PASSWORD`. Do not commit signing material.

## Regression tests

- `tools/test_keyflawx_launcher_root.py`: validates the real editor Compose root.
- `tools/test_keyflawx_tools_toolbar.py.gz.b64`: checks the Tools toolbar entry, unchanged method bodies, DEX section alignment and sequential code-item parsing, retained F2hTx definition, and versionCode 9.
- `tools/test_keyflawx_compose_content.py`: validates the JNI Compose startup path before switching launcher activities.
- `tools/test_keyflawx_native_launch.py`: validates the arm64 native launch continuation and signer pins.
- `tools/test_apk_alignment.py`: checks stored-entry and native-library alignment.

These are static checks, not a substitute for testing on the target phone.
