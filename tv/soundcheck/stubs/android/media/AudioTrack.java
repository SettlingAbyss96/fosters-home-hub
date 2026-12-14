package android.media;

public class AudioTrack {
    public static int getMinBufferSize(int rate, int mask, int encoding) {
        throw new RuntimeException("stub");
    }

    public void play() {
        throw new RuntimeException("stub");
    }

    public int write(short[] data, int offset, int size) {
        throw new RuntimeException("stub");
    }

    public AudioDeviceInfo getRoutedDevice() {
        throw new RuntimeException("stub");
    }

    public int getUnderrunCount() {
        throw new RuntimeException("stub");
    }

    public void release() {
        throw new RuntimeException("stub");
    }

    public static class Builder {
        public Builder setAudioFormat(AudioFormat format) {
            throw new RuntimeException("stub");
        }

        public Builder setAudioAttributes(AudioAttributes attributes) {
            throw new RuntimeException("stub");
        }

        public Builder setBufferSizeInBytes(int bytes) {
            throw new RuntimeException("stub");
        }

        public AudioTrack build() {
            throw new RuntimeException("stub");
        }
    }
}
