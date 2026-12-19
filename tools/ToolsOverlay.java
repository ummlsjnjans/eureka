package com.eureka.keytools;

import android.app.Activity;
import android.app.Dialog;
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
            "Depth Anything V2 Small is used for the Detailed model. It gives a stronger relative-depth map than the old detailed model; it does not measure real-world metres.",
            "VIDEO PREVIEW  ·  REALTIME",
            "Keep Realtime selected while editing video. The existing 256 × 256 fast model stays in place, and the editor can reuse depth when nearby frames are almost identical. Detailed depth on every frame can reduce playback speed on Mali-G52.",
            "Open depth / cutout effects",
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

        scroll.addView(stack);
        root.addView(scroll, new LinearLayout.LayoutParams(-1, 0, 1));

        View separator = new View(activity);
        separator.setBackgroundColor(BORDER);
        LinearLayout.LayoutParams separatorParams = new LinearLayout.LayoutParams(-1, dp(activity, 1));
        separatorParams.topMargin = dp(activity, 13);
        separatorParams.bottomMargin = dp(activity, 9);
        root.addView(separator, separatorParams);

        TextView footer = text(activity,
            "Opening Tools does not add a frame, create a layer or change your timeline. Rendering starts only after you apply an effect.",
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
            "1. Download Relight_Lite_Studio_1.0.0.kfplug from the project repository.\\n\\n2. Open Settings → Plugins → Install from file.\\n\\n3. Select the .kfplug file.\\n\\n4. Add Relight Lite from the Plugin shelf on an image or video layer.",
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
