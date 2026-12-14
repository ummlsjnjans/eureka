# Package class-reference preservation rebuild — 2026-12-14

## Why the prior build could not launch correctly

The package renamer previously replaced the dotted package string `com.alluka.keyflawx` in every decoded Smali and resource XML file, while deliberately keeping actual compiled class descriptors under `com.alluka.keyflawx`.

That replacement was unsafe. The exact base DEX method `Lcom/alluka/keyflawx/auth/AuthConfig;->getWorkerBaseUrl(Landroid/content/Context;)Ljava/lang/String;` contains the sequence:
1. Load the literal string `com.alluka.keyflawx.security.NativeGuardBridge`.
2. Call `java.lang.Class.forName(String)`.
3. Resolve and invoke `nativeGetConfig`.

The previous renamer changed that literal to `com.eureka.bru.security.NativeGuardBridge`, but the actual class descriptor remained `Lcom/alluka/keyflawx/security/NativeGuardBridge;`. Therefore the reflective lookup target did not match the class that exists in the APK.

A second exact string, `com.alluka.keyflawx.export.ExportCodecCompatHelper`, is compared against stack-trace class names in `ExportCodecCompatHelper.isEncoderOrMediaException(Throwable)`. Rewriting it broke that comparison as well.

This is a confirmed packaging defect. It is a strong candidate for the startup failure but, without the phone's ANR trace, is not proof that it is the only runtime issue.

## Fix

`tools/rename_package.py` now changes only:
- Manifest root package to `com.eureka.bru`.
- Relative component class names are first expanded to the original fully-qualified `com.alluka.keyflawx...` names.
- Manifest-owned authorities, permission/process/task-affinity/target-package metadata where applicable.

It does not rewrite Smali strings, resource XML class references, or compiled class descriptors.

## New automated test

`tools/test_package_rename.py` runs against the rebuilt APK before signing. It verifies:
- Manifest package is `com.eureka.bru`.
- Manifest launch Activity remains in the original `com.alluka.keyflawx` namespace.
- DEX string `com.alluka.keyflawx.security.NativeGuardBridge` remains unchanged.
- DEX string `com.alluka.keyflawx.export.ExportCodecCompatHelper` remains unchanged.
- No wrong `com.eureka.bru.security.NativeGuardBridge` or `com.eureka.bru.export.ExportCodecCompatHelper` reflection/comparison strings exist.
- Both original class descriptors still exist in `classes3.dex`.

## Build result

- GitHub Actions run: [49400483915](https://github.com/ummlsjnjans/eureka/actions/runs/49400483915)
- Commit: `ce3718b1fed4c33a4f7d30bd94353043712f2fa9`
- Result: success.
- Tools toolbar bytecode test passed before and after Apktool rebuild.
- Package/class-reference preservation test passed after Apktool rebuild.
- APK v2 and v3 signing verification passed.
- Artifact ID: `16813450631`
- APK SHA-256: `3857bc806ef5223be036ca5a4a2fc0aece392db9ae4c5e948547b5300f554441`
- Package: `com.eureka.bru`
- Version code: `46`
- Signing mode: temporary one-run key.

## Runtime status

The artifact is rebuilt and signed, but the user has not yet tested this class-reference-preserving build on-device. Do not describe it as runtime-fixed until the app launches successfully on the target device.

If it still shows an ANR, obtain the device logcat/ANR trace. The static pipeline cannot reveal the phone-side main-thread stack.
