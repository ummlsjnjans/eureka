# Eureka — KeyflawX APK modification workspace

This repository is an incremental modification workspace for the supplied **KeyflawX 1.7.1** APK. It is not a source rebuild of the original app.

## Current baseline inspected

- Application ID: `com.alluka.keyflawx`
- Version: `1.7.1` (version code 45)
- APK input inspected locally: `keyflawx-1.7.1-custom.apk`
- APK SHA-256: `651ddd146896bc7b8e8113a10ac0bbb38dcb26eb5cfee7b093e8b1d162143bc9`
- Contains three DEX files and native libraries for `arm64-v8a` and `armeabi-v7a`.
- The current APK has a signer certificate with SHA-256 fingerprint `9C:9B:98:B0:70:76:F8:F4:83:04:33:EA:7D:A5:58:46:E2:6A:00:F9:94:B0:FE:9F:F8:89:FE:45:11:28:EC:BE`.

## Step 1 — Decompile the exact APK

The APK is about 123 MB, larger than GitHub's normal 100 MB per-file repository limit, so do not commit it as a regular repository file. Upload it as a GitHub Release asset (Releases → Draft a new release → attach the APK), or provide another direct HTTPS download URL.

Then open **Actions → Decompile uploaded APK → Run workflow** and paste the asset's direct download URL into `apk_url`.

The workflow produces a downloadable artifact containing:
- Apktool output (manifest, resources, and smali for all DEX files)
- JADX Java/decompiler output
- APK SHA-256, file listing, and signing-certificate details

The original APK itself is not copied into the decompilation artifact.

## Step 2 — Keep modifications incremental

Place only the files being changed under `patches/apktool-overlay/`. The build workflow decodes the original APK, overlays those files, rebuilds it, increments Android's version code, aligns it, and signs it. See [patch instructions](patches/README.md).

## Signed builds

The **Build signed KeyflawX mod APK** workflow refuses to publish an unsigned build. Before using it, add these four repository Actions secrets under **Settings → Secrets and variables → Actions**:

- `KEYSTORE_BASE64` — base64-encoded JKS/keystore file
- `KEYSTORE_PASSWORD` — keystore password
- `KEY_ALIAS` — key alias inside the keystore
- `KEY_PASSWORD` — private-key password

Never commit a keystore or passwords to the repository.

**Important signature limitation:** the APK's signer certificate is public information; its private key is not stored inside the APK. To install a modified APK over the existing app without uninstalling, the matching original keystore is required. If that key is unavailable, create one new persistent keystore for this mod, configure it as the four secrets above, uninstall the currently installed app once, and keep reusing that same key for every future mod update. A different key on each build would break updates.

## TikTok integration

The APK already contains generic Android sharing code and exports MP4 video, but the string scan did not find a TikTok-specific integration. We need to inspect the exact export/share implementation in JADX before changing it, so the patch targets the existing workflow rather than adding a duplicate export screen.
