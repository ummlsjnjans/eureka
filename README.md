# Eureka — KeyflawX modification workspace

## Latest test build: Tools category in the actual editor toolbar

- APK artifact: `KeyflawX-mod-signed.apk` (inside the `keyflawx-tools-category` Actions artifact)
- Package ID: `com.eureka.keytools`
- Version name: `1.7.1`
- Output version code: `46`
- Base application: KeyflawX 1.7.1 (source versionCode 45)
- APK size: 128,360,359 bytes
- APK SHA-256: `60c7afdcad41925723fa09fdb5e5992a1a7682dde577dd2f195df2d7ca34da13`
- Signing: temporary one-run test key; APK signature v2 and v3 verified
- GitHub Actions build: [run 50377322131](https://github.com/ummlsjnjans/eureka/actions/runs/50377322131)

### What changed

The **Tools** category is inserted into the actual editor category row that contains:

`Media · 3D · Text · Solid · Adjustment · Null · Shapes · Vector · Camera`

Tools has its own category ID (29). Its click handler is now intended to use a dedicated `ToolsClickCallback`, not the existing Camera callback. That handler opens a separate Tools workspace dialog and does not create an editor frame/layer or change the timeline. The dialog contains UI slots for Layer & Transform, Animation, Color & Visual, Timeline, Project and Export.

**Important:** these cards are only the workspace UI shell. The individual editing tools/actions are not implemented yet. The Scripts side panels are separate and were not modified.

### APK parsing repair

The previous toolbar patcher was rewriting `AndroidManifest.xml` while it inserted the DEX category. That caused the manifest to fail Android's binary-XML alignment checks. The repair now:
- Updates the app ID and resource-table package name together.
- Points the manifest launcher directly to `com.angkin.keyflow.MainActivity` using the validated binary-manifest patcher.
- Carries only the changed `classes*.dex` payload from the toolbar patcher into the already-correct APK. The manifest and `resources.arsc` are preserved byte-for-byte by this isolation step.
- Tests the toolbar DEX patch both before and after isolation.
- Runs Android `aapt dump badging` and `aapt dump resources` against the identity-patched and isolated APKs, then again against the final signed APK.

### Build and test result

GitHub Actions run 50377322131 completed successfully:
- The actual `LaAnFuSNNh.invoke` category row includes category ID 29, labelled "Tools".
- The latest workspace candidate redirects the row callback to a custom `ToolsClickCallback` and installs a `ToolsOverlay` Activity hook.
- The launcher resolves to `com.angkin.keyflow.MainActivity`.
- The workspace shell is visually populated, but its module cards remain placeholders until each editor action is implemented.
- Manifest and resource-table parsing passed Android's `aapt` checks.
- DEX integrity/checksums, APK alignment, ZIP integrity, and APK v2/v3 signature verification passed.

These are static/build checks only. The latest workspace candidate has not yet been installed and tested on the target phone; do not infer runtime success from APK compilation.

### Installation and data

This build uses the separate package ID `com.eureka.keytools`, so it installs alongside the original `com.alluka.keyflawx` app. It does not replace or upgrade the original app, and existing projects/app data are not migrated into this separate package.

Because the previous Tools test build used a temporary signing key, uninstall the older `com.eureka.keytools` test app before installing this replacement if Android reports a signature conflict. The original `com.alluka.keyflawx` app is unaffected.

The replacement also uses a temporary one-run signing key. A future build with a different temporary key will again require removing the previous `com.eureka.keytools` test package first.

### Workflow and source

- Workflow: `.github/workflows/build-signed-mod.yml`
- Toolbar patch source: `tools/patch_real_tools_tab.py.gz.b64`
- Tools workspace builder: `tools/build_tools_workspace.py.gz.b64`
- Tools workspace regression test: `tools/test_tools_workspace.py.gz.b64`
- Workspace Java sources: `tools/tools_workspace_sources.tar.gz.b64`
- Detailed AI handoff: `TOOLS-TAB-IMPLEMENTATION-HANDOFF.txt`
- Toolbar regression test: `tools/test_real_tools_tab.py.gz.b64`
- DEX-only archive isolation: `tools/isolate_keyflawx_dex_patch.py`
- Manifest/resource identity patch: `tools/patch_manifest_identity.py`
- Manifest/identity regression test: `tools/test_manifest_identity.py`

The workflow uses the pinned KeyflawX 1.7.1 Release asset, applies the existing authentication/startup patches, updates the package/native signer identity, adds the real category tab, isolates the DEX change, validates, aligns, signs and uploads the APK.

## Earlier 1.0 launcher repair

The earlier user-confirmed launchable build was versionCode 7, package `com.eureka.keyflawy`. Later version 8/9 Tools attempts targeted the wrong Scripts-related UI and should not be used as the Tools category implementation. The actual category toolbar implementation is the separate test build documented above.
