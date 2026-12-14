package home.hub.soundcheck;

/** The test signal, plain Java so it can be checked against tools/sound_check.py off the TV. An
 *  exponential sweep (Farina): the same time in every octave, and what a speaker distorts lands
 *  ahead of the impulse when it's undone, where it can be cut off */
final class Sweep {
    static final int RATE = 48000;
    static final double LOW = 20, HIGH = 20000;

    static double[] make(double seconds) {
        int n = (int) Math.round(seconds * RATE);
        double[] out = new double[n];
        double k = Math.log(HIGH / LOW);
        int in = RATE / 20, tail = RATE / 100;   // 50 ms in and 10 ms out, so it doesn't click
        for (int i = 0; i < n; i++) {
            double x = Math.sin(2 * Math.PI * LOW * seconds / k * (Math.exp(k * i / n) - 1));
            if (i < in) x *= 0.5 - 0.5 * Math.cos(Math.PI * i / in);
            if (n - 1 - i < tail) x *= 0.5 - 0.5 * Math.cos(Math.PI * (n - 1 - i) / tail);
            out[i] = x;
        }
        return out;
    }

    /** Prints a sweep, one sample in every `step`, for the comparison */
    public static void main(String[] a) {
        double[] s = make(Double.parseDouble(a[0]));
        int step = Integer.parseInt(a[1]);
        for (int i = 0; i < s.length; i += step) System.out.println(s[i]);
    }
}
