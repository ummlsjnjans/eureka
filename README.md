# Eureka — KeyflawX APK modification workspace

This repository is an incremental modification workspace for the supplied **KeyflawX 1.7.1** APK. It is not a source rebuild of the original app.

## Current baseline inspected

- Application ID: `com.alluka.keyflawx`
- Version: `1.7.1` (version code 45)
- APK input inspected locally: `keyflawx-1.7.1-custom.apk`
- APK SHA-256: `651ddd146896bc7b8e8113a10ac0bbb38dcb26eb5cfee7b093e8b1d162143bc9`
- Contains three DEX files and native libraries for `arm64-v8a` and `armeabi-v7a`.
- The current APK has a signer certificate with SHA-256 fingerprint `9C:9B:98:B0:70:76:F8:F4:83:04:33:EA:7D:A5:58:46:E2:6A:00:F9:94:B0:FE:9F:F8:89:FE:45:11:28:EC:BE`.

## Decompile the exact APK in GitHub Actions

The APK is larger than GitHub's normal 100 MB per-file repository limit, so do not commit it as a regular file. Upload it as a GitHub Release asset (or provide another direct HTTPS download URL), then run:

**Actions → Decompile uploaded APK → Run workflow**

Set `apk_url` to the direct download URL for that APK asset. The workflow produces an artifact containing:

- Apktool output (manifest, resources, and smali for all DEX files)
- JADX Java/decompiler output
- APK SHA-256 and signing-certificate details

The original APK itself is not copied into the decompilation artifact.

## Modification approach

Changes should be kept as small overlays/patches under `patches/`; do not recreate the whole application. First inspect the relevant export/share code, then patch only the required smali/resources/manifest entries and test the rebuilt APK.

## Signing

The uploaded APK's certificate contains only the public certificate, not its private signing key. Re-signing with a different key will prevent installing the modified APK as an update over an installation signed by the original key. To preserve in-place updates, the matching original keystore and its passwords are required. Otherwise, use one new persistent keystore for all future mod builds; the first installation will require uninstalling the differently signed original app.

Never commit a keystore or signing passwords to this repository. Signing secrets will be configured in GitHub Actions before the first modified build.
