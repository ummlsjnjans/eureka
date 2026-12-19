package com.eureka.keytools;

import android.app.Activity;
import android.app.Dialog;
import android.app.ActivityManager;
import android.content.ClipData;
import android.content.ClipboardManager;
import android.content.Context;
import android.os.Build;
import android.os.Debug;
import android.os.Handler;
import android.os.Looper;
import android.os.PowerManager;
import android.view.Choreographer;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Locale;
import android.content.DialogInterface;
import android.content.Intent;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.ColorDrawable;
import android.graphics.drawable.GradientDrawable;
import android.net.Uri;
import android.view.Gravity;
import android.view.View;
import android.view.Window;
import android.view.WindowManager;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;
import android.widget.Toast;
import java.lang.ref.WeakReference;
import java.lang.reflect.Field;
import java.lang.reflect.Method;

/**
 * Tools home for depth, cutout and relight workflows.
 * Opening the workspace is non-destructive: it never mutates the editor stack.
 */
public final class ToolsOverlay {
    private static WeakReference<Activity> activityRef = new WeakReference<>(null);
    private static Dialog currentDialog;

    private static final int BG = 0xFF101319;
    private static final int SURFACE = 0xFF1B202A;
    private static final int SURFACE_ALT = 0xFF202735;
    private static final int BORDER = 0xFF303B4A;
    private static final int TEXT = 0xFFF3F5FA;
    private static final int MUTED = 0xFFAAB4C3;
    private static final int ACCENT = 0xFF9DADFF;
    private static final String RELIGHT_URL =
        "https://raw.githubusercontent.com/ummlsjnjans/plugins/main/Relight_Lite_Studio/Relight_Lite_Studio_1.0.0.kfplug";

    private ToolsOverlay() {}

    public static void attach(Activity activity) {
        if (activity != null && !activity.isFinishing()) {
            activityRef = new WeakReference<>(activity);
        }
    }

    public static void show() {
        final Activity activity = activityRef.get();
        if (activity == null || activity.isFinishing()) return;
        if (android.os.Build.VERSION.SDK_INT >= 17 && activity.isDestroyed()) return;
        activity.runOnUiThread(new Runnable() {
            @Override public void run() { showOnUiThread(activity); }
        });
    }

