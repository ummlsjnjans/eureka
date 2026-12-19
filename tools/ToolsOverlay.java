package com.eureka.keytools;

import android.app.Activity;
import android.app.Dialog;
import android.content.DialogInterface;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.ColorDrawable;
import android.graphics.drawable.GradientDrawable;
import android.view.Gravity;
import android.view.View;
import android.view.Window;
import android.view.WindowManager;
import android.widget.LinearLayout;
import android.widget.TextView;
import android.widget.Toast;
import java.lang.ref.WeakReference;
import java.lang.reflect.Field;
import java.lang.reflect.Method;

/**
 * Compact Tools home. It exposes the real Effect Suites manager and keeps the
 * workspace itself non-destructive: merely opening Tools never touches layers
 * or the timeline.
 */
public final class ToolsOverlay {
    private static WeakReference<Activity> activityRef = new WeakReference<>(null);
    private static Dialog currentDialog;

    private static final int BG = 0xFF111318;
    private static final int SURFACE = 0xFF1B1F27;
    private static final int BORDER = 0xFF303641;
    private static final int TEXT = 0xFFF2F4F7;
    private static final int MUTED = 0xFF9AA3B1;
    private static final int ACCENT = 0xFF93A4F5;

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
        root.setPadding(dp(activity, 20), dp(activity, 20), dp(activity, 20), dp(activity, 16));
        root.setBackground(panel(BG, dp(activity, 22), BORDER, dp(activity, 1)));

        LinearLayout header = new LinearLayout(activity);
        header.setOrientation(LinearLayout.HORIZONTAL);
        header.setGravity(Gravity.CENTER_VERTICAL);

        TextView mark = text(activity, "FX", 13, ACCENT, true);
        mark.setGravity(Gravity.CENTER);
        mark.setBackground(panel(SURFACE, dp(activity, 13), BORDER, dp(activity, 1)));
        header.addView(mark, new LinearLayout.LayoutParams(dp(activity, 44), dp(activity, 44)));

        LinearLayout heading = new LinearLayout(activity);
        heading.setOrientation(LinearLayout.VERTICAL);
        heading.setPadding(dp(activity, 12), 0, 0, 0);
        TextView eyebrow = text(activity, "EDITOR WORKSPACE", 10, MUTED, true);
        eyebrow.setLetterSpacing(0.13f);
        TextView title = text(activity, "Tools", 25, TEXT, true);
        title.setPadding(0, dp(activity, 2), 0, 0);
        heading.addView(eyebrow);
        heading.addView(title);
        header.addView(heading, new LinearLayout.LayoutParams(0, -2, 1));

        TextView close = text(activity, "×", 25, TEXT, false);
        close.setGravity(Gravity.CENTER);
        close.setBackground(panel(SURFACE, dp(activity, 13), BORDER, dp(activity, 1)));
        close.setOnClickListener(new View.OnClickListener() {
            @Override public void onClick(View view) { dialog.dismiss(); }
        });
        header.addView(close, new LinearLayout.LayoutParams(dp(activity, 42), dp(activity, 42)));
        root.addView(header);

        TextView intro = text(activity,
            "A focused home for depth, cutout and effect workflows.", 13, MUTED, false);
        intro.setLineSpacing(dp(activity, 2), 1.0f);
        LinearLayout.LayoutParams introParams = new LinearLayout.LayoutParams(-1, -2);
        introParams.topMargin = dp(activity, 14);
        introParams.bottomMargin = dp(activity, 18);
        root.addView(intro, introParams);

        TextView section = text(activity, "EFFECTS", 10, MUTED, true);
        section.setLetterSpacing(0.14f);
        LinearLayout.LayoutParams sectionParams = new LinearLayout.LayoutParams(-1, -2);
        sectionParams.bottomMargin = dp(activity, 9);
        root.addView(section, sectionParams);

        LinearLayout feature = new LinearLayout(activity);
        feature.setOrientation(LinearLayout.VERTICAL);
        feature.setPadding(dp(activity, 15), dp(activity, 15), dp(activity, 15), dp(activity, 14));
        feature.setBackground(panel(SURFACE, dp(activity, 16), BORDER, dp(activity, 1)));

        LinearLayout featureTop = new LinearLayout(activity);
        featureTop.setOrientation(LinearLayout.HORIZONTAL);
        featureTop.setGravity(Gravity.CENTER_VERTICAL);
        TextView glyph = text(activity, "✦", 18, ACCENT, true);
        glyph.setGravity(Gravity.CENTER);
        featureTop.addView(glyph, new LinearLayout.LayoutParams(dp(activity, 30), dp(activity, 30)));
        TextView featureTitle = text(activity, "Effect Suites", 17, TEXT, true);
        LinearLayout.LayoutParams featureTitleParams = new LinearLayout.LayoutParams(0, -2, 1);
        featureTitleParams.leftMargin = dp(activity, 9);
        featureTop.addView(featureTitle, featureTitleParams);
        TextView packTag = text(activity, ".KFPACK", 9, ACCENT, true);
        packTag.setGravity(Gravity.CENTER);
        packTag.setPadding(dp(activity, 8), dp(activity, 5), dp(activity, 8), dp(activity, 5));
        packTag.setBackground(panel(0x22333F70, dp(activity, 8), 0x55333F70, dp(activity, 1)));
        featureTop.addView(packTag);
        feature.addView(featureTop);

        TextView detail = text(activity,
            "Import and manage custom .kfpack effects. Apply a chosen effect to a layer from the editor.",
            12, MUTED, false);
        detail.setLineSpacing(dp(activity, 3), 1.0f);
        LinearLayout.LayoutParams detailParams = new LinearLayout.LayoutParams(-1, -2);
        detailParams.topMargin = dp(activity, 10);
        detailParams.bottomMargin = dp(activity, 14);
        feature.addView(detail, detailParams);

        TextView manage = text(activity, "Manage effect suites     ›", 13, 0xFF10131B, true);
        manage.setGravity(Gravity.CENTER);
        manage.setBackground(panel(ACCENT, dp(activity, 11), ACCENT, 0));
        manage.setPadding(dp(activity, 12), dp(activity, 12), dp(activity, 12), dp(activity, 12));
        manage.setClickable(true);
        manage.setFocusable(true);
        manage.setOnClickListener(new View.OnClickListener() {
            @Override public void onClick(View view) {
                dialog.dismiss();
                openNativeSuiteManager(activity);
            }
        });
        feature.addView(manage);
        root.addView(feature);

        LinearLayout footer = new LinearLayout(activity);
        footer.setOrientation(LinearLayout.VERTICAL);
        View line = new View(activity);
        line.setBackgroundColor(BORDER);
        LinearLayout.LayoutParams lineParams = new LinearLayout.LayoutParams(-1, dp(activity, 1));
        lineParams.topMargin = dp(activity, 18);
        lineParams.bottomMargin = dp(activity, 12);
        footer.addView(line, lineParams);
        TextView note = text(activity,
            "Tools opens separately. Your current project and timeline are left unchanged.",
            10, MUTED, false);
        note.setGravity(Gravity.CENTER);
        footer.addView(note);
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
            attrs.dimAmount = 0.62f;
            window.setAttributes(attrs);
        }
        dialog.show();
        if (window != null) {
            int width = Math.min(activity.getResources().getDisplayMetrics().widthPixels - dp(activity, 28), dp(activity, 520));
            window.setLayout(Math.max(width, dp(activity, 280)), WindowManager.LayoutParams.WRAP_CONTENT);
        }
    }

    /** Uses the app's existing, verified Effect Suites action instead of a guessed screen API. */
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
