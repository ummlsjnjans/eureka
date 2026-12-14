#!/usr/bin/env python3
"""Change only the Android application ID in a decoded Apktool project.

Crucially, this does NOT rewrite Smali strings or resource XML. The compiled
class namespace stays com.alluka.keyflawx, and the app contains reflection and
stack-trace comparisons that deliberately refer to those original class names.
"""
from __future__ import annotations
import argparse
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ANDROID_NS = "http://schemas.android.com/apk/res/android"
ANDROID = f"{{{ANDROID_NS}}}"
COMPONENT_TAGS = {
    "application", "activity", "activity-alias", "service",
    "receiver", "provider", "instrumentation",
}
CLASS_ATTRIBUTES = {
    "name", "targetActivity", "backupAgent",
    "appComponentFactory", "manageSpaceActivity",
}
PACKAGE_MANIFEST_ATTRIBUTES = {
    "authorities", "permission", "readPermission", "writePermission",
    "process", "taskAffinity", "targetPackage",
}


def valid_package(value: str) -> bool:
    return bool(re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*(\.[A-Za-z_][A-Za-z0-9_]*)+", value))


def expand_component_name(name: str, old_package: str) -> str:
    if name.startswith("."):
        return old_package + name
    if "." not in name:
        return old_package + "." + name
    return name


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("decoded_dir", type=Path)
    parser.add_argument("--new-package", required=True)
    args = parser.parse_args()
    if not valid_package(args.new_package):
        parser.error(f"invalid Android package name: {args.new_package}")

    root_dir = args.decoded_dir.resolve()
    manifest = root_dir / "AndroidManifest.xml"
    if not manifest.is_file():
        raise SystemExit(f"AndroidManifest.xml not found in {root_dir}")

    tree = ET.parse(manifest)
    root = tree.getroot()
    old_package = root.get("package")
    if not old_package:
        raise SystemExit("Manifest has no package attribute; refusing to guess old ID.")
    if old_package == args.new_package:
        print(f"Application ID already set to {args.new_package}")
        return 0

    # Expand relative component class names before changing manifest package.
    # This keeps MainActivity/Application/Services bound to their real DEX names.
    for element in root.iter():
        tag = element.tag.rsplit("}", 1)[-1]
        if tag in COMPONENT_TAGS:
            for attr in CLASS_ATTRIBUTES:
                key = ANDROID + attr
                value = element.get(key)
                if value:
                    element.set(key, expand_component_name(value, old_package))

    # Change only app-owned manifest identity metadata. Do not rewrite arbitrary
    # Smali, XML resource strings, or class-name strings: this app uses reflection
    # for NativeGuardBridge and stack-trace matching for ExportCodecCompatHelper.
    for element in root.iter():
        for key, value in list(element.attrib.items()):
            attr = key.rsplit("}", 1)[-1]
            tag = element.tag.rsplit("}", 1)[-1]
            if tag in COMPONENT_TAGS and attr in CLASS_ATTRIBUTES:
                continue
            if attr in PACKAGE_MANIFEST_ATTRIBUTES and old_package in value:
                element.set(key, value.replace(old_package, args.new_package))

    root.set("package", args.new_package)
    ET.register_namespace("android", ANDROID_NS)
    tree.write(manifest, encoding="utf-8", xml_declaration=True)

    print(f"Changed manifest application ID: {old_package} -> {args.new_package}")
    print("Preserved all Smali and resource XML strings/class references unchanged.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