    private static void showOnUiThread(final Activity activity) {
        if (activity.isFinishing()) return;
        if (currentDialog != null && currentDialog.isShowing()) currentDialog.dismiss();

        final Dialog dialog = new Dialog(activity);
        currentDialog = dialog;
        dialog.requestWindowFeature(Window.FEATURE_NO_TITLE);

        LinearLayout root = new LinearLayout(activity);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setPadding(dp(activity, 17), dp(activity, 17), dp(activity, 17), dp(activity, 13));
        root.setBackground(panel(BG, dp(activity, 22), BORDER, dp(activity, 1)));

        LinearLayout header = new LinearLayout(activity);
        header.setOrientation(LinearLayout.HORIZONTAL);
        header.setGravity(Gravity.CENTER_VERTICAL);

        LinearLayout brand = new LinearLayout(activity);
        brand.setGravity(Gravity.CENTER);
        brand.setBackground(panel(0xFF29324A, dp(activity, 12), 0xFF485778, dp(activity, 1)));
        TextView logo = text(activity, "FX", 13, ACCENT, true);
        logo.setGravity(Gravity.CENTER);
        brand.addView(logo);
        header.addView(brand, new LinearLayout.LayoutParams(dp(activity, 42), dp(activity, 42)));

        LinearLayout heading = new LinearLayout(activity);
        heading.setOrientation(LinearLayout.VERTICAL);
        heading.setPadding(dp(activity, 11), 0, 0, 0);
        TextView eyebrow = text(activity, "EDITOR WORKSPACE", 9, MUTED, true);
        eyebrow.setLetterSpacing(0.15f);
        TextView title = text(activity, "Tools", 25, TEXT, true);
        title.setPadding(0, dp(activity, 2), 0, 0);
        heading.addView(eyebrow);
        heading.addView(title);
        header.addView(heading, new LinearLayout.LayoutParams(0, -2, 1));

        TextView close = text(activity, "×", 25, TEXT, false);
        close.setGravity(Gravity.CENTER);
        close.setBackground(panel(SURFACE_ALT, dp(activity, 12), BORDER, dp(activity, 1)));
        close.setOnClickListener(new View.OnClickListener() {
            @Override public void onClick(View view) { dialog.dismiss(); }
        });
        header.addView(close, new LinearLayout.LayoutParams(dp(activity, 40), dp(activity, 40)));
        root.addView(header);

        TextView subtitle = text(activity,
            "Depth, background removal and lighting workflows.", 12, MUTED, false);
        LinearLayout.LayoutParams subtitleParams = new LinearLayout.LayoutParams(-1, -2);
        subtitleParams.topMargin = dp(activity, 11);
        subtitleParams.bottomMargin = dp(activity, 15);
        root.addView(subtitle, subtitleParams);

        ScrollView scroll = new ScrollView(activity);
        scroll.setFillViewport(false);
        scroll.setClipToPadding(false);
        LinearLayout stack = new LinearLayout(activity);
        stack.setOrientation(LinearLayout.VERTICAL);

        stack.addView(moduleCard(activity,
            "01  /  DEPTH",
            "Depth",
            "STILL IMAGE  ·  DETAILED",
            "Depth Anything V2 Small is used for the Detailed model. It is a higher-capacity relative-depth model intended to improve fine structure; it does not measure real-world metres.",
            "VIDEO PREVIEW  ·  REALTIME",
            "Keep Realtime selected while editing video. The existing 256 × 256 fast model stays in place, and the editor can reuse depth when nearby frames are almost identical. Detailed depth on every frame can reduce playback speed on Mali-G52.",
            "Manage effect suites",
            new View.OnClickListener() {
                @Override public void onClick(View view) {
                    dialog.dismiss();
                    openNativeSuiteManager(activity);
                }
            }));

        stack.addView(moduleCard(activity,
            "02  /  CUTOUT",
            "Background Remover",
            "IMAGE LAYERS",
            "Use the built-in Interactive Segmenter to tap or mark the subject and create a selection mask. Then use AI Matte Refine to clean its edge.",
            "VIDEO LAYERS",
            "Use the native Roto Brush: paint the subject and background, then choose Track whole clip. This is the existing temporal video workflow; it is not an automatic remover for every arbitrary object.",
            "Open cutout effects",
            new View.OnClickListener() {
                @Override public void onClick(View view) {
                    dialog.dismiss();
                    openNativeSuiteManager(activity);
                }
            }));

        stack.addView(moduleCard(activity,
            "03  /  LIGHTING",
            "Relight Lite",
            "IMAGE + VIDEO LAYERS  ·  ONE GPU PASS",
            "13 controls for light direction, height, colour, ambient fill, specular and rim. The fast 2.5D shader derives shape cues from image luminance; it is not true depth-geometry relighting.",
            "INSTALL",
            "Get Relight Lite Studio 1.0.0, then open Settings → Plugins → Install from file. After installation, add Relight Lite from the Plugin shelf.",
            "Get Relight Lite plugin",
            new View.OnClickListener() {
                @Override public void onClick(View view) {
                    openRelightDownload(activity);
                }
            }));

        stack.addView(moduleCard(activity,
            "04  /  PERFORMANCE",
            "Performance Lab",
            "FRAME PACING  ·  8-SECOND SAMPLE",
            "Measures UI frame pacing, memory headroom, display refresh rate and thermal pressure on this phone. It adds no render effects and does not change your project.",
            "WHAT IT MEASURES",
            "The sample measures this diagnostic window's UI scheduling, not the editor's GPU render loop or AI inference. Copy the report and pair it with an editor playback test for useful tuning.",
            "Open Performance Lab",
            new View.OnClickListener() {
                @Override public void onClick(View view) {
                    dialog.dismiss();
                    showPerformanceLab(activity);
                }
            }));

        scroll.addView(stack);
        root.addView(scroll, new LinearLayout.LayoutParams(-1, 0, 1));

        View separator = new View(activity);
        separator.setBackgroundColor(BORDER);
        LinearLayout.LayoutParams separatorParams = new LinearLayout.LayoutParams(-1, dp(activity, 1));
        separatorParams.topMargin = dp(activity, 13);
        separatorParams.bottomMargin = dp(activity, 9);
        root.addView(separator, separatorParams);

        TextView footer = text(activity,
            "Your current project and timeline are left unchanged. Rendering starts only after you apply an effect.",
            10, MUTED, false);
        footer.setGravity(Gravity.CENTER);
        footer.setLineSpacing(dp(activity, 2), 1.0f);
        root.addView(footer);

        dialog.setContentView(root);
        dialog.setCancelable(true);
        dialog.setOnDismissListener(new DialogInterface.OnDismissListener() {
            @Override public void onDismiss(DialogInterface ignored) {
                if (currentDialog == dialog) currentDialog = null;
            }
        });

        Window window = dialog.getWindow();
        if (window != null) {
            window.setBackgroundDrawable(new ColorDrawable(Color.TRANSPARENT));
            window.addFlags(WindowManager.LayoutParams.FLAG_DIM_BEHIND);
            WindowManager.LayoutParams attrs = window.getAttributes();
            attrs.dimAmount = 0.64f;
            window.setAttributes(attrs);
        }
        dialog.show();
        if (window != null) {
            int width = Math.min(activity.getResources().getDisplayMetrics().widthPixels - dp(activity, 24), dp(activity, 540));
            int height = (int) (activity.getResources().getDisplayMetrics().heightPixels * 0.88f);
            window.setLayout(Math.max(width, dp(activity, 280)), height);
        }
    }

