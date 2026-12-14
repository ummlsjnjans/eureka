# First Tools toolbar test build — 2026-12-14

## Input APK verified

- GitHub Release: `sign`
- Release asset: `keyflawx-1.7.1-custom.apk` (128,380,837 bytes)
- Baseline SHA-256: `651ddd146896bc7b8e8113a10ac0bbb38dcb26eb5cfee7b093e8b1d162143bc9`
- The build workflow downloaded this exact asset and its SHA-256 check passed.

## Changes included in the test APK

1. Telegram/account-verification patch applied to `classes3.dex`.
2. UI-only Tools entry inserted into the bottom add-layer row in `classes.dex`, after 3D.
3. Application ID changed from `com.alluka.keyflawx` to `com.eureka.bru`; compiled class namespace retained.
4. Android version code incremented from 45 to 46.

The Tools entry reuses the existing Compose row renderer and currently uses an existing glyph branch as a temporary icon. It has an inert placeholder callback; no Tools panel or actual tools have been implemented yet.

## Verified build checks

GitHub Actions build run:
- Run ID: `49391786192`
- Result: `success`
- Commit: `05afb9577a4c0d299f3998f309efe7cce2848ac0`

The following steps completed successfully:
- Original APK auto-detection and SHA-256 validation
- Telegram/account patch static test (`PATCH TEST PASSED`)
- Tools toolbar structural test (`TOOLS PATCH TEST PASSED`)
- Apktool decode
- Application ID rename
- Version-code increment
- Apktool rebuild
- ZIP alignment check
- APK signing and `apksigner verify`
- Actions artifact upload

Signed APK SHA-256:
`0ade4db31709ebd7c758763a715023d6a9a52f08e8ffca4cd4ae94c074361d91`

Signature:
- One RSA 2048-bit signer
- APK Signature Scheme v2: verified
- APK Signature Scheme v3: verified
- Signing mode: temporary one-run test key

## Important signing limitation

No persistent keystore secrets are configured. To allow this first test build to be installed, the workflow generated a temporary private signing key and deliberately did not retain it.

This APK is signed and installable, but later builds will have a different key. To install another temporary-key build, uninstall this test build first. To support in-place updates, configure one persistent JKS keystore using the four documented Actions secrets.

## Runtime status

No Android emulator/device install test was run here. The static DEX tests and packaging/signature checks passed. The user must verify that the Tools item appears and the app opens correctly on-device.

## Decompiled source artifact

Decompile run:
- Run ID: `49391786218`
- Result: `success`
- Apktool resource/manifest/smali decode: succeeded.
- JADX completed with 418 class-level decompilation errors (exit code 3), but produced partial Java output; the workflow retained its console log/status file and uploaded the artifact.

This is a partial JADX decompile, not a claim that all obfuscated classes became readable Java.
