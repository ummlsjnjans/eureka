# Depth, Cutout and Relight implementation notes

## Depth model update in this branch

The build replaces only the APK asset \`assets/depth/depth_model.tflite\` with
Depth Anything V2 Small's LiteRT dynamic-weight-INT8 / FP32-interface export.
It deliberately leaves \`assets/depth/depth_fast.tflite\` unchanged, so the
existing Realtime preview path remains available while Detailed uses the new
model.

The replacement is pinned to model repository revision
\`178427e448dbf4da93b1e7b1b2abc103ad329bd6\` and SHA-256
\`f74509422e4a9270a354b249a9193abdd4903354be63701262238a7f4b869611\`.
Its documented contract is input \`[1, 3, 518, 686]\` and output
\`[1, 518, 686]\`, both float32. Input is RGB, stretched to 686 x 518, scaled to
[0,1], then normalized with ImageNet mean/std. The app's existing Detailed
path already produces the matching 686 x 518 planar NCHW buffer and requests
FP32 GPU precision.

This is relative monocular depth, not metric distance. The target Mali-G52
must still be tested for output parity, inference latency, memory use and
thermal stability. A successful APK build is not an on-device performance
claim. Realtime keeps the previous 256 x 256 model.

## Cutout scope

The current APK's \`magic_touch.tflite\` is connected to MediaPipe's interactive
segmenter. It is a prompt/ROI-driven still-image selection route, not an
automatic one-tap universal object remover. The Depth & Cutout Studio \`.kfpack\`
can refine an existing alpha and provide chroma key; it cannot run a neural
segmentation model by itself.

For video, a proper first AI target is human matting with a temporal model such
as RVM MobileNetV3, which carries recurrent state from frame to frame. That is
not a general object segmenter and its upstream ONNX/TensorFlow model must be
converted and validated in the APK's LiteRT runtime before shipping. We should
not advertise it as universal background removal until this is done.

## Relight source requirement

The \`LazerRelightPortable_4.1.0\` repository folder currently contains handoff
and integration documentation, not the full portable source archive. The
original \`LazerRelightPortable_4.1.0_AllInOne.zip\` was not found in the current
conversation attachments or Library. The actual ZIP is required to port its
rendering pipeline and controls faithfully. No Relight implementation is
fabricated from the documentation alone.

## Tools workspace

Tools now presents one genuine, verified route: it opens the app's existing
Effect Suites manager (\`SuiteOnClick.INSTANCE.f6rOkeW()\`) through reflection so
this helper DEX does not depend on obfuscated application symbols at compile
time. Opening the workspace does not touch the current layer or timeline.


## Performance profile and actual Tools workflows

### Depth

- **Still / paused frame:** Detailed uses the pinned Depth Anything V2 Small LiteRT model at 686 x 518.
- **Video preview:** Realtime remains the existing 256 x 256 model. Do not force Detailed inference on every frame for the Mali-G52.
- The current renderer already compares nearby frames and may reuse a previous depth result when a frame changes only slightly. This reduces repeated inference for near-identical frames; it is not optical-flow propagation and does not make a heavy model free.
- Keep one model path selected and loaded; do not create a new interpreter/session per frame. The current app uses LiteRT's GPU-first path with CPU fallback.
- Final high-quality export can take longer than preview. Do not promise a fixed one-minute or zero-lag bound without measuring the clip and device.
- The detailed model is relative depth; results are not calibrated metres.

### Background remover

- **Still image:** Interactive Segmenter provides a subject/object selection mask after the user taps or marks the region; AI Matte Refine polishes an existing alpha. Chroma Key Pro can remove a uniform green/blue screen without AI inference.
- **Video:** The existing Roto Brush supports video layers. The user paints foreground/background cues and runs Track whole clip; AI Matte Refine can then clean the matte.
- This is not yet an automatic arbitrary-object one-tap video remover. A lightweight person-only selfie-segmentation model could be a future fast path, but it must be integrated into the editor's alpha/layer pipeline and benchmarked before shipping.

### Relight Lite

- Relight Lite Studio 1.0.0 is a separate API 1 \`.kfplug\` effect suite in the companion \`ummlsjnjans/plugins\` repository.
- One GLSL ES 1.00 pass, 13 scalar controls, 3 presets, 5 texture reads per output pixel, and premultiplied-alpha output.
- It is a 2.5D luminance-gradient relight for image/video layers. It does not use the depth map and is not a true 3D/depth-geometry light reconstruction.
- The Tools screen opens the native Effect Suites manager for \`.kfpack\` effects and opens the hosted \`.kfplug\` download for Relight Lite. Install the plugin from Settings → Plugins → Install from file.

### Mali-G52 acceptance gate

Before calling the app lag-free, measure on the actual target phone at 720p and 1080p:
1. Realtime depth preview inference median and p95.
2. Detailed depth single-frame inference median and p95.
3. Video playback/export with Depth & Cutout effects and Relight Lite enabled.
4. Peak memory, thermal throttling and dropped frames over a sustained clip.

Desktop shader compilation and APK build success do not prove Mali-G52 frame time. The only honest "no lag" claim comes after these device tests.
