package com.eureka.keytools;

import android.app.Activity;
import android.app.Dialog;
import android.content.DialogInterface;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.graphics.drawable.ColorDrawable;
import android.view.Gravity;
import android.view.View;
import android.view.Window;
import android.view.WindowManager;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;
import java.lang.ref.WeakReference;

/** Standalone, non-destructive Tools workspace. It does not touch editor layers. */
public final class ToolsOverlay {
    private static WeakReference<Activity> activityRef = new WeakReference<>(null);
    private static Dialog currentDialog;
    private ToolsOverlay() {}

    public static void attach(Activity activity) {
        if (activity != null && !activity.isFinishing()) activityRef = new WeakReference<>(activity);
    }

    public static void show() {
        final Activity activity = activityRef.get();
        if (activity == null || activity.isFinishing()) return;
        if (android.os.Build.VERSION.SDK_INT >= 17 && activity.isDestroyed()) return;
        activity.runOnUiThread(new Runnable() {
            @Override public void run() { showOnUiThread(activity); }
        });
    }

    private static void showOnUiThread(Activity activity) {
        if (activity.isFinishing()) return;
        if (currentDialog != null && currentDialog.isShowing()) currentDialog.dismiss();

        final Dialog dialog = new Dialog(activity);
        currentDialog = dialog;
        dialog.requestWindowFeature(Window.FEATURE_NO_TITLE);
        LinearLayout root = new LinearLayout(activity);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setPadding(dp(activity,18),dp(activity,18),dp(activity,18),dp(activity,14));
        root.setBackground(roundRect(0xFF111722,dp(activity,22),0xFF293344,dp(activity,1)));

        LinearLayout header = new LinearLayout(activity);
        header.setOrientation(LinearLayout.HORIZONTAL);
        header.setGravity(Gravity.CENTER_VERTICAL);
        LinearLayout heading = new LinearLayout(activity);
        heading.setOrientation(LinearLayout.VERTICAL);
        TextView eyebrow = text(activity,"EDITOR WORKSPACE",10,0xFF8EA7FF,true);
        eyebrow.setLetterSpacing(0.12f);
        TextView title = text(activity,"Tools",27,0xFFF4F6FC,true);
        heading.addView(eyebrow);
        heading.addView(title);
        header.addView(heading,new LinearLayout.LayoutParams(0,-2,1));
        TextView close = text(activity,"✕",18,0xFFE6EAF2,true);
        close.setGravity(Gravity.CENTER);
        close.setBackground(roundRect(0xFF252E3D,dp(activity,12),0xFF39465A,dp(activity,1)));
        close.setOnClickListener(new View.OnClickListener() {
            @Override public void onClick(View view) { dialog.dismiss(); }
        });
        header.addView(close,new LinearLayout.LayoutParams(dp(activity,42),dp(activity,42)));
        root.addView(header);

        TextView intro = text(activity,
            "A separate home for editing utilities. Opening Tools does not add a frame, create a layer, or change your timeline.",
            13,0xFFB5C0D0,false);
        intro.setLineSpacing(dp(activity,3),1.0f);
        LinearLayout.LayoutParams introParams = new LinearLayout.LayoutParams(-1,-2);
        introParams.topMargin=dp(activity,10);
        introParams.bottomMargin=dp(activity,16);
        root.addView(intro,introParams);

        ScrollView scroll = new ScrollView(activity);
        LinearLayout content = new LinearLayout(activity);
        content.setOrientation(LinearLayout.VERTICAL);
        TextView section = text(activity,"TOOL MODULES",11,0xFF8798B3,true);
        section.setLetterSpacing(0.10f);
        LinearLayout.LayoutParams sectionParams = new LinearLayout.LayoutParams(-1,-2);
        sectionParams.bottomMargin=dp(activity,10);
        content.addView(section,sectionParams);

        String[][] modules = new String[][] {
            {"Layer & Transform","Align, crop, position and arrange layers."},
            {"Animation","Keyframe helpers, easing and motion controls."},
            {"Color & Visual","Color utilities, guides and composition aids."},
            {"Timeline","Timing helpers and timeline cleanup."},
            {"Project","Project inspection and organization."},
            {"Export","Output checks and export utilities."}
        };
        for (int i=0;i<modules.length;i+=2) {
            LinearLayout row = new LinearLayout(activity);
            row.setOrientation(LinearLayout.HORIZONTAL);
            row.setGravity(Gravity.TOP);
            row.addView(moduleCard(activity,modules[i][0],modules[i][1]),
                new LinearLayout.LayoutParams(0,dp(activity,118),1));
            row.addView(new View(activity),new LinearLayout.LayoutParams(dp(activity,10),1));
            row.addView(moduleCard(activity,modules[i+1][0],modules[i+1][1]),
                new LinearLayout.LayoutParams(0,dp(activity,118),1));
            LinearLayout.LayoutParams rowParams = new LinearLayout.LayoutParams(-1,-2);
            rowParams.bottomMargin=dp(activity,10);
            content.addView(row,rowParams);
        }
        scroll.addView(content);
        root.addView(scroll,new LinearLayout.LayoutParams(-1,0,1));

        TextView status = text(activity,
            "WORKSPACE CONNECTED  •  MODULE ACTIONS ARE NOT WIRED YET",
            10,0xFF9FB0C9,true);
        status.setGravity(Gravity.CENTER);
        status.setPadding(dp(activity,10),dp(activity,12),dp(activity,10),dp(activity,4));
        root.addView(status);

        dialog.setContentView(root);
        dialog.setCancelable(true);
        final Window window = dialog.getWindow();
        if (window != null) {
            window.setBackgroundDrawable(new ColorDrawable(Color.TRANSPARENT));
            window.addFlags(WindowManager.LayoutParams.FLAG_DIM_BEHIND);
            WindowManager.LayoutParams attributes = window.getAttributes();
            attributes.dimAmount=0.68f;
            window.setAttributes(attributes);
        }
        dialog.setOnDismissListener(new DialogInterface.OnDismissListener() {
            @Override public void onDismiss(DialogInterface ignored) {
                if (currentDialog==dialog) currentDialog=null;
            }
        });
        dialog.show();
        if (window != null) {
            int width=Math.min(activity.getResources().getDisplayMetrics().widthPixels-dp(activity,24),dp(activity,560));
            int height=(int)(activity.getResources().getDisplayMetrics().heightPixels*0.86f);
            window.setLayout(Math.max(width,dp(activity,280)),height);
        }
    }

