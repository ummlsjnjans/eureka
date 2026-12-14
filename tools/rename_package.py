#!/usr/bin/env python3
"""Change an APK's Android application ID without renaming its compiled Java/Kotlin classes.

The compiled class namespace is deliberately preserved. Manifest component class
names are expanded to their original fully-qualified names before changing the
manifest package so relative names do not accidentally resolve to the new ID.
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
    "application",
    "activity",
    "activity-alias",
    "service",
    "receiver",
    "provider",
    "instrumentation",
}
CLASS_ATTRIBUTES = {"name", "targetActivity", "backupAgent", "appComponentFactory", "manageSpaceActivity"}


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
        raise SystemExit("Manifest has no package attribute; refusing to guess the old ID.")
    if old_package == args.new_package:
        print(f"Application ID already set to {args.new_package}")
        return 0

    # Preserve the actual code class names before changing the manifest namespace.
    for element in root.iter():
        tag = element.tag.rsplit("}", 1)[-1]
        if tag in COMPONENT_TAGS:
            for attr in CLASS_ATTRIBUTES:
                key = ANDROID + attr
                value = element.get(key)
                if value:
                    element.set(key, expand_component_name(value, old_package))

    # Update package-scoped permission names, provider authorities, targetPackage,
    # task affinity, and any other manifest value containing the previous app ID.
    for element in root.iter():
        for key, value in list(element.attrib.items()):
            if key == "package" and element is root:
                continue
            tag = element.tag.rsplit("}", 1)[-1]
            attr = key.rsplit("}", 1)[-1]
            if tag in COMPONENT_TAGS and attr in CLASS_ATTRIBUTES:
                continue
            if old_package in value:
                element.set(key, value.replace(old_package, args.new_package))

    root.set("package", args.new_package)
    ET.register_namespace("android", ANDROID_NS)
    tree.write(manifest, encoding="utf-8", xml_declaration=True)

    # Update app-ID string constants/config values, but never rename smali class
    # descriptors or directories: those remain the original compiled namespace.
    changed_files = 0
    suffixes = {".smali", ".xml", ".json", ".txt", ".properties", ".xml"}
    for path in root_dir.rglob("*"):
        if not path.is_file() or path == manifest or path.suffix.lower() not in suffixes:
            continue
        try:
            original = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        updated = original.replace(old_package, args.new_package)
        if updated != original:
            path.write_text(updated, encoding="utf-8")
            changed_files += 1

    print(f"Changed application ID: {old_package} -> {args.new_package}")
    print(f"Updated {changed_files} text/resource files; compiled class namespace preserved.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
