# Eureka — KeyflawX APK modification workspace

This repository modifies the supplied **KeyflawX 1.7.1** APK incrementally. It does not rebuild the app from original source.

## Baseline inspected

- Android application ID: `com.alluka.keyflawx`
- Version: `1.7.1` (version code 45)
- Input APK SHA-256: `651ddd146896bc7b8e8113a10ac0bbb38dcb26eb5cfee7b093e8b1d162143bc9`
- Three DEX files; native libraries for `arm64-v8a` and `armeabi-v7a`.
- Existing APK certificate SHA-256: `9C:9B:98:B0:70:76:F8:F4:83:04:33:EA:7D:A5:58:46:E2:6A:00:F9:94:B0:FE:9F:F8:89:FE:45:11:28:EC:BE`.

## Current changes

### New application ID

The signed-build workflow changes the Android application ID to **`com.eureka.bru`** using `tools/rename_package.py`. It preserves the original compiled Java/Kotlin class namespace (for example, `com.alluka.keyflawx`) so component class names continue resolving. Package-scoped manifest authorities/permissions and app-ID string literals are also updated.

This is an application-ID change, not a full class/package refactor. Runtime testing is still required; package self-checks, Firebase registration, app links, and backend allowlists can require separate configuration.

### Telegram/account verification removal patch

The first account patch is implemented in `tools/patch_account_verification.py` and is run automatically by the signed-build workflow before Apktool decodes the APK.

The patch disables:
- Telegram verification overlay and its account/linking dialogs
- Account-sheet entry point
- Account lifecycle verification and remote policy refresh
- Telegram code generation, account linking/unlinking, and sign-out/reset actions
- Account-verification checks that block normal editor features when no account policy exists

It deliberately retains:
- Banned/suspended account policy handling (using any locally cached policy)
- The `restrictedFeatures` checks used for feature restrictions, including premium-feature gating
- All editing, animation, import/export classes and native libraries

The patch modifies only the required methods in `classes3.dex`; it does not delete auth classes that other bytecode may reference. The DEX checksum and signature are recalculated. `tools/test_account_verification_patch.py` checks ZIP integrity, DEX header checksums, patched method instructions, and the retained restrictions.

**Corrected test build status:** the first test APK (`49391786192`) had malformed invoke-35c register counts and is superseded. Corrected signed APK built in [run `49396865481`](https://github.com/ummlsjnjans/eureka/actions/runs/49396865481). Account and Tools DEX tests passed; a new post-Apktool test also verified the 3/3/5 invoke argument registers in the rebuilt APK. APK signature verification succeeded. See [corrected build report](docs/build-report-2026-12-14-tools-fixed.md) and [black-screen diagnosis](docs/black-screen-diagnosis-2026-12-14.md). Signing used a temporary one-run key; this build has not yet been tested on a physical Android device.

## Base APK storage and automatic builds

The original APK is about 123 MB. GitHub's normal Git repository file limit is 100 MB, but GitHub Releases can store larger assets. The chat attachment is not automatically available to GitHub Actions, so the APK must be stored in the repository's Releases once.

Attach the supplied file to the existing draft Release at [Eureka Releases](https://github.com/ummlsjnjans/eureka/releases) using this exact filename:

`keyflawx-1.7.1-custom.apk`

After this one-time storage step:
- You do **not** type or paste an APK URL into Actions.
- The build workflow finds the asset by filename through the GitHub Releases API.
- A push to `main` that changes `.github/workflows/build-signed-mod.yml`, `tools/**`, or `patches/**` starts a build automatically.
- Publishing a Release also starts a build.
- You can manually start **Build signed KeyflawX mod APK** from Actions without any inputs.

The latest checks found two separate one-time setup blockers:
- Build run [`49389655147`](https://github.com/ummlsjnjans/eureka/actions/runs/49389655147) stopped at the signing preflight because `KEYSTORE_BASE64` is not configured (the other signing secrets must also be present).
- Decompile run [`49389632983`](https://github.com/ummlsjnjans/eureka/actions/runs/49389632983) stopped because the existing draft Release has no APK asset.

Neither run downloaded or patched the APK. After the base APK is attached to the Release and the four signing secrets are configured, the next push/dispatch will run the full patch/build pipeline.

For a full decompilation, the [Decompile uploaded APK](.github/workflows/decompile-apk.yml) workflow uses the same automatic Release asset lookup. It has no URL input either.

## Incremental patching

Put only modified decoded files in `patches/apktool-overlay/`. See [patch instructions](patches/README.md). Keep each feature in a separate commit and test it against this exact baseline.

## Signing

The APK contains a public signing certificate, not its private key. Because this mod changes the application ID to `com.eureka.bru`, it is a separate Android app from the original `com.alluka.keyflawx`; it can be installed alongside the original. App data is not automatically migrated. Use one persistent new keystore and reuse it for every later update to the `com.eureka.bru` package.

### Previous workflow failure and correction

Run `49386991279` failed before downloading or patching the APK. Its job log shows `android-actions/setup-android@v3` attempted to install the retired SDK package `tools` and failed with `Warning: Failed to find package 'tools'`. The build workflow now uses the preinstalled Android SDK on GitHub-hosted Ubuntu and installs only `platform-tools` and `build-tools;35.0.0`. No DEX patch or APK rebuild was executed in that failed run.

The corrected workflow is committed, but a new workflow-dispatch run has not yet been started. Run **Actions → Build signed KeyflawX mod APK → Run workflow** again and provide the same direct HTTPS APK URL.

The **Build signed KeyflawX mod APK** workflow refuses to emit an unsigned APK. Configure these repository Actions secrets before running it:

- `KEYSTORE_BASE64`
- `KEYSTORE_PASSWORD`
- `KEY_ALIAS`
- `KEY_PASSWORD`

Never commit signing files or passwords. Workflow: [Build signed modified APK](.github/workflows/build-signed-mod.yml).
