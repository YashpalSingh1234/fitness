package org.fit60.fit60;

import android.Manifest;
import android.app.AlarmManager;
import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.os.Build;
import android.util.Log;
import java.util.Calendar;
import java.util.Locale;
import org.json.JSONArray;
import org.json.JSONObject;

public final class ReminderReceiver extends BroadcastReceiver {
    private static final String PREFS = "fit60_reminders";
    private static final String ALARM = "org.fit60.fit60.REMINDER";
    private static final String CHANNEL = "fit60_training";
    private static final String[] KINDS = {"morning", "evening", "water", "sleep", "measurement", "recovery"};

    public static void update(Context context, String config) {
        context.getSharedPreferences(PREFS, Context.MODE_PRIVATE).edit().putString("config", config).apply();
        schedule(context, config);
    }

    private static PendingIntent alarmIntent(Context context, int index) {
        Intent intent = new Intent(context, ReminderReceiver.class);
        intent.setAction(ALARM);
        intent.putExtra("index", index);
        return PendingIntent.getBroadcast(context, index, intent,
                PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);
    }

    private static long next(JSONObject reminder, long now) throws Exception {
        String[] time = reminder.getString("time").split(":");
        JSONArray days = reminder.getJSONArray("days");
        for (int i = 0; i < days.length(); i++) {
            String[] date = days.getString(i).split("-");
            Calendar calendar = Calendar.getInstance();
            calendar.clear();
            calendar.set(Integer.parseInt(date[0]), Integer.parseInt(date[1]) - 1,
                    Integer.parseInt(date[2]), Integer.parseInt(time[0]), Integer.parseInt(time[1]), 0);
            long instant = calendar.getTimeInMillis();
            if (instant > now) {
                return instant;
            }
        }
        return -1;
    }

    private static void schedule(Context context, String config) {
        try {
            JSONObject rules = new JSONObject(config);
            AlarmManager alarms = (AlarmManager) context.getSystemService(Context.ALARM_SERVICE);
            long now = System.currentTimeMillis();
            for (int i = 0; i < KINDS.length; i++) {
                scheduleOne(context, alarms, rules.optJSONObject(KINDS[i]), i, now);
            }
        } catch (Exception error) {
            Log.e("FIT60", "Unable to schedule reminders", error);
        }
    }

    private static void scheduleOne(Context context, AlarmManager manager, JSONObject reminder,
                                    int index, long now) throws Exception {
        PendingIntent pending = alarmIntent(context, index);
        long instant = reminder == null ? -1 : next(reminder, now);
        if (instant > 0) {
            manager.setAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, instant, pending);
        } else {
            manager.cancel(pending);
        }
    }

    @Override
    public void onReceive(Context context, Intent intent) {
        String config = context.getSharedPreferences(PREFS, Context.MODE_PRIVATE).getString("config", "{}");
        if (ALARM.equals(intent.getAction())) {
            int index = intent.getIntExtra("index", -1);
            if (index >= 0 && index < KINDS.length) {
                try {
                    JSONObject reminder = new JSONObject(config).optJSONObject(KINDS[index]);
                    if (reminder != null && validToday(reminder)) {
                        notifyUser(context, index, reminder.getString("title"));
                    }
                    AlarmManager alarms = (AlarmManager) context.getSystemService(Context.ALARM_SERVICE);
                    scheduleOne(context, alarms, reminder, index, System.currentTimeMillis());
                } catch (Exception error) {
                    Log.e("FIT60", "Unable to show reminder", error);
                }
            }
        } else {
            schedule(context, config);
        }
    }

    private static boolean validToday(JSONObject reminder) throws Exception {
        Calendar now = Calendar.getInstance();
        String today = String.format(Locale.ROOT, "%04d-%02d-%02d",
                now.get(Calendar.YEAR), now.get(Calendar.MONTH) + 1, now.get(Calendar.DAY_OF_MONTH));
        JSONArray days = reminder.getJSONArray("days");
        for (int i = 0; i < days.length(); i++) {
            if (today.equals(days.getString(i))) {
                return true;
            }
        }
        return false;
    }

    private static void notifyUser(Context context, int index, String title) {
        if (Build.VERSION.SDK_INT >= 33
                && context.checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED) {
            return;
        }
        NotificationManager notifications = (NotificationManager) context.getSystemService(Context.NOTIFICATION_SERVICE);
        if (Build.VERSION.SDK_INT >= 26) {
            notifications.createNotificationChannel(new NotificationChannel(
                    CHANNEL, "FIT60 reminders", NotificationManager.IMPORTANCE_DEFAULT));
        }
        Intent launch = context.getPackageManager().getLaunchIntentForPackage(context.getPackageName());
        if (launch == null) {
            return;
        }
        PendingIntent open = PendingIntent.getActivity(context, 10, launch, PendingIntent.FLAG_IMMUTABLE);
        Notification.Builder message = Build.VERSION.SDK_INT >= 26
                ? new Notification.Builder(context, CHANNEL) : new Notification.Builder(context);
        int icon = context.getResources().getIdentifier("ic_fit60_notification", "drawable", context.getPackageName());
        message.setSmallIcon(icon == 0 ? android.R.drawable.ic_popup_reminder : icon)
                .setContentTitle(title).setContentText("FIT60 - The Comeback").setContentIntent(open)
                .setAutoCancel(true).setVisibility(Notification.VISIBILITY_PRIVATE);
        if (Build.VERSION.SDK_INT < 26) {
            message.setDefaults(Notification.DEFAULT_SOUND);
        }
        notifications.notify(index, message.build());
    }
}
