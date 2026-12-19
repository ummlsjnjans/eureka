#!/usr/bin/env python3
"""Patch the generated Tools builder to validate a directory of Smali jars."""
from __future__ import annotations
import argparse
from pathlib import Path

OLD = """    for p in (args.input_apk, args.smali_tool_jar, args.d8, args.android_jar,
              args.tools_overlay, args.tools_callback):
        if not p.is_file():
            fail(f"Required input is missing: {p}")"""
NEW = """    for p in (args.input_apk, args.d8, args.android_jar,
              args.tools_overlay, args.tools_callback):
        if not p.is_file():
            fail(f"Required input is missing: {p}")
    if not args.smali_tool_jar.is_dir():
        fail(f"Smali tool path is not a directory: {args.smali_tool_jar}")
    for tool_name in ("baksmali-2.5.2.jar", "smali-2.5.2.jar"):
        if not (args.smali_tool_jar / tool_name).is_file():
            fail(f"Missing pinned Smali dependency: {args.smali_tool_jar / tool_name}")"""

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("builder", type=Path)
    args = parser.parse_args()
    source = args.builder.read_text(encoding="utf-8")
    count = source.count(OLD)
    if count != 1:
        raise SystemExit(f"Expected one builder input-validation block, found {count}")
    args.builder.write_text(source.replace(OLD, NEW), encoding="utf-8")
    print("TOOLS BUILDER INPUT VALIDATION PATCH PASSED")

if __name__ == "__main__":
    main()
