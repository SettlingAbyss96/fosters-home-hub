package android.app;

import android.content.Context;
import android.content.Intent;
import android.os.IBinder;

public abstract class Service extends Context {
    public static final int START_NOT_STICKY = 2;

    public int onStartCommand(Intent intent, int flags, int startId) {
        throw new RuntimeException("stub");
    }

    public final void startForeground(int id, Notification notification) {
        throw new RuntimeException("stub");
    }

    public final void stopSelf() {
        throw new RuntimeException("stub");
    }

    public abstract IBinder onBind(Intent intent);
}
