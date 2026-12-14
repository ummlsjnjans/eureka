# Editor bottom add-layer toolbar — KeyflawX 1.7.1

This document records the verified reverse-engineering of the bottom strip in the supplied screenshot: **Media, 3D, Text, Solid, Adjustment, Null, Shape**.

Baseline APK:
- `keyflawx-1.7.1-custom.apk`
- Version 1.7.1 / version code 45
- Original application ID: `com.alluka.keyflawx`
- SHA-256: `651ddd146896bc7b8e8113a10ac0bbb38dcb26eb5cfee7b093e8b1d162143bc9`
- DEX: `classes.dex`
- UI framework: Jetpack Compose; this is not an XML/native Android menu.

## Confirmed symbols

### Shared Compose item component

`LahYTF0COw.K9OlLG(String, LrMiNPd, LBR5hKZl9, long, Modifier, Composer, int)`

This is the reusable composable that renders an individual add-layer/category item. It receives:
- A display string
- A `LrMiNPd` layer-type enum
- UI/selection styling and composition state

It also composes a `LmPO2Rf` lambda. That lambda invokes the same composable with captured display/type/state values as part of the Compose content tree.

### Layer type enum

`LrMiNPd` defines the app's existing layer types:

`IMAGE`, `VIDEO`, `AUDIO`, `SHAPE`, `SOLID`, `TEXT`, `NULL`, `ADJUSTMENT`, `GROUP`, `CAMERA`, `LIGHT`, `VECTOR`, `MODEL3D`.

Media and 3D are UI groupings, not enum values. Do not add a fake layer enum called `TOOLS`; a Tools entry needs its own UI selection state/action and should not be treated as a project layer.

### Main editor composition

`LG5BExk.whjgU(...)` is the large editor-screen Compose function. It calls `LG5BExk.AAWjF6fH(...)`, which resolves a selected layer-model value and delegates to `LahYTF0COw.K9OlLG(...)`.

### Selection/state handler

`LG5BExk.v3ytl(...)` is a state/selection handler. It inspects a selected type and updates several state values; it is **not** the composable that builds the visible category row.

Other related methods include:
- `LG5BExk.ojng3(...)` — add-type eligibility checks
- `LG5BExk.oJkJtN(...)` — updates type-selection state
- `LG5BExk.SdXBdlhcv(LrMiNPd)` and `LG5BExk.TDDkpbJnh(LrMiNPd)` — type checks

## Current status of the Tools insertion point

The item renderer and selection logic are identified. The exact parent builder/data source responsible for creating the seven visible category entries has **not yet been isolated**. The one call to `AAWjF6fH` from the main Compose body is not, by itself, proof that this is the row builder.

Do not patch the enum, rename Vector, or repurpose an existing layer category as Tools. That would either alter project-layer behavior or risk replacing an existing button. The next safe reverse-engineering step is to trace the parent composable that calls `LahYTF0COw.K9OlLG` and supplies the category items, then add a separate Tools item and its own selected state/panel callback.

The classes are R8-obfuscated. Always re-check these symbols against the exact APK version before applying code-unit offsets.