    private static void showPerformanceLab(final Activity activity) {
        if (activity == null || activity.isFinishing()) return;
        if (Build.VERSION.SDK_INT >= 17 && activity.isDestroyed()) return;

        final Dialog lab = new Dialog(activity);
        lab.requestWindowFeature(Window.FEATURE_NO_TITLE);

        LinearLayout root = new LinearLayout(activity);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setPadding(dp(activity, 18), dp(activity, 18), dp(activity, 18), dp(activity, 14));
        root.setBackground(panel(BG, dp(activity, 20), BORDER, dp(activity, 1)));

        TextView eyebrow = text(activity, "DEVICE DIAGNOSTICS", 9, ACCENT, true);
        eyebrow.setLetterSpacing(0.14f);
        root.addView(eyebrow);

        TextView heading = text(activity, "Performance Lab", 23, TEXT, true);
        LinearLayout.LayoutParams headingParams = new LinearLayout.LayoutParams(-1, -2);
        headingParams.topMargin = dp(activity, 3);
        root.addView(heading, headingParams);

        TextView description = text(activity,
            "Run a short frame-pacing sample and capture memory / thermal conditions while the app is open.",
            11, MUTED, false);
        description.setLineSpacing(dp(activity, 2), 1.0f);
        LinearLayout.LayoutParams descriptionParams = new LinearLayout.LayoutParams(-1, -2);
        descriptionParams.topMargin = dp(activity, 7);
        descriptionParams.bottomMargin = dp(activity, 12);
        root.addView(description, descriptionParams);

        final TextView report = text(activity, buildDeviceReport(activity, null), 11, TEXT, false);
        report.setTextIsSelectable(true);
        report.setLineSpacing(dp(activity, 2), 1.0f);
        report.setPadding(dp(activity, 12), dp(activity, 12), dp(activity, 12), dp(activity, 12));
        report.setBackground(panel(SURFACE, dp(activity, 12), BORDER, dp(activity, 1)));

        ScrollView scroll = new ScrollView(activity);
        scroll.setFillViewport(false);
        scroll.setClipToPadding(false);
        scroll.addView(report);
        root.addView(scroll, new LinearLayout.LayoutParams(-1, 0, 1));

        final FrameSampler sampler = new FrameSampler(activity, report);
        TextView run = actionButton(activity, "Run 8-second frame test");
        LinearLayout.LayoutParams runParams = new LinearLayout.LayoutParams(-1, -2);
        runParams.topMargin = dp(activity, 12);
        root.addView(run, runParams);
        run.setOnClickListener(new View.OnClickListener() {
            @Override public void onClick(View view) {
                sampler.start();
            }
        });

        TextView copy = actionButton(activity, "Copy diagnostics");
        LinearLayout.LayoutParams copyParams = new LinearLayout.LayoutParams(-1, -2);
        copyParams.topMargin = dp(activity, 7);
        root.addView(copy, copyParams);
        copy.setOnClickListener(new View.OnClickListener() {
            @Override public void onClick(View view) {
                ClipboardManager clipboard = (ClipboardManager) activity.getSystemService(Context.CLIPBOARD_SERVICE);
                if (clipboard != null) {
                    clipboard.setPrimaryClip(ClipData.newPlainText("Performance diagnostics", sampler.currentReport()));
                    Toast.makeText(activity, "Performance report copied.", Toast.LENGTH_SHORT).show();
                } else {
                    Toast.makeText(activity, "Clipboard is unavailable.", Toast.LENGTH_SHORT).show();
                }
            }
        });

        TextView close = text(activity, "Done", 12, MUTED, true);
        close.setGravity(Gravity.CENTER);
        close.setPadding(dp(activity, 10), dp(activity, 12), dp(activity, 10), dp(activity, 10));
        close.setClickable(true);
        close.setFocusable(true);
        LinearLayout.LayoutParams closeParams = new LinearLayout.LayoutParams(-1, -2);
        closeParams.topMargin = dp(activity, 4);
        root.addView(close, closeParams);
        close.setOnClickListener(new View.OnClickListener() {
            @Override public void onClick(View view) { lab.dismiss(); }
        });

        lab.setContentView(root);
        lab.setCancelable(true);
        lab.setOnDismissListener(new DialogInterface.OnDismissListener() {
            @Override public void onDismiss(DialogInterface ignored) {
                sampler.stop();
            }
        });
        Window window = lab.getWindow();
        if (window != null) {
            window.setBackgroundDrawable(new ColorDrawable(Color.TRANSPARENT));
            window.addFlags(WindowManager.LayoutParams.FLAG_DIM_BEHIND);
            WindowManager.LayoutParams attrs = window.getAttributes();
            attrs.dimAmount = 0.64f;
            window.setAttributes(attrs);
        }
        lab.show();
        if (window != null) {
            int width = Math.min(activity.getResources().getDisplayMetrics().widthPixels - dp(activity, 24), dp(activity, 540));
            int height = (int) (activity.getResources().getDisplayMetrics().heightPixels * 0.82f);
            window.setLayout(Math.max(width, dp(activity, 280)), height);
        }
    }

