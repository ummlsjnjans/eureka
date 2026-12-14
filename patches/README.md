# APK patch overlays

Do not add a full copy of the decoded application here. Add only changed files, keeping their decoded paths relative to the Apktool output.

Examples:

- Replace a class: `patches/apktool-overlay/smali/com/alluka/keyflawx/.../SomeClass.smali`
- Replace a class from DEX 2: `patches/apktool-overlay/smali_classes2/com/alluka/keyflawx/.../SomeClass.smali`
- Replace a resource: `patches/apktool-overlay/res/layout/example.xml`
- Change the manifest only when needed: `patches/apktool-overlay/AndroidManifest.xml`

The original package is `com.alluka.keyflawx`. It has three DEX files, so preserve the correct `smali`, `smali_classes2`, or `smali_classes3` location from the decompilation output.

Every patch should be as small as possible and should be tested against the exact baseline APK. Do not edit the native `.so` libraries unless the feature genuinely requires native changes.
