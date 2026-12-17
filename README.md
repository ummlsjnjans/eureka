# Eureka — KeyflawX 1.0 modification workspace

This repository contains a version-locked APK patch and GitHub Actions build recipe for the separate **KeyflawX 1.0** app, based on the user-provided KeyflawX 1.7.2 universal APK. It is an incremental APK modification workspace, not the original application's source project.

## Current KeyflawX 1.0 test build

- App label: KeyflawX
- Android application ID: `com.eureka.keyflawx`
- Compiled component namespace retained from the source APK: `com.alluka.keyflawx`
- Version name: `1.0`
- Maintenance version code: `2`
- Base 1.7.2 APK SHA-256: `3ee02a7e81a92b9cc895d2c65d08414bce2d1423d0b2f795c926084acd9cf59a`
- Latest local APK SHA-256: `4e4f5cc31bc90c8db96fc2b1c28ff12864b5cd10f892b0c7d24107b4b83b4c9a`
- APK signing certificate SHA-256: `71db5199d4aa636a284edaafb0a1d761217d0520dd7b7ef2016385ae5e69a804`

The latest test APK was built from the exact APK that produced the `NoClassDefFoundError: LF2hTx;` report. The primary DEX class `mh0` references `F2hTx`, but the dependency and launcher had been left in different secondary DEX entries. Moving the launcher DEX alone made the Activity resolvable but left the provider dependency in the third DEX.

The repair now uses Google's D8 9.4.24 DEX merger to merge the complete `classes2.dex` and `classes3.dex` inputs into one `classes2.dex`. It preserves all 7,057 secondary class definitions, including both `com.alluka.keyflawx.MainActivity` and `F2hTx`, without renaming or dropping classes. The merged DEX has 56,973 method IDs, below the per-DEX 65,536 limit. The old `classes3.dex` entry is removed, and the app maintenance version code is advanced to 2 while the visible version remains 1.0.

The build keeps the original Mobile Ads provider declaration; it does not work around the failure by disabling the provider. The app still needs physical-device launch testing to confirm Android 12 loads the merged secondary DEX correctly.

The final APK has two DEX entries: primary `classes.dex` (unchanged) and merged `classes2.dex`. All stored ZIP entries are 4-byte aligned and uncompressed native libraries are 16-KiB aligned. Both native signer pins match the APK signing certificate. ZIP CRCs, DEX SHA-1/Adler32 checksums, manifest package/version, JAR/v1 signature, APK Signature Scheme v2 signature and v2 content digest were checked.

The APK uses the same signing certificate as the preceding fixed test build. It should install as an update over that build without uninstalling it. The original `com.alluka.keyflawx` installation is unaffected. As with other sideloaded builds, Android will show the normal unknown-source install confirmation.

## Changes in the 1.0 patch

- Removes the CreditsBridge launch/resume gate and its delayed UI helper.
- Disables the Telegram/account-verification overlays and account-linking actions.
- Makes the account gate report the normal verified state.
- Keeps the local `restrictedFeatures` list check in `AccountPolicy.isFeatureAllowed`.
- Disables the Java package/signer startup-kill check and updates both native ABI package/certificate identity pins for the new package and build signer.
- Changes the displayed embedded application version/build text to the 1.0 line.
- Changes the binary manifest package, app-owned permission/provider authorities, version name, and version code.
- Merges the two secondary DEX files to keep the launcher and Google Mobile Ads provider dependencies in the same loadable DEX.

The patch retains the 1.7.2 code/assets/resources outside the explicitly patched DEX methods, package identity, version text, native identity pins, secondary DEX merge, and maintenance version code. The Scripts system, frame-step scrubbing, Image Rotobrush assets, and Time Remapping implementation from the 1.7.2 source are retained. Items described as upcoming in the release note are not implemented by this patch.

## Rebuilding from GitHub Actions

The workflow is `.github/workflows/build-keyflawx-1.0.yml` and is started manually from the repository's **Actions** tab.

Before running it, add the exact source APK as a GitHub Release asset named:

`keyflawx-1.7.2-universal.apk`

The workflow checks its SHA-256 against the pinned 1.7.2 input before patching. The source APK is not stored in ordinary Git history because it is approximately 123 MB. The repository's current Release has the 1.7.1 source asset but not yet the required 1.7.2 asset; until that is uploaded, the automated 1.7.2 build cannot complete from GitHub alone.

The workflow downloads the official D8 9.4.24 merger from Google's R8 release archive and verifies its SHA-256 before merging. It runs the pre-merge account/manifest/native tests, then `tools/merge_keyflawx_secondary_dex.py` and `tools/test_keyflawx_merged_dex.py`, then ZIP-aligns and signs the APK.

For repeatable install-over updates from future CI builds, configure all four Actions secrets: `KEYSTORE_BASE64`, `KEYSTORE_PASSWORD`, `KEY_ALIAS`, and `KEY_PASSWORD`. Never commit the keystore or passwords. With no signing secrets, the workflow uses a one-run test key; uninstall a previous modified `com.eureka.keyflawx` build before installing that temporary-key artifact.

The workflow uploads the APK, signature verification, signer pin, and SHA-256 records as a GitHub Actions artifact named `keyflawx-1.0`.

## Tests and limitations

- `tools/patch_keyflawx_172.py` is locked to the exact input APK SHA and target DEX/native layouts.
- `tools/test_keyflawx_172.py` checks the unmerged patch, account-gate bytecode, preserved local feature restriction, manifest identity/version, native signer/package pins, DEX checksums, and ZIP integrity.
- `tools/merge_keyflawx_secondary_dex.py` invokes D8, verifies that every secondary class definition is preserved, and updates the maintenance version code.
- `tools/test_keyflawx_merged_dex.py` verifies that MainActivity and F2hTx are together in classes2.dex, the third DEX is gone, and all DEX/manifest limits and checksums pass.
- `tools/test_apk_alignment.py` checks stored-file and native-library alignment.

These are static packaging/build checks. They do not substitute for installing and launching the APK on a physical Android device. The source application's closed-source editing code has not been converted into a standalone project.
