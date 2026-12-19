#!/usr/bin/env python3
"""Wire the Tools category to a separate workspace without changing editor data.

Only classes.dex is reassembled; all other pre-existing APK entries are copied
byte-for-byte, and a small classes4.dex holds the new callback and dialog UI.
"""
from __future__ import annotations

import argparse
import hashlib
import os
import shutil
import struct
import subprocess
import tempfile
import zipfile
import zlib
from pathlib import Path


def fail(message: str) -> None:
    raise SystemExit("TOOLS WORKSPACE BUILD FAILED: " + message)


def run(command: list[str], *, cwd: Path | None = None) -> None:
    print("+", " ".join(str(x) for x in command), flush=True)
    subprocess.run(command, cwd=cwd, check=True)


def verify_dex(data: bytes, label: str) -> None:
    if len(data) < 112 or not data.startswith(b"dex\n"):
        fail(f"{label} is not a DEX file")
    file_size, header_size = struct.unpack_from("<II", data, 32)
    if file_size != len(data) or header_size != 0x70:
        fail(f"{label} has an invalid DEX header (size={file_size}, header={header_size:#x})")
    if hashlib.sha1(data[32:]).digest() != data[12:32]:
        fail(f"{label} SHA-1 signature is invalid")
    if (zlib.adler32(data[12:]) & 0xFFFFFFFF) != struct.unpack_from("<I", data, 8)[0]:
        fail(f"{label} Adler-32 checksum is invalid")


def patch_smali(smali_root: Path) -> tuple[Path, Path]:
    toolbar_files = list(smali_root.rglob("aAnFuSNNh.smali"))
    activity_files = list(smali_root.rglob("MainActivity.smali"))
    if len(toolbar_files) != 1:
        fail(f"Expected one aAnFuSNNh.smali, found {len(toolbar_files)}")
    if len(activity_files) != 1:
        fail(f"Expected one MainActivity.smali, found {len(activity_files)}")

    toolbar_path = toolbar_files[0]
    toolbar = toolbar_path.read_text(encoding="utf-8")
    method_start = toolbar.find(".method public final invoke(Ljava/lang/Object;Ljava/lang/Object;)Ljava/lang/Object;")
    if method_start < 0:
        fail("Target toolbar Compose invoke method was not found")
    method_end = toolbar.find(".end method", method_start)
    if method_end < 0:
        fail("Target toolbar Compose invoke method is unterminated")
    method = toolbar[method_start:method_end]

    old = "move-object/from16 v28, v3"
    new = "sget-object v28, LToolsClickCallback;->INSTANCE:LToolsClickCallback;"
    if method.count(old) != 1:
        fail(f"Expected exactly one Camera callback source ({old}), found {method.count(old)}")
    if "LsmRyB1C;->ul9uLJUM(ILI5TUgJER;LA9wpCYS;LOeH2scV0n;Ljava/lang/String;)V" not in method:
        fail("Tools category renderer call is missing")
    method = method.replace(old, new, 1)
    toolbar = toolbar[:method_start] + method + toolbar[method_end:]
    toolbar_path.write_text(toolbar, encoding="utf-8")

    activity_path = activity_files[0]
    activity = activity_path.read_text(encoding="utf-8")
    create_sig = ".method public final onCreate(Landroid/os/Bundle;)V"
    create_start = activity.find(create_sig)
    if create_start < 0:
        fail("MainActivity.onCreate(Bundle) was not found")
    create_end = activity.find(".end method", create_start)
    if create_end < 0:
        fail("MainActivity.onCreate(Bundle) is unterminated")
    create_body = activity[create_start:create_end]
    hook = "invoke-static {p0}, Lcom/eureka/keytools/ToolsOverlay;->attach(Landroid/app/Activity;)V"
    if hook in create_body:
        fail("ToolsOverlay Activity hook is already present; refusing duplicate injection")
    super_call = "invoke-super {p0, p1}, LtFO73nW;->onCreate(Landroid/os/Bundle;)V"
    if create_body.count(super_call) != 1:
        fail("Unexpected MainActivity superclass onCreate call shape")
    create_body = create_body.replace(super_call, super_call + "\n\n    " + hook, 1)
    activity = activity[:create_start] + create_body + activity[create_end:]
    activity_path.write_text(activity, encoding="utf-8")

    # The launcher inherits Activity results from tFO73nW. Preserve its existing
    # .kfpack import handler and forward only the new picker request to ToolsOverlay.
    base_activity_files = list(smali_root.rglob("tFO73nW.smali"))
    if len(base_activity_files) != 1:
        fail(f"Expected one tFO73nW Activity superclass, found {len(base_activity_files)}")
    base_activity_path = base_activity_files[0]
    base_activity = base_activity_path.read_text(encoding="utf-8")
    result_sig = ".method public onActivityResult(IILandroid/content/Intent;)V"
    result_start = base_activity.find(result_sig)
    if result_start < 0:
        fail("tFO73nW.onActivityResult(int,int,Intent) was not found")
    result_end = base_activity.find(".end method", result_start)
    if result_end < 0:
        fail("tFO73nW.onActivityResult is unterminated")
    result_body = base_activity[result_start:result_end]
    result_hook = "invoke-static {p1, p2, p3}, Lcom/eureka/keytools/ToolsOverlay;->onActivityResult(IILandroid/content/Intent;)V"
    if result_hook in result_body:
        fail("ToolsOverlay activity-result hook is already present; refusing duplicate injection")
    super_result = "invoke-super {p0, p1, p2, p3}, Landroid/app/Activity;->onActivityResult(IILandroid/content/Intent;)V"
    if result_body.count(super_result) != 1:
        fail("Unexpected tFO73nW.onActivityResult superclass call shape")
    result_body = result_body.replace(super_result, super_result + "\n\n    " + result_hook, 1)
    base_activity = base_activity[:result_start] + result_body + base_activity[result_end:]
    base_activity_path.write_text(base_activity, encoding="utf-8")

    if new not in toolbar_path.read_text(encoding="utf-8"):
        fail("Dedicated Tools callback was not written")
    if old in method:
        fail("Camera callback register still appears in the Tools row")
    if hook not in activity_path.read_text(encoding="utf-8"):
        fail("MainActivity does not retain the Activity attachment hook")
    return toolbar_path, activity_path


