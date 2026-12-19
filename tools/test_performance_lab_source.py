#!/usr/bin/env python3
"""Source-level guardrails for the Tools Performance Lab."""
from __future__ import annotations
import sys
from pathlib import Path

REQUIRED = (
    "private static void showPerformanceLab",
    "implements Choreographer.FrameCallback, Runnable",
    "Choreographer.getInstance().postFrameCallback(this)",
    "Choreographer.getInstance().removeFrameCallback(this)",
    "handler.removeCallbacks(this)",
    "handler.postDelayed(this, 8000L)",
    "frameDeltas.size() < 1500",
    "power.getCurrentThermalStatus()",
    "Debug.getMemoryInfo(debugMemory)",
    "clipboard.setPrimaryClip",
    "UI frame pacing only",
    "No project, layer, timeline, quality or account settings are changed",
)
FORBIDDEN = (
    "System.gc(",
    "Settings.Global.put",
    "Settings.System.put",
    "SharedPreferences.Editor",
    "createFrame(",
    "addLayer(",
)

def main() -> int:
    if len(sys.argv) != 2:
        print("usage: test_performance_lab_source.py ToolsOverlay.java", file=sys.stderr)
        return 2
    source = Path(sys.argv[1]).read_text(encoding="utf-8")
    missing = [item for item in REQUIRED if item not in source]
    forbidden = [item for item in FORBIDDEN if item in source]
    if missing:
        print("FAIL missing Performance Lab source features: " + ", ".join(missing), file=sys.stderr)
        return 2
    if forbidden:
        print("FAIL unsafe/unsupported side effects found: " + ", ".join(forbidden), file=sys.stderr)
        return 2
    print("PASS Performance Lab is bounded, cancellable, diagnostic-only, and does not force GC or edit project state")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
