# Eureka — KeyflawX 1.0 modification workspace

This repository contains a version-locked APK patch and GitHub Actions build recipe for the separate **KeyflawX 1.0** app, based on the user-provided KeyflawX 1.7.2 universal APK. It is an incremental APK modification workspace, not the original application's source project.

## Current KeyflawX 1.0 test build

- App label: KeyflawX
- Android application ID: `com.eureka.keyflawx`
- Compiled component namespace retained from the source APK: `com.alluka.keyflawx`
- Version name: `1.0`
- Maintenance version code: `4`
- Base 1.7.2 APK SHA-256: `3ee02a7e81a92b9cc895d2c65d08414bce2d1423d0b2f795c926084acd9cf59a`
- Latest local APK SHA-256: `9df8a383124e2c85fe4a9d5761a32374b7b2b156adf4e50ea037d559e6a36e84`
- APK signing certificate SHA-256: `82fcf0ab2a3ee141feba30189d790a4478f336689787d4e576e1854dfe973bcf`

The latest test APK was built from the exact file that produced the gray-screen report. The missing step was not `setContentView`: the patch had removed both native `CreditsBridge.launch(Activity, Object, Object)` calls from `MainActivity.onCreate`. Those calls install the composable callback by invoking `LYNwxC7nU.setContent(LHZG6iE9;)` through JNI. The activity therefore attached an empty ComposeView, which appeared as a gray/blank editor.

The repair now restores both native launch calls with the original Activity, ComposeView and parent CompositionContext registers. A deeper native trace then found that `CreditsBridge.launch()` ran four preflight checks before its JNI Compose setup: package/certificate verification, APK/instrumentation integrity, account-manager activity setup, and cached gate/recovery checks. Any false result branched to the native return path before `setContent()`. The new arm64 patch changes the initial native branch at virtual address `0xc730` (ELF file offset `0x8730`) to continue at `0xc778`, where the original `FindClass`/`GetMethodID`/`setContent` flow begins. It does not replace the Compose content implementation. The native signer pins are updated for the new signing certificate in both ABI libraries. The separate `CreditsBridge.run()` method is a dialog runnable: it shows/hides the timed Credits screen, applies blur and schedules the delayed hide. Its entry now returns immediately, while native Compose content initialization remains active. The merged-secondary-Dex repair remains in place: Google's D8 9.4.24 merger combines `classes2.dex` and `classes3.dex`, retaining all 7,057 classes, including `MainActivity` and `F2hTx`, with 56,973 method IDs. The third DEX is removed; visible version remains 1.0 and maintenance version code is now 4.

The original Mobile Ads provider declaration remains enabled. The final APK has primary `classes.dex` and merged `classes2.dex`. Stored ZIP entries are 4-byte aligned and uncompressed native libraries are 16-KiB aligned. Both native signer pins match the APK signing certificate. ZIP CRCs, DEX SHA-1/Adler32 checksums, both restored Compose setup callsites, the JNI `setContent` target, timed-dialog runnable suppression, manifest package/version, JAR/v1 signature, and native-library alignment were checked for the local APK. The local artifact is v1-signed; the GitHub Actions workflow uses `apksigner` to produce v1/v2/v3 signatures.

The first local native-launch package had a packaging regression: `jarsigner` rewrote the ZIP after alignment, shifting stored entries, and that local output no longer contained an APK Signature Scheme v2 signing block. The corrected local APK was rebuilt with both JAR/v1 and APK v2 signatures, then verified for the final content digest and final stored-entry alignment (4-byte for stored entries and 16-KiB for uncompressed native libraries). The APK v2 verifier was also cross-checked against the earlier v2-signed test artifact. Its signing certificate is new, so uninstall the previous modified `com.eureka.keyflawx` app before installing it; do not uninstall the original `com.alluka.keyflawx` app. The GitHub Actions workflow uses Android's `apksigner` after ZIP alignment and verifies the signed output. Physical-device installation and startup testing are still required.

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

The workflow downloads the official D8 9.4.24 merger from Google's R8 release archive and verifies its SHA-256 before merging. It runs the pre-merge account/manifest/native tests, then `tools/merge_keyflawx_secondary_dex.py` and `tools/test_keyflawx_merged_dex.py`. It then runs `tools/repair_keyflawx_compose_content.py` and `tools/test_keyflawx_compose_content.py` to restore the JNI `ComposeView.setContent` callsites while suppressing only the timed dialog runnable, before ZIP alignment and signing. The final native-launch patch skips the arm64 preflight block while retaining the actual JNI content-installation path.

For repeatable install-over updates from future CI builds, configure all four Actions secrets: `KEYSTORE_BASE64`, `KEYSTORE_PASSWORD`, `KEY_ALIAS`, and `KEY_PASSWORD`. Never commit the keystore or passwords. With no signing secrets, the workflow uses a one-run test key; uninstall a previous modified `com.eureka.keyflawx` build before installing that temporary-key artifact.

The workflow uploads the APK, signature verification, signer pin, and SHA-256 records as a GitHub Actions artifact named `keyflawx-1.0`.

## Tests and limitations

- `tools/patch_keyflawx_172.py` is locked to the exact input APK SHA and target DEX/native layouts.
- `tools/test_keyflawx_172.py` checks the unmerged patch, account-gate bytecode, preserved local feature restriction, manifest identity/version, native signer/package pins, DEX checksums, and ZIP integrity.
- `tools/merge_keyflawx_secondary_dex.py` invokes D8, verifies that every secondary class definition is preserved, and updates the maintenance version code.
- `tools/test_keyflawx_merged_dex.py` verifies that MainActivity and F2hTx are together in classes2.dex, the third DEX is gone, and all DEX/manifest limits and checksums pass.
- `tools/repair_keyflawx_compose_content.py` restores the two native Compose content setup calls and disables the dialog runnable without bypassing Compose initialization.
- `tools/test_keyflawx_compose_content.py` checks both setup callsites, the JNI `setContent` target, dialog suppression, DEX and manifest integrity, native signer pins and ZIP alignment.
- `tools/patch_keyflawx_native_launch.py` redirects the arm64 `CreditsBridge.launch()` preflight branch to its original Compose JNI setup block, updates both ABI signer pins, and increments the maintenance version code.
- `tools/test_keyflawx_native_launch.py` verifies the AArch64 branch target, signer pins, package/version, ZIP integrity and stored-entry alignment.
- `tools/test_apk_alignment.py` checks stored-file and native-library alignment.

These are static packaging/build checks. They do not substitute for installing and launching the APK on a physical Android device. The source application's closed-source editing code has not been converted into a standalone project.