    private static TextView actionButton(Activity activity, String label) {
        TextView button = text(activity, label, 12, 0xFF121722, true);
        button.setGravity(Gravity.CENTER);
        button.setPadding(dp(activity, 12), dp(activity, 11), dp(activity, 12), dp(activity, 11));
        button.setBackground(panel(ACCENT, dp(activity, 10), ACCENT, 0));
        button.setClickable(true);
        button.setFocusable(true);
        return button;
    }

    private static String buildDeviceReport(Activity activity, String sampleSummary) {
        Runtime runtime = Runtime.getRuntime();
        long heapUsed = runtime.totalMemory() - runtime.freeMemory();
        long heapMax = runtime.maxMemory();

        ActivityManager.MemoryInfo memoryInfo = new ActivityManager.MemoryInfo();
        ActivityManager manager = (ActivityManager) activity.getSystemService(Context.ACTIVITY_SERVICE);
        if (manager != null) manager.getMemoryInfo(memoryInfo);

        Debug.MemoryInfo debugMemory = new Debug.MemoryInfo();
        Debug.getMemoryInfo(debugMemory);

        float refreshRate = 60.0f;
        try {
            refreshRate = activity.getWindowManager().getDefaultDisplay().getRefreshRate();
        } catch (Throwable ignored) {
        }

        String thermal = "not available";
        if (Build.VERSION.SDK_INT >= 29) {
            try {
                PowerManager power = (PowerManager) activity.getSystemService(Context.POWER_SERVICE);
                if (power != null) thermal = thermalLabel(power.getCurrentThermalStatus());
            } catch (Throwable ignored) {
            }
        }

        StringBuilder out = new StringBuilder(640);
        out.append("DEVICE\n");
        out.append(Build.MANUFACTURER).append(' ').append(Build.MODEL)
            .append(" · Android ").append(Build.VERSION.RELEASE)
            .append(" (API ").append(Build.VERSION.SDK_INT).append(")\n");
        out.append("CPU cores: ").append(runtime.availableProcessors())
            .append(" · Display: ").append(String.format(Locale.US, "%.1f Hz", refreshRate)).append('\n');
        out.append("\nMEMORY\n");
        out.append("App heap: ").append(mb(heapUsed)).append(" used / ").append(mb(heapMax)).append(" max\n");
        out.append("App PSS: ").append(debugMemory.getTotalPss() / 1024).append(" MB\n");
        out.append("System available: ").append(mb(memoryInfo.availMem))
            .append(" / ").append(mb(memoryInfo.totalMem)).append(" MB\n");
        out.append("Low-memory condition: ").append(memoryInfo.lowMemory ? "YES" : "no").append('\n');
        out.append("\nTHERMAL\n");
        out.append("Thermal status: ").append(thermal).append('\n');
        out.append("\nFRAME PACING\n");
        out.append(sampleSummary == null ? "Not measured yet. Run the 8-second sample." : sampleSummary).append('\n');
        out.append("\nSCOPE\n");
        out.append("UI frame pacing only. This is not the editor GPU render loop, AI inference latency, or video-export FPS.\n");
        out.append("No project, layer, timeline, quality or account settings are changed by this diagnostic.\n");
        return out.toString();
    }

