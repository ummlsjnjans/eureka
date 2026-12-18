# Eureka — KeyflawX modification workspace

## Latest test build: Tools category in the actual editor toolbar

- APK artifact: `KeyflawX-Tools-Category.apk`
- Package ID: `com.eureka.keytools`
- Output version code: `46`
- Base application: KeyflawX 1.7.1 (source versionCode 45)
- APK SHA-256: `3d4b6a4100f9d7c3158e304a22a8699e60d81ea3b635c30126110f8b920a98a8`
- Signing: temporary one-run test key; APK signature v2 and v3 verified
- GitHub Actions build: [run 50354579283](https://github.com/ummlsjnjans/eureka/actions/runs/50354579283)

### What changed

The **Tools** category is inserted into the actual editor category row that contains:

`Media · 3D · Text · Solid · Adjustment · Null · Shapes · Vector · Camera`

Tools has its own category ID (29), uses the existing category-item renderer and callback factory, and opens an initially empty category page. No individual tools have been added yet.

This is separate from the Scripts side panels and the previous mistaken Scripts toolbar item. Neither side Scripts panel was modified.

### Build and test result

GitHub Actions completed successfully. The build ran the real category toolbar patch and its regression test before signing. The test passed again against the final signed APK:
- Manifest package is `com.eureka.keytools`.
- Launcher is `com.angkin.keyflow.MainActivity`, preserving the initialized editor Compose root.
- The actual `LaAnFuSNNh.invoke` category row includes the Tools renderer call.
- A dedicated category ID 29 is present, with the label assembled as "Tools".
- The Tools category page is empty by design.
- DEX integrity/checksums, APK alignment, and APK v2/v3 signature verification passed.

These are static/build checks. The new entry still needs to be confirmed on the phone.

### Installation and data

This build uses the separate package ID `com.eureka.keytools`, so it installs alongside the original `com.alluka.keyflawx` app and the previous `com.eureka.keyflawy` build. It does not replace or upgrade either one. Existing projects/app data are not migrated into this separate package.

The build uses a temporary signing key. A future build signed with a different temporary key will require uninstalling `com.eureka.keytools` first. The original app is unaffected.

### Workflow and source

- Workflow: `.github/workflows/build-signed-mod.yml`
- Patcher source: `tools/patch_real_tools_tab.py.gz.b64`
- Regression test: `tools/test_real_tools_tab.py.gz.b64`

The workflow uses the pinned KeyflawX 1.7.1 Release asset, applies the existing authentication/startup patches, changes the package/native signer identity to the 19-character test package, inserts the actual category tab, validates, aligns, signs and uploads an Actions artifact.

## Earlier 1.0 launcher repair

The earlier user-confirmed launchable build was versionCode 7, package `com.eureka.keyflawy`, launching `com.angkin.keyflow.MainActivity`. Later version 8/9 Tools attempts targeted the wrong Scripts-related UI and should not be used as the Tools category implementation. The actual category toolbar implementation is the separate test build documented above.
