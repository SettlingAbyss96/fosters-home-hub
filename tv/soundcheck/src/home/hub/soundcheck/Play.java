package home.hub.soundcheck;

import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.Service;
import android.content.Intent;
import android.media.AudioAttributes;
import android.media.AudioDeviceInfo;
import android.media.AudioFormat;
import android.media.AudioTrack;
import android.os.IBinder;
import android.util.Log;

/** One sweep per speaker as 5.1 PCM, in one unbroken stream, so the gaps between them are exact and
 *  the recording says how far apart the speakers arrive. tools/sound_check.py sends:
 *    id      one per run: Home Assistant's ADB can send a command twice, and only the first plays
 *    order   the speakers, comma separated (FL,FR,C,LFE,SL,SR)
 *    seconds, gap, lead   the sweep, the quiet after it, and the quiet at the start that gives the
 *                         soundbar time to notice the format changed
 *    level   dB below full scale, never louder than LOUDEST
 *    silent  everything but the sound, for checking the path */
public class Play extends Service {
    static final String TAG = "SOUNDCHECK";
    static final String[] SPEAKERS = {"FL", "FR", "C", "LFE", "SL", "SR"};   // the order in a 5.1 frame
    static final double LOUDEST = -12;
    private static String last = "";

    @Override
    public int onStartCommand(Intent intent, int flags, int startId) {
        NotificationManager manager = (NotificationManager) getSystemService("notification");
        manager.createNotificationChannel(new NotificationChannel("check", "Sound check", 2));
        startForeground(1, new Notification.Builder(this, "check")
                .setSmallIcon(android.R.drawable.ic_media_play).setContentTitle("Sound check").build());
        final String id = intent == null ? null : intent.getStringExtra("id");
        synchronized (Play.class) {
            if (id == null || id.equals(last)) {
                Log.i(TAG, "already had " + id);
                return START_NOT_STICKY;
            }
            last = id;
        }
        new Thread(() -> {
            try {
                play(id, intent);
            } catch (Throwable t) {
                Log.i(TAG, "failed " + id + " " + t);
            }
            stopSelf();
        }).start();
        return START_NOT_STICKY;
    }

    private static double number(Intent intent, String name, double otherwise) {
        String s = intent.getStringExtra(name);
        return s == null ? otherwise : Double.parseDouble(s);
    }

    private static int speaker(String name) {
        for (int i = 0; i < SPEAKERS.length; i++) if (SPEAKERS[i].equals(name)) return i;
        throw new IllegalArgumentException("no speaker called " + name);
    }

    private void play(String id, Intent intent) throws Exception {
        String order = intent.getStringExtra("order");
        String[] names = (order == null ? "FL,FR,C,LFE,SL,SR" : order).split(",");
        int[] slots = new int[names.length];
        for (int i = 0; i < names.length; i++) slots[i] = speaker(names[i]);
        double level = Math.min(LOUDEST, number(intent, "level", -30));
        double loud = "1".equals(intent.getStringExtra("silent")) ? 0 : 32767 * Math.pow(10, level / 20);
        double[] sweep = Sweep.make(number(intent, "seconds", 5));
        int gap = (int) Math.round(number(intent, "gap", 2) * Sweep.RATE);
        int lead = (int) Math.round(number(intent, "lead", 3) * Sweep.RATE);

        AudioFormat format = new AudioFormat.Builder().setEncoding(2).setSampleRate(Sweep.RATE)
                .setChannelMask(0xfc).build();   // 16-bit PCM, 5.1
        AudioAttributes attributes = new AudioAttributes.Builder().setUsage(1).setContentType(3).build();
        int buffer = 4 * AudioTrack.getMinBufferSize(Sweep.RATE, 0xfc, 2);
        AudioTrack track = new AudioTrack.Builder().setAudioFormat(format).setAudioAttributes(attributes)
                .setBufferSizeInBytes(buffer).build();
        try {
            track.play();
            write(track, null, 0, lead, 0);
            AudioDeviceInfo device = track.getRoutedDevice();
            Log.i(TAG, "playing " + id + " level=" + level + " device=" + (device == null ? "?" : device.getType()));
            for (int slot : slots) {
                write(track, sweep, slot, sweep.length, loud);
                write(track, null, 0, gap, 0);
            }
            write(track, null, 0, Sweep.RATE, 0);   // push the last of it out of the buffer
            Log.i(TAG, "done " + id + " underruns=" + track.getUnderrunCount());
        } finally {
            track.release();
        }
    }

    private static void write(AudioTrack track, double[] sound, int slot, int frames, double loud) {
        short[] block = new short[6 * 4096];
        for (int at = 0; at < frames; at += 4096) {
            int n = Math.min(4096, frames - at);
            java.util.Arrays.fill(block, (short) 0);
            if (sound != null) {
                for (int i = 0; i < n; i++) block[6 * i + slot] = (short) Math.round(sound[at + i] * loud);
            }
            int wrote = track.write(block, 0, 6 * n);
            if (wrote != 6 * n) throw new IllegalStateException("the TV took " + wrote + " of " + 6 * n);
        }
    }

    @Override
    public IBinder onBind(Intent intent) {
        return null;
    }
}