    private static String thermalLabel(int status) {
        switch (status) {
            case 0: return "NONE";
            case 1: return "LIGHT";
            case 2: return "MODERATE";
            case 3: return "SEVERE";
            case 4: return "CRITICAL";
            case 5: return "EMERGENCY";
            case 6: return "SHUTDOWN";
            default: return "UNKNOWN";
        }
    }

    private static String mb(long bytes) {
        return String.format(Locale.US, "%.0f", bytes / 1048576.0);
    }

    private static final class FrameSampler implements Choreographer.FrameCallback, Runnable {
        private final Activity activity;
        private final TextView output;
        private final Handler handler = new Handler(Looper.getMainLooper());
        private final ArrayList<Long> frameDeltas = new ArrayList<>();
        private long lastFrameNanos;
        private boolean running;
        private String sampleSummary;

        FrameSampler(Activity activity, TextView output) {
            this.activity = activity;
            this.output = output;
        }

        void start() {
            stop();
            frameDeltas.clear();
            lastFrameNanos = 0L;
            sampleSummary = null;
            running = true;
            output.setText(buildDeviceReport(activity, "Sampling for 8 seconds… keep this window visible."));
            Choreographer.getInstance().postFrameCallback(this);
            handler.postDelayed(this, 8000L);
        }

        @Override public void doFrame(long frameTimeNanos) {
            if (!running) return;
            if (lastFrameNanos != 0L) {
                long delta = frameTimeNanos - lastFrameNanos;
                if (delta > 0L && frameDeltas.size() < 1500) frameDeltas.add(delta);
            }
            lastFrameNanos = frameTimeNanos;
            Choreographer.getInstance().postFrameCallback(this);
        }

        @Override public void run() {
            finish();
        }

        void stop() {
            if (running) {
                running = false;
                Choreographer.getInstance().removeFrameCallback(this);
                handler.removeCallbacks(this);
            }
        }