def build_helper_dex(args, work: Path) -> bytes:
    stubs = work / "stubs"
    stub_classes = work / "stub-classes"
    app_classes = work / "app-classes"
    dex_out = work / "helper-dex"
    for path in (stubs, stub_classes, app_classes, dex_out):
        path.mkdir(parents=True, exist_ok=True)

    (stubs / "EevsR.java").write_text("public interface EevsR {}\n", encoding="utf-8")
    (stubs / "OeH2scV0n.java").write_text(
        "public interface OeH2scV0n extends EevsR { Object f6rOkeW(); }\n", encoding="utf-8"
    )
    (stubs / "RHta768t.java").write_text(
        "public final class RHta768t { public static final RHta768t f6rOkeW = new RHta768t(); private RHta768t() {} }\n",
        encoding="utf-8",
    )
    stub_sources = [str(stubs / "EevsR.java"), str(stubs / "OeH2scV0n.java"), str(stubs / "RHta768t.java")]
    run(["javac", "-source", "8", "-target", "8",
         "-d", str(stub_classes), *stub_sources])
    stub_jar = work / "compile-stubs.jar"
    with zipfile.ZipFile(stub_jar, "w", compression=zipfile.ZIP_DEFLATED) as jar:
        for name in ("EevsR.class", "OeH2scV0n.class", "RHta768t.class"):
            jar.write(stub_classes / name, name)

    source_paths = [args.tools_overlay, args.tools_callback]
    # Use the JDK Java 8 runtime signatures for LambdaMetafactory and related
    # language support, while android.jar remains a regular classpath dependency.
    # D8 then desugars lambda call sites for minSdk 23.
    run(["javac", "-source", "8", "-target", "8",
         "-classpath", os.pathsep.join((str(stub_jar), str(args.android_jar))),
         "-d", str(app_classes), *[str(x) for x in source_paths]])
    program_classes = sorted(str(path) for path in app_classes.rglob("*.class"))
    if not any(path.endswith("ToolsClickCallback.class") for path in program_classes):
        fail("ToolsClickCallback.class was not produced by javac")
    if not any(path.endswith("ToolsOverlay.class") for path in program_classes):
        fail("ToolsOverlay.class was not produced by javac")
    run([str(args.d8), "--min-api", "23", "--lib", str(args.android_jar),
         "--classpath", str(stub_jar), "--output", str(dex_out), *program_classes])
    helper_dex_path = dex_out / "classes.dex"
    if not helper_dex_path.is_file():
        fail("D8 did not produce classes.dex for the Tools workspace")
    data = helper_dex_path.read_bytes()
    verify_dex(data, "Tools helper DEX")
    required = (
        b"ToolsClickCallback", b"ToolsOverlay", b"Generate detailed depth map",
        b"Remove background from selected subject", b"Register native Relight effect",
        b"com.google.ai.edge.litert.CompiledModel", b"com.google.mediapipe.framework.image.BitmapImageBuilder",
        b"Track whole clip", b"Detailed Depth Anything V2"
    )
    missing = [value.decode("utf-8", "replace") for value in required if value not in data]
    if missing:
        fail("Compiled helper DEX is missing native tool integration strings: " + ", ".join(missing))
    return data


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input_apk", type=Path)
    parser.add_argument("output_apk", type=Path)
    parser.add_argument("--smali-tool-jar", type=Path, required=True,
                        help="Directory containing Maven-resolved Smali and Baksmali runtime jars")
    parser.add_argument("--d8", type=Path, required=True)
    parser.add_argument("--android-jar", type=Path, required=True)
    parser.add_argument("--tools-overlay", type=Path, required=True)
    parser.add_argument("--tools-callback", type=Path, required=True)
    args = parser.parse_args()

    for p in (args.input_apk, args.d8, args.android_jar, args.tools_overlay, args.tools_callback):
        if not p.is_file():
            fail(f"Required input is missing: {p}")
    if not args.smali_tool_jar.is_dir():
        fail(f"Smali tool path is not a directory: {args.smali_tool_jar}")
    for tool_name in ("baksmali-2.5.2.jar", "smali-2.5.2.jar"):
        if not (args.smali_tool_jar / tool_name).is_file():
            fail(f"Missing pinned Smali dependency: {args.smali_tool_jar / tool_name}")
    if args.input_apk.resolve() == args.output_apk.resolve():
        fail("Input and output APK paths must differ")

    args.output_apk.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="tools-workspace-") as tmp:
        work = Path(tmp)
        dex_in = work / "classes.dex"
        smali_root = work / "smali"
        smali_root.mkdir()
        with zipfile.ZipFile(args.input_apk, "r") as apk:
            bad = apk.testzip()
            if bad:
                fail(f"Input APK ZIP CRC failed at {bad}")
            names = apk.namelist()
            if "classes.dex" not in names:
                fail("Input APK is missing classes.dex")
            if "classes4.dex" in names:
                fail("Input APK already contains classes4.dex; refusing to overwrite it")
            dex_in.write_bytes(apk.read("classes.dex"))
        verify_dex(dex_in.read_bytes(), "Input classes.dex")

        run(["java", "-cp", str(args.smali_tool_jar / "*"), "org.jf.baksmali.Main",
             "disassemble", str(dex_in), "-o", str(smali_root)])
        toolbar_path, activity_path = patch_smali(smali_root)
        rebuilt_main = work / "classes.dex"
        run(["java", "-cp", str(args.smali_tool_jar / "*"), "org.jf.smali.Main",
             "assemble", "--api", "30", str(smali_root), "-o", str(rebuilt_main)])
        main_dex = rebuilt_main.read_bytes()
        verify_dex(main_dex, "Reassembled classes.dex")

        helper_dex = build_helper_dex(args, work)
        with zipfile.ZipFile(args.input_apk, "r") as source, zipfile.ZipFile(args.output_apk, "w") as output:
            for info in source.infolist():
                payload = main_dex if info.filename == "classes.dex" else source.read(info.filename)
                output.writestr(info, payload)
            output.writestr("classes4.dex", helper_dex, compress_type=zipfile.ZIP_DEFLATED)

    with zipfile.ZipFile(args.output_apk, "r") as check:
        bad = check.testzip()
        if bad:
            fail(f"Output APK ZIP CRC failed at {bad}")
        verify_dex(check.read("classes.dex"), "Final classes.dex")
        verify_dex(check.read("classes4.dex"), "Final classes4.dex")
        if "classes4.dex" not in check.namelist():
            fail("Tools helper DEX was not added")
        with zipfile.ZipFile(args.input_apk, "r") as base:
            if check.read("AndroidManifest.xml") != base.read("AndroidManifest.xml"):
                fail("AndroidManifest.xml unexpectedly changed")
            if check.read("resources.arsc") != base.read("resources.arsc"):
                fail("resources.arsc unexpectedly changed")
        base_activity_path = next(smali_root.rglob("tFO73nW.smali"), None)
        if base_activity_path is None or "ToolsOverlay;->onActivityResult(IILandroid/content/Intent;)V" not in base_activity_path.read_text(encoding="utf-8"):
            fail("tFO73nW does not route the Tools image-picker result")

    print("TOOLS WORKSPACE BUILD PASSED")
    print(f"- Dedicated callback inserted in {toolbar_path.name}; it no longer reuses Camera's callback")
    print(f"- MainActivity Activity reference attached in {activity_path.name}")
    print("- Separate ToolsOverlay dialog compiled into classes4.dex")
    print("- Opening Tools is non-destructive; Tools runs selected image processing on a worker")
    print("- Existing AndroidManifest.xml, resources.arsc, classes2.dex and classes3.dex are preserved")
    print(f"- Output APK: {args.output_apk}")


if __name__ == "__main__":
    raise SystemExit(main())