    private static View moduleCard(Activity activity,String name,String description) {
        LinearLayout card=new LinearLayout(activity);
        card.setOrientation(LinearLayout.VERTICAL);
        card.setPadding(dp(activity,12),dp(activity,12),dp(activity,12),dp(activity,10));
        card.setBackground(roundRect(0xFF1A2432,dp(activity,15),0xFF34435A,dp(activity,1)));
        TextView status=text(activity,"MODULE SLOT",9,0xFF8EA7FF,true);
        status.setLetterSpacing(0.08f);
        TextView heading=text(activity,name,14,0xFFF0F3FA,true);
        heading.setPadding(0,dp(activity,5),0,dp(activity,3));
        TextView detail=text(activity,description,11,0xFFAAB6C8,false);
        detail.setLineSpacing(dp(activity,2),1.0f);
        card.addView(status);
        card.addView(heading);
        card.addView(detail);
        return card;
    }

    private static TextView text(Activity activity,String value,int sp,int color,boolean bold) {
        TextView view=new TextView(activity);
        view.setText(value);
        view.setTextSize(sp);
        view.setTextColor(color);
        view.setTypeface(Typeface.create("sans-serif",bold?Typeface.BOLD:Typeface.NORMAL));
        view.setIncludeFontPadding(true);
        return view;
    }

    private static GradientDrawable roundRect(int color,float radius,int strokeColor,int strokeWidth) {
        GradientDrawable drawable=new GradientDrawable();
        drawable.setColor(color);
        drawable.setCornerRadius(radius);
        if (strokeWidth>0) drawable.setStroke(strokeWidth,strokeColor);
        return drawable;
    }

    private static int dp(Activity activity,int value) {
        return (int)(value*activity.getResources().getDisplayMetrics().density+0.5f);
    }
}