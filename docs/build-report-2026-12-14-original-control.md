# Original control APK — 2026-12-14

## Purpose

This is a diagnostic control build produced from the exact original user-supplied APK. It isolates package-ID change and re-signing from the two DEX modifications that were present in previous builds.

## Input

- Original file: `keyflawx-1.7.1-custom.apk`
- Original SHA-256: `651ddd146896bc7b8e8113a10ac0bbb38dcb26eb5cfee7b093e8b1d162143bc9`
- Original app ID: `com.alluka.keyflawx`
- Original version code: 45

## What this control changes

- Android manifest application ID: `com.eureka.bru`
- Version code: 46
- New temporary signing certificate, because the original private signing key is not available.

## What is intentionally NOT changed

- No Telegram/account-verification methods are patched.
- No bottom-toolbar / Tools item is inserted.
- No Compose, editor, animation, import, export, project, native library, or compiled business logic patch is applied.
- The original Java/Kotlin compiled class namespace and references are preserved.

This control APK is the original app rebuilt with only package identity/version changes. It does not yet contain the requested account-removal or Tools modifications.

## Build and verification

- GitHub Actions run: [49406139396](https://github.com/ummlsjnjans/eureka/actions/runs/49406139396)
- Result: success
- Artifact: `eureka-original-control`
- APK SHA-256: `bb73e12db330d6058a571208246ba2030329b7699bc0f896ec1722345b56bbff`
- APK size: 128,364,455 bytes
- Application ID: `com.eureka.bru`
- Version code: 46
- Signing: temporary one-run RSA 2048-bit key
- APK Signature Scheme v2: verified
- APK Signature Scheme v3: verified
- ZIP alignment: verified

## Interpretation

- If this control launches, package rename/re-signing and the Apktool rebuild are not sufficient by themselves to reproduce the hang. The account-removal patch and Tools toolbar patch should then be reintroduced separately, one at a time, with an APK test after each.
- If this control also hangs, the failure is independent of those two DEX patches. Then investigate package/signer identity checks and compare a clean original-package rebuild before further editor changes.

## Test status

Build, ZIP, alignment, and signature checks passed. No Android device runtime test was performed. The user's next install test of this control is needed to distinguish package/signature identity from the account/toolbar patches.
