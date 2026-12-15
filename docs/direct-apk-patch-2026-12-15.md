# Direct APK patch pipeline — 2026-12-15

## Why the build path changed

The former original-control workflow decoded and rebuilt the entire APK with Apktool before signing. The user tested that artifact and reported a gray screen. It therefore did not isolate only the package ID and signer from Apktool's rebuild effects.

The previous renamed manifest also retained the original app's custom permission:
com.alluka.keyflawx.DYNAMIC_RECEIVER_NOT_EXPORTED_PERMISSION

The app ID had changed, but the custom permission name had not. This is a concrete side-by-side installation collision risk. Provider authorities had been changed, so the manifest identity update was incomplete.

## New method

The active workflow now patches the APK archive directly, without Apktool decode/rebuild:

1. Patch only the Telegram/account verification methods in classes3.dex.
2. Add the Tools row bytecode in classes.dex using the baseline-specific patcher.
3. Directly patch the binary manifest: app ID com.eureka.keyflawx, app-owned custom permission, provider authorities, and versionCode.
4. Replace the old /Android/media/com.alluka.keyflawx DEX path in place if found; the replacement is the same byte length, so DEX offsets do not move.
5. Remove old v1 signature metadata, ZIP-align, sign, and verify the new APK.

The identity test compares archive payloads and confirms that identity rewriting changes only the manifest and, if present, that one same-length media-path string in DEX. All other DEX content, assets, resources, and native libraries must remain unchanged by that step.

## Local static verification

The identity patcher and test were run against the attached KeyflawX 1.7.2 APK and the previous Apktool-rebuilt 1.7.1 original-control artifact. Both passed the manifest/ZIP assertions, including app-owned permission and provider-authority separation. The 1.7.2 APK's DEX payloads were unchanged by the identity step; the older 1.7.1 control needed only its one same-length media-path string updated.

This does not mean the full Tools + account-patch 1.7.2 build exists: the Tools patch remains pinned to 1.7.1 and is not safe to apply to 1.7.2 yet.

## Runtime caveat

No device launch test has been performed on the new direct-edit build. A native signer/package identity check may still reject a re-signed APK. If the new artifact also shows a gray screen, obtain its launch logcat/ANR trace before making another bytecode change.

## Current feature scope

- Account/Telegram verification patch: retained.
- Tools bottom-toolbar entry: retained as a UI-only placeholder; no real Tools panel yet.
- Previous Apktool decode/rebuild, overlay, and old package-renamer path: removed from the active workflow.
