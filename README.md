# Eureka — KeyflawX 1.0 modification workspace

This repository contains a version-locked patch and GitHub Actions build recipe for the separate **KeyflawX 1.0** app, based on the user-provided KeyflawX 1.7.2 universal APK. It is an incremental APK modification workspace, not the original application's source project.

## KeyflawX 1.0 identity

- App label: KeyflawX
- Android application ID: `com.eureka.keyflawx`
- Compiled component namespace retained from the source APK: `com.alluka.keyflawx`
- Version name: `1.0`
- Version code: `1`
- Base APK SHA-256: `3ee02a7e81a92b9cc895d2c65d08414bce2d1423d0b2f795c926084acd9cf59a`

The first local 1.0 APK was not correctly ZIP-aligned. Its manifest set `android:extractNativeLibs="false"`, but several uncompressed APK entries, including both native libraries, were not aligned. Android may reject such a package during installation with a generic parsing error.

The corrected local APK has SHA-256 `63d8d69ef0cd5ae254e63d405542999555f259ef07a479b69b29ba16f9622ca9`. Its stored entries are 4-byte aligned and its uncompressed native libraries are 16-KiB aligned. The native certificate pins were updated to match the new signing certificate. ZIP integrity, DEX checksums, native identity pins, the APK Signature Scheme v2 signature, and the whole-APK content digest were checked. The manifest has minSdk 26 and targetSdk 36; v2 is therefore used for the supported Android range. Physical-device installation is still required to confirm the fix.

The repaired APK was signed with a fresh local test key. Uninstall an earlier modified `com.eureka.keyflawx` build before installing it; the original `com.alluka.keyflawx` app is unaffected. That local APK is not yet a GitHub Release asset.

## Changes in the 1.0 patch

- Removes the CreditsBridge launch/resume gate and its delayed UI helper.
- Disables the Telegram/account-verification overlays and account-linking actions.
- Makes the account gate report the normal verified state.
- Keeps the local `restrictedFeatures` list check in `AccountPolicy.isFeatureAllowed`.
- Disables the Java package/signer startup-kill check and updates both native ABI package/certificate identity pins for the new package and build signer.
- Changes the displayed embedded application version/build text to the 1.0 line.
- Changes the binary manifest package, app-owned permission/provider authorities, version name, and version code.

The patch keeps the original 1.7.2 code/assets/resources intact outside the explicitly patched DEX methods, package identity, version text, and native identity pins. The Scripts system, frame-step scrubbing, image Rotobrush assets, and Time Remapping implementation from the 1.7.2 source are retained. Items described as upcoming in the release note are not implemented by this patch.

## Rebuilding from GitHub Actions

The workflow is `.github/workflows/build-keyflawx-1.0.yml` and is started manually from the repository's **Actions** tab.

Before running it, add the exact source APK as a GitHub Release asset named:

`keyflawx-1.7.2-universal.apk`

The workflow checks its SHA-256 against the pinned 1.7.2 input before patching. The source APK is not stored in ordinary Git history because it is approximately 123 MB. The existing 1.7.1 workflow is retained separately for historical tests and must not be used to build 1.0.

The workflow signs with a temporary one-run key when no signing secrets are set. For install-over updates between builds, configure all four Actions secrets: `KEYSTORE_BASE64`, `KEYSTORE_PASSWORD`, `KEY_ALIAS`, and `KEY_PASSWORD`. Never commit the keystore or passwords.

The workflow now runs `zipalign -P 16 4` and `tools/test_apk_alignment.py` before and after signing. This checks 4-byte alignment for all stored entries and 16-KiB alignment for uncompressed native libraries. It uploads the APK, signature verification, signer pin, and SHA-256 records as a GitHub Actions artifact named `keyflawx-1.0`.

## Tests and limitations

`tools/patch_keyflawx_172.py` is locked to the exact input APK SHA and target DEX/native layouts. `tools/test_keyflawx_172.py` checks the exact patched `classes3.dex` fingerprint, key gate bytecode, preserved local feature restriction, manifest identity/version, both native signer/package pins, DEX checksums, and ZIP integrity. `tools/test_apk_alignment.py` checks stored-file alignment.

These are static build checks. They do not substitute for launching and testing the APK on a physical Android device. The source APK's closed-source editing code has not been converted into a standalone project.
