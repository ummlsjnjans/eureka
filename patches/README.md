# APK patch overlays

Do not add a full copy of the decoded application here. Add only changed files, keeping their decoded paths relative to the Apktool output.

Examples:

- Replace a class: `patches/apktool-overlay/smali/com/alluka/keyflawx/.../SomeClass.smali`
- Replace a class from DEX 2: `patches/apktool-overlay/smali_classes2/com/alluka/keyflawx/.../SomeClass.smali`
- Replace a resource: `patches/apktool-overlay/res/layout/example.xml`
- Change the manifest only when needed: `patches/apktool-overlay/AndroidManifest.xml`

The input APK uses three DEX files. Preserve the correct `smali`, `smali_classes2`, or `smali_classes3` location from the decompilation output.

The build pipeline changes the Android application ID to `com.eureka.bru` via `tools/rename_package.py`. The helper preserves compiled class descriptors and expands relative manifest component names before updating the manifest package. Do not manually rename the Java/Kotlin class namespace unless a feature specifically requires a coordinated class refactor.

Every patch should be as small as possible and tested against the exact baseline APK. Avoid editing native `.so` libraries unless the feature genuinely requires native changes.