        private void finish() {
            if (!running) return;
            stop();
            if (frameDeltas.size() < 8) {
                sampleSummary = "INCOMPLETE — only " + frameDeltas.size() + " intervals captured. Keep the screen awake and retry.";
            } else {
                ArrayList<Long> sorted = new ArrayList<>(frameDeltas);
                Collections.sort(sorted);
                double sum = 0.0;
                int jank = 0;
                int severe = 0;
                float refreshRate = 60.0f;
                try {
                    refreshRate = activity.getWindowManager().getDefaultDisplay().getRefreshRate();
                } catch (Throwable ignored) {
                }
                double expectedMs = 1000.0 / Math.max(1.0, refreshRate);
                for (Long delta : frameDeltas) {
                    double ms = delta / 1000000.0;
                    sum += ms;
                    if (ms > expectedMs * 1.5) jank++;
                    if (ms > expectedMs * 2.0) severe++;
                }
                double averageMs = sum / frameDeltas.size();
                double fps = averageMs > 0.0 ? 1000.0 / averageMs : 0.0;
                double p50 = sorted.get(sorted.size() / 2) / 1000000.0;
                double p95 = sorted.get(Math.min(sorted.size() - 1, (int) Math.ceil(sorted.size() * 0.95) - 1)) / 1000000.0;
                sampleSummary = String.format(Locale.US,
                    "Intervals: %d · Average: %.1f FPS · Mean frame: %.2f ms · p50: %.2f ms · p95: %.2f ms · Jank: %.1f%% · Severe: %.1f%%",
                    frameDeltas.size(), fps, averageMs, p50, p95,
                    100.0 * jank / frameDeltas.size(), 100.0 * severe / frameDeltas.size());
            }
            output.setText(buildDeviceReport(activity, sampleSummary));
        }

        String currentReport() {
            return buildDeviceReport(activity, sampleSummary);
        }
    }

    private static View moduleCard(
        final Activity activity,
        String index,
        String title,
        String firstLabel,
        String firstText,
        String secondLabel,
        String secondText,
        String actionLabel,
        View.OnClickListener action
    ) {
        LinearLayout card = new LinearLayout(activity);
        card.setOrientation(LinearLayout.VERTICAL);
        card.setPadding(dp(activity, 14), dp(activity, 13), dp(activity, 14), dp(activity, 13));
        card.setBackground(panel(SURFACE, dp(activity, 15), BORDER, dp(activity, 1)));

        TextView indexLabel = text(activity, index, 9, ACCENT, true);
        indexLabel.setLetterSpacing(0.11f);
        card.addView(indexLabel);

        TextView heading = text(activity, title, 18, TEXT, true);
        LinearLayout.LayoutParams headingParams = new LinearLayout.LayoutParams(-1, -2);
        headingParams.topMargin = dp(activity, 3);
        card.addView(heading, headingParams);

        addInfoBlock(activity, card, firstLabel, firstText, true);
        addInfoBlock(activity, card, secondLabel, secondText, false);

        TextView button = text(activity, actionLabel + "   ›", 12, 0xFF121722, true);
        button.setGravity(Gravity.CENTER);
        button.setPadding(dp(activity, 12), dp(activity, 11), dp(activity, 12), dp(activity, 11));
        button.setBackground(panel(ACCENT, dp(activity, 10), ACCENT, 0));
        button.setClickable(true);
        button.setFocusable(true);
        button.setOnClickListener(action);
        LinearLayout.LayoutParams buttonParams = new LinearLayout.LayoutParams(-1, -2);
        buttonParams.topMargin = dp(activity, 12);
        card.addView(button, buttonParams);

        LinearLayout.LayoutParams cardParams = new LinearLayout.LayoutParams(-1, -2);
        cardParams.bottomMargin = dp(activity, 10);
        card.setLayoutParams(cardParams);
        return card;
    }

    private static void addInfoBlock(Activity activity, LinearLayout card, String label, String body, boolean first) {
        TextView section = text(activity, label, 9, ACCENT, true);
        section.setLetterSpacing(0.08f);
        LinearLayout.LayoutParams sectionParams = new LinearLayout.LayoutParams(-1, -2);
        sectionParams.topMargin = dp(activity, first ? 10 : 9);
        card.addView(section, sectionParams);

        TextView detail = text(activity, body, 11, MUTED, false);
        detail.setLineSpacing(dp(activity, 2), 1.0f);
        LinearLayout.LayoutParams detailParams = new LinearLayout.LayoutParams(-1, -2);
        detailParams.topMargin = dp(activity, 3);
        card.addView(detail, detailParams);
    }

