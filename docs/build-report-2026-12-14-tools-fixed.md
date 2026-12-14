# Corrected Tools toolbar test build — 2026-12-14

## Build result

- GitHub Actions run: [49396865481](https://github.com/ummlsjnjans/eureka/actions/runs/49396865481)
- Conclusion: success
- Build commit: `353b65844170d48705be7de91cd4c80d4d6acdf0`
- Artifact: `keyflawx-mod-signed` (129,385,418-byte ZIP)
- Output APK: `KeyflawX-mod-signed.apk`
- APK SHA-256: `f0728385f005bdd28b32ee2c497f926c7e51252568cf23c119a097c8c060fe17`

## Changes in this build

1. Removes Telegram/account verification flow.
2. Adds a UI-only `Tools` entry after 3D in the bottom add-layer row.
3. Changes application ID to `com.eureka.bru`.
4. Keeps launch Activity and compiled class namespace at `com.alluka.keyflawx`.
5. Increments version code to 46.

The Tools button is still a placeholder: it uses a temporary existing glyph and a harmless elapsedRealtime callback. There is no Tools panel or real tools implemented yet.

## Fix for previous black-screen APK

The previous signed APK from run `49391786192` contained malformed DEX invoke-35c register-count nibbles in the inserted Compose code. After Apktool reassembled the DEX, the constructor, lambda factory, and renderer calls had zero arguments, despite the targets requiring 3, 3, and 5 arguments.

This build corrects the encodings:
- Constructor: `0x3070` — 3 registers `v5,v6,v13`
- Compose factory: `0x3071` — 3 registers `v6,v5,v1`
- Row renderer: `0x5A71` — 5 registers `v12,v5,v1,v9,v10`

The updated test resolves DEX symbols dynamically and validates the register counts and register lists. The build runs this test twice:
- Immediately after raw DEX patching.
- Again against the APK rebuilt by Apktool, before signing.

Both checks passed in run `49396865481`. This specifically verifies that the malformed zero-argument calls from the previous build are not present in the rebuilt APK.

## Other verification

The full workflow passed:
- Base APK release asset auto-detection and SHA-256 check
- Telegram/account patch and static test
- Tools patch and static test
- Apktool decode and rebuild
- Application ID rename
- Version code update
- Post-rebuild Tools DEX validation
- zipalign
- APK signing
- `apksigner verify` using v2 and v3
- Artifact upload

Manifest inspection of the delivered APK:
- Application ID: `com.eureka.bru`
- Version: `1.7.1`
- Version code: `46`
- Launch Activity: `com.alluka.keyflawx.MainActivity`

## Signing and runtime caveats

Signing mode is `temporary-test`. A fresh temporary key is generated on each run and not retained. Uninstall this build before installing another temporary-key build. A persistent signing key is required for in-place updates.

This build has passed static and packaging validation but has not yet been launched on a physical Android device or emulator. The corrected DEX invocation sequence addresses the concrete bytecode defect found in the previous black-screen APK; runtime confirmation is still required.
