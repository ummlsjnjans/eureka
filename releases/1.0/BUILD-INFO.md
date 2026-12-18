# KeyflawX — Tools category toolbar test build (APK parsing repaired)

- Output: `KeyflawX-mod-signed.apk` inside Actions artifact `keyflawx-tools-category`
- APK SHA-256: `60c7afdcad41925723fa09fdb5e5992a1a7682dde577dd2f195df2d7ca34da13`
- APK size: 128,360,359 bytes
- Package: `com.eureka.keytools`
- Version name: `1.7.1`
- Base: KeyflawX 1.7.1 (source versionCode 45)
- Output versionCode: `46`
- Launcher activity: `com.angkin.keyflow.MainActivity`
- Signer: temporary one-run test key
- Signature schemes: v2 and v3
- GitHub Actions run: https://github.com/ummlsjnjans/eureka/actions/runs/50377322131

## Feature

Added a **Tools** category tab to the actual editor category row containing Media, 3D, Text, Solid, Adjustment, Null, Shapes, Vector and Camera. Tools has category ID 29, reuses the existing category item renderer and callback factory, and opens its own empty category page.

No individual tool functions have been added. Existing left/right Scripts side panels and their contents are unchanged.

## Root cause and repair

The legacy toolbar patcher was making a second binary-manifest rewrite as part of its DEX insertion. That rewrite changed the manifest chunk size and broke Android's binary-XML alignment, causing the package parser error.

The build now performs the launcher Activity change in the validated manifest patcher, then bypasses the legacy patcher's duplicate manifest rewrite. `tools/isolate_keyflawx_dex_patch.py` carries only the changed DEX payloads into the clean identity-patched APK and preserves `AndroidManifest.xml` and `resources.arsc` byte-for-byte.

The manifest and `resources.arsc` package names are synchronized to `com.eureka.keytools`.

## Verification

GitHub Actions run 50377322131 completed successfully:
- Category row method changed from 356 to 426 code units.
- One added call to the existing category renderer.
- Category ID 29 is encoded in the injected item.
- The injected label characters resolve to "Tools".
- Launcher parses as `com.angkin.keyflow.MainActivity`.
- Manifest/resource identity regression checks passed.
- Android `aapt dump badging` and `aapt dump resources` passed on the intermediate and final APK.
- ZIP integrity and APK alignment passed.
- APK signature v2 and v3 verification passed.

The APK has not yet been physically installed and tested on the target phone.

## Installation/data implications

This is a parallel test package, `com.eureka.keytools`, not an update to `com.alluka.keyflawx` or `com.eureka.keyflawy`. User projects/data are not migrated. The original `com.alluka.keyflawx` package remains untouched.

This build uses a temporary signing key. Uninstall the previous `com.eureka.keytools` test build before installing the replacement if Android reports a signature conflict. Future test builds signed with a different temporary key will require the same uninstall/reinstall. The original app is unaffected.
