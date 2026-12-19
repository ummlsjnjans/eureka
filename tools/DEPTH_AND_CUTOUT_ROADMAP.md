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
