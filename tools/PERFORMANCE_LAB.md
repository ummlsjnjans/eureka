# Tools Performance Lab

## Purpose

The Performance Lab provides a repeatable, low-impact device report while the Tools window is open. It is intended to collect evidence before changing render quality or model execution settings.

## Measurements

- Device model, Android version, CPU core count and display refresh rate.
- App Java heap use and maximum heap.
- App process PSS.
- System available memory and low-memory state.
- Thermal status when the Android version exposes it.
- An 8-second Choreographer frame-interval sample, including mean FPS, mean frame time, p50, p95, jank and severe-jank percentages.

## Scope

The frame sampler measures scheduling of the visible diagnostic window only. It does **not** measure the editor's OpenGL/Vulkan render loop, the LiteRT depth inference time, the MediaPipe segmenter time, video-export throughput, or GPU utilization. Those require tests while the relevant editor operation is actually running.

The sampler is bounded to 8 seconds and at most 1,500 intervals. It is stopped when the diagnostic dialog closes. It does not force garbage collection, alter global refresh-rate settings, create layers, or modify project/timeline state.

## How to use it

1. Open Tools → Performance Lab.
2. Keep the phone awake and leave the diagnostic window visible.
3. Run the 8-second test.
4. Copy diagnostics.
5. Separately test the editor with the same media and effects enabled, noting preview resolution, Realtime/Detailed depth selection, clip duration, dropped frames and device temperature.
6. Share the copied report together with those editor observations.

## Interpretation

Use the device's advertised refresh rate only as a target ceiling, not a guarantee that every app surface should hit it continuously. A low-memory warning or elevated thermal state can explain why sustained performance falls below a short cold-start test. Do not infer GPU performance from the diagnostic-window FPS alone.