    private static void openNativeSuiteManager(Activity activity) {
        try {
            Class<?> actionClass = Class.forName("com.alluka.keyflawx.effects.loader.SuiteOnClick");
            Field instanceField = actionClass.getField("INSTANCE");
            Object instance = instanceField.get(null);
            Method action = actionClass.getMethod("f6rOkeW");
            action.invoke(instance);
        } catch (Throwable error) {
            Toast.makeText(activity, "Effect Suites is unavailable in this build.", Toast.LENGTH_LONG).show();
        }
    }

    private static void openRelightDownload(Activity activity) {
        try {
            Intent intent = new Intent(Intent.ACTION_VIEW, Uri.parse(RELIGHT_URL));
            intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
            activity.startActivity(intent);
            Toast.makeText(activity,
                "Downloaded file: Relight_Lite_Studio_1.0.0.kfplug. Install it in Settings → Plugins → Install from file.",
                Toast.LENGTH_LONG).show();
        } catch (Throwable error) {
            showRelightInstallGuide(activity);
        }
    }

    private static void showRelightInstallGuide(Activity activity) {
        final Dialog guide = new Dialog(activity);
        guide.requestWindowFeature(Window.FEATURE_NO_TITLE);
        LinearLayout panel = new LinearLayout(activity);
        panel.setOrientation(LinearLayout.VERTICAL);
        panel.setPadding(dp(activity, 20), dp(activity, 18), dp(activity, 20), dp(activity, 16));
        panel.setBackground(panel(BG, dp(activity, 18), BORDER, dp(activity, 1)));
        TextView title = text(activity, "Install Relight Lite", 19, TEXT, true);
        panel.addView(title);
        TextView instructions = text(activity,
            "1. Download Relight_Lite_Studio_1.0.0.kfplug from the project repository.\n\n2. Open Settings → Plugins → Install from file.\n\n3. Select the .kfplug file.\n\n4. Add Relight Lite from the Plugin shelf on an image or video layer.",
            12, MUTED, false);
        instructions.setLineSpacing(dp(activity, 3), 1.0f);
        LinearLayout.LayoutParams textParams = new LinearLayout.LayoutParams(-1, -2);
        textParams.topMargin = dp(activity, 10);
        panel.addView(instructions, textParams);
        TextView close = text(activity, "Done", 13, 0xFF121722, true);
        close.setGravity(Gravity.CENTER);
        close.setPadding(dp(activity, 12), dp(activity, 10), dp(activity, 12), dp(activity, 10));
        close.setBackground(panel(ACCENT, dp(activity, 10), ACCENT, 0));
        close.setOnClickListener(new View.OnClickListener() {
            @Override public void onClick(View view) { guide.dismiss(); }
        });
        LinearLayout.LayoutParams closeParams = new LinearLayout.LayoutParams(-1, -2);
        closeParams.topMargin = dp(activity, 15);
        panel.addView(close, closeParams);
        guide.setContentView(panel);
        Window window = guide.getWindow();
        if (window != null) window.setBackgroundDrawable(new ColorDrawable(Color.TRANSPARENT));
        guide.show();
    }

    private static TextView text(Activity activity, String value, int sp, int color, boolean bold) {
        TextView view = new TextView(activity);
        view.setText(value);
        view.setTextSize(sp);
        view.setTextColor(color);
        view.setTypeface(Typeface.create("sans-serif", bold ? Typeface.BOLD : Typeface.NORMAL));
        view.setIncludeFontPadding(true);
        return view;
    }

    private static GradientDrawable panel(int color, float radius, int strokeColor, int strokeWidth) {
        GradientDrawable drawable = new GradientDrawable();
        drawable.setColor(color);
        drawable.setCornerRadius(radius);
        if (strokeWidth > 0) drawable.setStroke(strokeWidth, strokeColor);
        return drawable;
    }

    private static int dp(Activity activity, int value) {
        return (int) (value * activity.getResources().getDisplayMetrics().density + 0.5f);
    }
}
