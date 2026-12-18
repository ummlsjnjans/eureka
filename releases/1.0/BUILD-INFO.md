# KeyflawX — real Tools category toolbar test build

- Output: `KeyflawX-Tools-Category.apk`
- APK SHA-256: `3d4b6a4100f9d7c3158e304a22a8699e60d81ea3b635c30126110f8b920a98a8`
- APK size: 128,360,359 bytes
- Package: `com.eureka.keytools`
- Base: KeyflawX 1.7.1 (source versionCode 45)
- Output versionCode: `46`
- Launcher activity: `com.angkin.keyflow.MainActivity`
- Signer: temporary one-run test key
- Signature schemes: v2 and v3
- GitHub Actions run: https://github.com/ummlsjnjans/eureka/actions/runs/50354579283

## Feature

Added a **Tools** category tab to the actual editor category row containing Media, 3D, Text, Solid, Adjustment, Null, Shapes, Vector and Camera. Tools has category ID 29, reuses the existing category item renderer and callback factory, and opens its own empty category page.

No individual tool functions have been added. Existing left/right Scripts side panels and their contents are unchanged.

## Patch details

The patch modifies the category-row Compose lambda `LaAnFuSNNh.invoke` in `classes.dex`. It adds a Tools item using `LsmRyB1C.ul9uLJUM`, the existing generic category renderer, and `LGn777sNFu` category ID 29. The "Tools" label is assembled in the new code item using a StringBuilder, without changing the sorted DEX string ID table.

The manifest launcher is set to `com.angkin.keyflow.MainActivity`, which initializes the editor's real Compose root.

## Verification

The GitHub Actions workflow and local final-artifact test both passed:
- Category row method changed from 356 to 426 code units.
- One added call to the existing category renderer.
- Category ID 29 is encoded in the injected item.
- The injected label characters resolve to "Tools".
- Package ID and launcher parse from final binary manifest.
- DEX header size, SHA-1 and Adler checksums validated.
- APK v2 and v3 signatures verified.
- APK alignment and ZIP integrity checks passed.

The new category has not yet been physically tested on the target phone.

## Installation/data implications

This is a parallel test package, `com.eureka.keytools`, not an update to `com.eureka.keyflawy`. User projects/data are not migrated. It can be installed without uninstalling the existing app.

The APK was signed with a temporary test key because no persistent signing key was configured in GitHub Actions. Future test builds with a different temporary key require uninstalling `com.eureka.keytools` first. The original `com.alluka.keyflawx` package remains untouched.
