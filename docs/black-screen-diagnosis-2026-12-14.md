# Black-screen diagnosis — Tools test APK 2026-12-14

## User report

The first signed Tools test APK installed but remained on a black screen during launch. No device logcat was provided, so the precise runtime exception is not directly observed.

## Inspection of the exact installed APK

Inspected artifact output from build run `49391786192`:
- Application ID in manifest: `com.eureka.bru`
- Launch activity: `com.alluka.keyflawx.MainActivity`
- The main activity class descriptor remains in the DEX.
- The APK's manifest therefore still points to the original compiled activity class; it is not a simple missing-activity/package-path mismatch.

The bottom-toolbar row method is `LaAnFuSNNh.invoke(Object,Object)` in `classes.dex`. The manually inserted Tools block appeared before the Apktool decode/rebuild stage, but its invoke-35c first code units were encoded incorrectly:
- Constructor invocation started with `0x0370` (zero argument count in the DEX 35c format).
- Compose lambda factory invocation started with `0x0371` (zero argument count).
- Toolbar renderer invocation started with `0xA571` (invalid register-count nibble arrangement).

On inspection of the final signed APK, Apktool had reassembled those calls as zero-argument invokes (`0x0070` and `0x0071`) with empty register lists. The actual targets require 3, 3, and 5 arguments respectively. This is a concrete malformed-bytecode defect consistent with the editor failing during Compose startup and is the leading explanation for the black screen.

## Fix committed

The correct DEX 35c first code units are:
- `0x3070` — invoke-direct with 3 registers `v5,v6,v13`
- `0x3071` — invoke-static with 3 registers `v6,v5,v1`
- `0x5A71` — invoke-static with 5 registers `v12,v5,v1,v9,v10`

The patch script has been corrected to emit those values.

The toolbar test now resolves method/type/field/string indexes by DEX symbols and validates the actual argument-count/register nibbles, not just a block byte pattern. The build workflow runs the test twice:
1. Immediately after the raw DEX insertion.
2. Again against the APK rebuilt by Apktool, before signing.

This catches assembler/rebuild corruption before an APK is offered for installation.

## Build status

- Previous build run `49391786192` is superseded; do not use its APK.
- First corrected attempt `49396709211` caught an error in the stricter test's callback field signature. The patch itself ran; the test was corrected to use the field's actual concrete type `LGhGzNFfD`, which implements `LOeH2scV0n`.
- Fresh build run: `49396865481` (pending at time this note was written).

No Android device/emulator runtime verification has yet occurred. If a newly built APK still fails after the rebuilt-bytecode checks pass, capture the app's launch exception with Android logcat so we can distinguish any additional issue, including native signer/package identity checks.


## Corrected build completed

The corrected patch was built successfully in run `49396865481` (commit `353b65844170d48705be7de91cd4c80d4d6acdf0`). The updated dynamic DEX test passed immediately after insertion and again against the Apktool-rebuilt APK. It confirmed the constructor/factory/renderer invokes have 3/3/5 arguments and the expected register lists. APK v2/v3 signature verification passed, and the artifact was uploaded.

Corrected APK SHA-256:
`f0728385f005bdd28b32ee2c497f926c7e51252568cf23c119a097c8c060fe17`

The old run `49391786192` APK remains superseded. The corrected build has not yet been tested on-device.
