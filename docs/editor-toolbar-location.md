# Editor bottom toolbar — located in KeyflawX 1.7.1

This note pins the location of the bottom add-layer strip shown in the user's editor screenshot (Media, 3D, Text, Solid, Adjustment, Null, Shape). It was traced against the uploaded APK:

- APK: `keyflawx-1.7.1-custom.apk`
- Version: 1.7.1 / version code 45
- Package in the original APK: `com.alluka.keyflawx`
- SHA-256: `651ddd146896bc7b8e8113a10ac0bbb38dcb26eb5cfee7b093e8b1d162143bc9`
- DEX: `classes.dex`
- UI framework: Jetpack Compose; the bottom strip is not an XML menu or native Android toolbar.

## Confirmed symbols

### 1. Add-layer categories / list construction

`LG5BExk.v3ytl(...)`

This method builds the layer-type choice data used by the add-layer UI. Its bytecode loads values from the `LrMiNPd` enum, including:

- `AUDIO`, `VIDEO`, and `IMAGE` — the Media group
- `CAMERA`, `LIGHT`, and `MODEL3D` — the 3D group
- `TEXT`, `SOLID`, `ADJUSTMENT`, `NULL`, `SHAPE`, and `VECTOR`
- `GROUP` also appears in the type handling

The method applies type-visibility checks through `LG5BExk.SdXBdlhcv(LrMiNPd;)` and `LG5BExk.TDDkpbJnh(LrMiNPd;)`, so preserve and understand those checks before adding a new category.

### 2. Shared category button composable

`LahYTF0COw.K9OlLG(String, LrMiNPd, LBR5hKZl9, long, Modifier, Composer, int)`

This is the shared Compose UI function receiving the category display string and its `LrMiNPd` type. It is the component-level rendering target for a new item in this category strip.

Confirmed callers include:
- `LG5BExk.AAWjF6fH(...)`
- `LmPO2Rf.invoke(...)`

### 3. Editor composition and type dispatch

- `LG5BExk.whjgU(...)` is the large editor-screen Compose method. It calls `LG5BExk.AAWjF6fH(...)`.
- `LG5BExk.ojng3(...)` contains per-type add eligibility checks and calls `SdXBdlhcv`.
- `LG5BExk.oJkJtN(...)` updates state associated with type-selection/add UI.
- `LrMiNPd` is the layer-type enum. Its `displayName` field is returned by `f6rOkeW()`.

## Where to add the future Tools section

Do not add the new section as a label-only change. The proper patch must connect all of these layers:

1. Add the Tools entry to the category data/list assembled by `LG5BExk.v3ytl` (or a dedicated section model if cleaner).
2. Reuse the shared Compose category-button style in `LahYTF0COw.K9OlLG` so it matches the existing row.
3. Add a selected state and click action that opens the Tools panel/content.
4. Keep existing `LrMiNPd` cases and feature-visibility behavior unchanged; a Tools section should not masquerade as an existing media, shape, or adjustment layer type.

The code is R8-obfuscated, so these are the APK-specific class/method symbols rather than original source names. Re-check them against the same baseline APK before applying bytecode offsets; offsets must never be copied across app versions.
