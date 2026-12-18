# Eureka — KeyflawX 1.0 modification workspace

## Latest Android 12 package-identity repair

This local candidate supersedes the earlier files that Android rejected. The specific inconsistency found in those builds was that `AndroidManifest.xml` declared the modified application ID, while the `ResTable_package` name in `resources.arsc` still declared `com.alluka.keyflawx`. The final candidate updates both fields to the same application ID. The compiled Java class namespace `com.alluka.keyflawx` remains unchanged by design.

- APK: `KeyflawX-1.0-package-identity-fixed.apk`
- Application ID: `com.eureka.keyflawy`
- Display version: `1.0` (versionCode `6`)
- Minimum SDK: `26`; target SDK: `31`
- Local APK SHA-256: `8b66744681f3316d1eda5b728177e4e5f2ef00a44e88413a0eef839b99fa9f06`
- Signing certificate SHA-256: `d1c378b11dec6241dfb8f7c4fa95cf388861ff4d466bd7c3e4502fb351f7448a`
- Signature format: standard JAR/v1 signature; no custom-built APK v2 block

The package ID is new relative to the failed `com.eureka.keyflawx` and `com.eureka.keyflawz` candidates. The resource table package name, manifest package, app-owned provider authorities and dynamic-receiver permission all match `com.eureka.keyflawy`. The native encrypted package pins and signer pins were updated accordingly.

### Verification status

Checked on the exact final APK after signing:

- JAR/v1 signature verifies with `jarsigner`; signer fingerprint matches the native identity pins.
- Manifest package, version code, minSdk and targetSdk were decoded and checked.
- `resources.arsc` package name equals the manifest package.
- ZIP CRCs pass and no duplicate ZIP entry names exist.
- Primary and secondary DEX SHA-1 / Adler-32 checksums pass.
- The arm64 native launch branch still reaches the original JNI Compose setup block.
- Native package and certificate pins match the new application ID and signer.
- All 16 native libraries are uncompressed and 16-KiB aligned.
- Stored ZIP entries are 4-byte aligned; `resources.arsc` is uncompressed.

These are static checks. Installation on the physical Xiaomi phone has not yet been verified; do not interpret them as proof that Android Package Manager accepts the APK.

### Installation

The new `com.eureka.keyflawy` package should install alongside the previous failed test package IDs and the original `com.alluka.keyflawx`. Do not uninstall the original app. The APK is signed with a new self-signed test certificate.

## GitHub Actions build

The workflow is `.github/workflows/build-keyflawx-1.0.yml` and builds manually from the exact 1.7.2 universal APK. Before running, upload the original source APK as a Release asset named `keyflawx-1.7.2-universal.apk`; the workflow verifies its pinned SHA-256. The source APK is not stored in Git history. The repository currently does not include that Release asset, so a complete remote rebuild still depends on uploading it.

The workflow now uses `com.eureka.keyflawy`, patches `resources.arsc` in the same step as the manifest identity, checks the package-name match before and after DEX merge, restores the JNI Compose setup, patches the arm64 native launch preflight, then ZIP-aligns and signs with Android `apksigner`. It verifies the APK signature after signing. CI builds use the configured signing secrets when present, otherwise a one-run test key.

For reproducible install-over updates from CI, configure `KEYSTORE_BASE64`, `KEYSTORE_PASSWORD`, `KEY_ALIAS`, and `KEY_PASSWORD` as Actions secrets. Never commit the keystore or passwords.

## Retained app features

The patch retains the 1.7.2 Scripts system, frame-step scrubbing, Image Rotobrush assets and Time Remapping implementation. The Telegram/account-verification overlays and account-linking actions are disabled; the local `restrictedFeatures` list check remains active. The app is a modified APK, not a source rebuild of the closed-source editor.

## Regression tests

- `tools/test_keyflawx_172.py`: checks the pre-merge patch, manifest/resource package identity, account gate, preserved local feature restriction and native identity pins.
- `tools/test_keyflawx_merged_dex.py`: checks the merged secondary DEX and manifest/resource package identity.
- `tools/test_keyflawx_compose_content.py`: checks restored Compose JNI callsites, the native `setContent` target and package/resource identity.
- `tools/test_keyflawx_native_launch.py`: checks the AArch64 native launch branch, signer pins, ZIP integrity and resource package identity.
- `tools/test_keyflawx_android12_clean.py`: verifies the exact local Android 12 clean-install candidate, standard JAR/v1 signature, package/resource identity and alignment.
- `tools/test_apk_alignment.py`: checks stored-file and native-library alignment.

All tests are static packaging checks. They do not replace a real installation and launch test on the target phone.
