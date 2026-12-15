# APK patch overlays

The active build no longer uses an Apktool overlay. It patches the two requested DEX features directly and changes app identity with tools/patch_manifest_identity.py.

Do not add full decoded-app copies here. The old overlay mechanism is retained only for historical reference and is not copied into the current signed APK workflow.

The current base has three DEX files. Keep the existing DEX-specific scripts restricted to the exact APK baseline they validate. In particular, tools/patch_bottom_tools_toolbar.py is pinned to the KeyflawX 1.7.1 classes.dex hash; do not use it on 1.7.2 without mapping and retesting the new DEX.
