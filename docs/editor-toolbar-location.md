# Editor bottom add-layer toolbar — verified APK map

This file records only findings traced to bytecode in the supplied APK. The names below are R8-obfuscated identifiers; do not assume they match original Kotlin source names.

## Baseline

- APK: `keyflawx-1.7.1-custom.apk`
- Package: `com.alluka.keyflawx`
- Version: `1.7.1`, version code `45`
- SHA-256: `651ddd146896bc7b8e8113a10ac0bbb38dcb26eb5cfee7b093e8b1d162143bc9`
- Target DEX: `classes.dex`
- UI framework evidence: the relevant method signatures accept `LA9wpCYS;` (the Compose composer type in this APK), and the code calls Compose composables. This toolbar is not an XML menu.

## Confirmed construction path

### Parent composable

`LvOY1MgJ.UgSSdblux(...)`
- DEX method index: `49910`
- Code offset: `0xac89b8`
- Code-unit `0x0565`: creates a `LaAnFuSNNh` lambda.
- Code-unit `0x057f`: invokes its constructor.

This is the parent composition point that creates the bottom add-layer content lambda.

### Actual bottom-row content lambda

`LaAnFuSNNh.invoke(Object, Object)`
- DEX method index: `23077`
- Code offset: `0x7aef40`
- Registers: 32; inputs: 3; code units: 356.
- It creates the sequence of add-layer category controls. This is the actual content builder for the row, not merely a selection handler.

The button sequence is visible directly in this method's instructions:

| Button | Evidence inside `LaAnFuSNNh.invoke` | Renderer |
|---|---|---|
| Media | calls `LclnTCv2M.OfgwsMjT()` for its label; creates `LzImCFC` callback | `LsmRyB1C.ul9uLJUM` |
| 3D | delegates to `LsmRyB1C.whjgU`; the dedicated 3D lambda is `LoVpAj6Kv4` | dedicated 3D composable |
| Text | `LGn777sNFu` callback id `8`; label accessor `LclnTCv2M.xnr21Qm()` | `LsmRyB1C.ul9uLJUM` |
| Solid | callback id `11`; label accessor `LclnTCv2M.veVFw0SX()` | `LsmRyB1C.ul9uLJUM` |
| Adjustment | callback id `12`; label accessor `LclnTCv2M.ySbnrOhB()` | `LsmRyB1C.ul9uLJUM` |
| Null | callback id `13`; label accessor `LclnTCv2M.HJSUd()` | `LsmRyB1C.ul9uLJUM` |
| Shape | callback id `14`; label accessor `LclnTCv2M.QNnVU8()` | `LsmRyB1C.ul9uLJUM` |
| Vector | callback id `15`; label accessor `LclnTCv2M.JxbFETX8()` | `LsmRyB1C.ul9uLJUM` |
| Camera | creates `LdiyvuGxT`; label accessor `LclnTCv2M.aiTr9M()` | `LsmRyB1C.ul9uLJUM` |

The first seven entries match the user's visible screenshot. Vector and Camera are also present later in this same row builder; their visibility/placement depends on the row's runtime layout and should not be assumed from the cropped screenshot.

### Shared category item renderer

`LsmRyB1C.ul9uLJUM(int, LI5TUgJER, Composer, LOeH2scV0n, String)`
- DEX method index: `48023`
- Code offset: `0xa6a6f0`
- It constructs `LRQY0Hm3UT` with the composable content, label, and state, then delegates to `LL2rF0s4.ezDzCv6`.

This is the confirmed shared UI renderer for the ordinary category entries. The 3D entry has a separate composable path.

### Category icon-content lambda

`LGn777sNFu.invoke(Object, Object)`
- DEX method index: `5432`
- Code offset: `0x53ebe8`
- A packed-switch has 29 cases, keys `0` through `28`.
- The category IDs listed above are passed into its constructor for several of the existing entries.

The icon IDs identify drawing branches in this lambda. The IDs do not by themselves prove what a new Tools icon should look like; no existing branch has been verified as a wrench/tools glyph.

## Other related verified symbols

- `LrMiNPd` is the existing layer-type enum. Its values include `IMAGE`, `VIDEO`, `AUDIO`, `SHAPE`, `SOLID`, `TEXT`, `NULL`, `ADJUSTMENT`, `GROUP`, `CAMERA`, `LIGHT`, `VECTOR`, and `MODEL3D`.
- `LG5BExk.v3ytl(...)` is a state/selection handler, not this row's builder.
- `LahYTF0COw.K9OlLG(...)` renders a project-layer UI component; it is not the bottom add-layer category button renderer.

## Tools-button implementation requirements

A Tools option is a separate toolbar destination, not a new project layer. Do **not** add `TOOLS` to `LrMiNPd`, rename an existing enum value, or repurpose Shape/Vector/Camera.

The remaining work before writing a safe DEX patch is to trace the click/selection state flow from `LL2rF0s4.ezDzCv6` and the row's `LOeH2scV0n` state objects, then add:
1. A distinct Tools entry in `LaAnFuSNNh.invoke`.
2. A genuine Tools glyph and label (the exact string `Tools` is not present in the DEX string pools or raw resource files in this APK).
3. A separate UI selection state/callback which does not invoke an existing layer-add action.

No bytecode patch for the Tools entry has been applied yet. This document is a reverse-engineering map, not a claim that the button is already in the APK.

## Reproduction

The APK's DEX files can be extracted with `unzip -p keyflawx-1.7.1-custom.apk classes.dex`. The bytecode call sites above were read from the extracted `classes.dex` using the local DEX inspection scripts. Offsets apply only to the baseline SHA-256 listed above; do not reuse them for another build.
