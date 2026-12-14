# Eureka — KeyflawX APK modification workspace

This repository modifies the supplied **KeyflawX 1.7.1** APK incrementally. It does not rebuild the app from original source.

## Baseline inspected

- Android application ID: `com.alluka.keyflawx`
- Version: `1.7.1` (version code 45)
- Input APK SHA-256: `651ddd146896bc7b8e8113a10ac0bbb38dcb26eb5cfee7b093e8b1d162143bc9`
- Three DEX files; native libraries for `arm64-v8a` and `armeabi-v7a`.
- Existing APK certificate SHA-256: `9C:9B:98:B0:70:76:F8:F4:83:04:33:EA:7D:A5:58:46:E2:6A:00:F9:94:B0:FE:9F:F8:89:FE:45:11:28:EC:BE`.

## Current requested package ID change

The signed-build workflow now changes the Android application ID to **`com.eureka.bru`** using `tools/rename_package.py`. It preserves the original compiled Java/Kotlin class namespace (for example, `com.alluka.keyflawx`) so component classes continue resolving. It also updates package-scoped manifest authorities/permissions and app-ID string literals. This is an application ID rename, not a full class/package refactor.

The app must still be runtime-tested after the package change. Any package self-checks, Firebase registration, app links, or backend allowlists may also need corresponding configuration.

## Decompile the exact APK

The APK is approximately 123 MB, above GitHub's 100 MB normal repository-file limit. Attach it as a GitHub Release asset, then use **Actions → Decompile uploaded APK → Run workflow** with the direct HTTPS asset URL.

Workflow: [Decompile uploaded APK](.github/workflows/decompile-apk.yml)

The artifact contains:
- JADX output: readable Java-like source and class references
- Apktool output: decoded manifest/resources and Smali for all DEX files
- input APK hash, entry listing, and certificate details

The original APK is not committed to this repository.

## Telegram verification investigation

A first-pass DEX string scan located the Telegram/account verification implementation in `classes3.dex`. Relevant symbols include:

- `com.alluka.keyflawx.auth.TelegramGateOverlay`
- `com.alluka.keyflawx.auth.AccountPolicyManager`
- `com.alluka.keyflawx.auth.AccountPolicy`
- `com.alluka.keyflawx.auth.SecureAuthStore`
- `com.alluka.keyflawx.auth.FirebaseAuthRestClient`

The DEX also contains calls/strings for `/v1/getAccountPolicy`, `/v1/createTelegramLinkCode`, `/v1/createTelegramRefreshCode`, and `/v1/unlinkTelegram`, plus the verification service host `keyflawx-bot.kagedrop.workers.dev`.

This is compiled bytecode, not an encrypted asset. Some other application classes may be obfuscated. The exact control flow must be read in JADX/Smali before any auth change. Treat the Telegram gate and the account-policy checks as access-control logic: do not remove or stub them unless you own the app/service or have explicit authorization from its owner. A Telegram channel promotion is separate and can be removed without changing account verification.

## Incremental patching

Put only modified decoded files in `patches/apktool-overlay/`. See [patch instructions](patches/README.md). Keep each feature in a separate commit and test it against this exact baseline.

## Signing

The APK contains a public signing certificate, not its private key. To update an installed copy in place, the matching original keystore is required. Otherwise, use one persistent new keystore, uninstall the old-signed app once, and reuse the new key for every later update.

The **Build signed KeyflawX mod APK** workflow refuses to emit an unsigned APK. Configure these repository Actions secrets first:

- `KEYSTORE_BASE64`
- `KEYSTORE_PASSWORD`
- `KEY_ALIAS`
- `KEY_PASSWORD`

Never commit signing files or passwords. Workflow: [Build signed modified APK](.github/workflows/build-signed-mod.yml).
