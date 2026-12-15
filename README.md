# Eureka — KeyflawX APK modification workspace

This repository modifies the supplied KeyflawX 1.7.1 APK incrementally. It does not rebuild the app from source.

## Verified baseline

- Android application ID: com.alluka.keyflawx
- Version: 1.7.1 (version code 45)
- Input APK SHA-256: 651ddd146896bc7b8e8113a10ac0bbb38dcb26eb5cfee7b093e8b1d162143bc9
- Three DEX files; native libraries for arm64-v8a and armeabi-v7a.

## Active modifications

The active build contains only these requested code changes:

1. **Remove Telegram/account verification.** The account patch disables the Telegram gate, account-linking UI/actions, and forced verification refresh. It retains local banned/suspended handling and restrictedFeatures checks; it does not remove local premium-feature restrictions or delete auth classes/native libraries.
2. **Add the Tools toolbar entry.** The toolbar patch adds a UI-only Tools item after 3D in the bottom add-layer row. It is still a placeholder: it has no functional Tools panel yet.

The build changes the app ID to com.eureka.keyflawx so it can be installed alongside the original app. It also changes the app-owned custom permission and provider authorities, preserves the original compiled class names, and updates the legacy app-media directory string where that string exists.

## Build method — direct APK edits only

The active workflow now:

- Starts from the exact 1.7.1 Release asset and verifies its SHA-256.
- Applies only the account-verification and Tools DEX patches.
- Updates the binary Android manifest directly, including the app ID, app-owned permission, provider authorities, and version code.
- Changes the legacy app-media path in place when present, without shifting DEX offsets.
- Removes stale v1 signing metadata, ZIP-aligns, signs, and verifies the output.

It no longer runs Apktool decode/rebuild or applies an Apktool overlay. This avoids reassembling every DEX file and resource, which the previous control build still did. The identity test confirms that all DEX payloads (except the same-length media-path string), assets, resources, and native libraries remain unchanged by the identity step.

The Tools patch preserves the original DEX string_data item size: it pads the stored label to the same 36 characters and calls String.trim() immediately before rendering, so the visible label remains exactly "Tools". The toolbar test now walks the packed string_data section in every DEX file, matching Android ART's sequential validation, in addition to checking string_id offsets, DEX checksums, and invoke register lists.

## App identity and coexistence

- Original app ID: com.alluka.keyflawx
- Modified app ID: com.eureka.keyflawx
- Compiled activity/class namespace remains com.alluka.keyflawx.
- The custom DYNAMIC_RECEIVER_NOT_EXPORTED_PERMISSION and provider authorities are renamed to the modified app ID, avoiding the old manifest-level collision.

The previous original-control workflow changed the app ID but failed to rename that custom permission, and it rebuilt the complete APK through Apktool. Do not use that control artifact as evidence that the direct-edit pipeline fails or succeeds. A gray screen can still be caused by app-level signer/identity checks; build-time ZIP, DEX, manifest, and signature tests do not establish device runtime success.

## Base APK version

The automated build currently uses keyflawx-1.7.1-custom.apk from the GitHub Release because the existing Tools patch is explicitly hash-locked to the 1.7.1 DEX. The newer 1.7.2 APK has been inspected, but the 1.7.1 Tools bytecode patch must not be applied to it. A separate 1.7.2 toolbar map and patch are required before changing the workflow baseline.

The APK must be stored once as a GitHub Release asset under this exact filename: keyflawx-1.7.1-custom.apk.

After that, the workflow discovers it automatically; no APK URL input is needed.

## Signing and installation

The original signing private key is not available. When all four signing secrets are configured, the workflow uses the persistent repository keystore. When none are configured, it generates a temporary key for a one-run test build. Temporary-key builds cannot update one another in place: uninstall the previous modified com.eureka.keyflawx app before installing a later temporary-key build. This does not uninstall or modify the original com.alluka.keyflawx app.

Actions secrets for persistent signing:

- KEYSTORE_BASE64
- KEYSTORE_PASSWORD
- KEY_ALIAS
- KEY_PASSWORD

Never commit the keystore or passwords.

## Runtime status

The current direct-edit workflow must still be tested on a physical device. If it again shows a gray screen, capture the launch exception/ANR from Android logcat before changing more code; do not infer a fix from static checks alone.
