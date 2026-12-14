# The Hub 500 under Linux

What this box actually is once Windows is gone, measured on my unit (model `10V50000US`, BIOS
`M23KT31A`) with Debian 13. Lenovo stopped developing for the Hub 500 in October 2025, so nobody is
coming to fix the firmware. Whatever it does now, it does forever.

| | |
|---|---|
| **CPU** | Intel Core i5-7500T, 4 cores, 2.7 to 3.3 GHz, VT-x on |
| **RAM** | 2 × 4 GB DDR4-2400 SO-DIMM, both slots full |
| **SSD** | Samsung PM961 128 GB NVMe |
| **Display** | 11.6" 1920 × 1080, Synaptics `SYNA7508` touch on I2C |
| **Audio** | Lenovo "USB Audio" `17ef:a017`: stereo speakers, 2-mic array, LED ring |
| **HDMI in** | Lenovo UVC capture `17ef:7219`, with its own stereo audio input |
| **Network** | Intel I219-LM gigabit (`enp0s31f6`), Intel 8265 Wi-Fi and Bluetooth |
| **Firmware** | UEFI, Secure Boot on |

## The quirks

- Touch works on Debian's stock kernel. Home Assistant OS doesn't ship those drivers, which is the
  main reason HAOS runs in a VM here instead of on the bare metal
- WirePlumber can pick the HDMI capture card as the default mic and record silence, so I'd pin the
  mic by name
- The speaker DSP ignores USB volume requests, so volume is software only. The LED ring is a HID
  interface on the same USB device and only does white, green and red
- The USB audio device's consumer-control HID claims to be a pointer, so any compositor draws a mouse
  cursor that touch never moves. A udev rule sets `LIBINPUT_IGNORE_DEVICE` on it
- There's no `/sys/class/backlight`. The panel takes DDC/CI on `/dev/i2c-5` once `i2c-dev` is loaded,
  though the bus number isn't promised to stay put, so code looks it up. Brightness is VCP `0x10`, 0
  to 100. Power is VCP `0xD6`, where 4 is standby and 1 brings it back in about 0.6 s
- The PIR is an IIO device called `prox`, and it reads a constant 0 until a sampling rate is written.
  On mine that write took 10.2 s, the first read 20.7 s, and every read after that about 0.1 s
- There's no light sensor, so no phone-style auto brightness

## The mics

There's no echo cancellation on the mic stream. PipeWire's WebRTC echo canceller does it in software,
about 47 dB of it, and since the speaker and the mics share one USB clock there's no drift between
them to fight.

And they're quiet. Talking normally from 3 to 4 m, speech peaks at -50 to -55 dBFS over a floor of
about -70, with the `Mic` capture control already at its maximum. After the echo canceller and its
gain, `hub_mic` has my voice around -42 dBFS over a floor near -89, which the wake word and speech to
text are happy with ([voice.md](voice.md)).

## Sources

- [jethac/thinksmart-hub-hal](https://github.com/jethac/thinksmart-hub-hal): Debian 13 support
  library, and the best map of the weird parts
- [Radeon24/lnxlink-thinksmart-hub-500](https://github.com/Radeon24/lnxlink-thinksmart-hub-500):
  LED ring, brightness, volume and presence as Home Assistant entities over MQTT
- [Home Assistant community thread on the Hub 500](https://community.home-assistant.io/t/lenovo-thinksmart-hub-500/916239):
  the HAOS touch problem and the custom kernel workaround
