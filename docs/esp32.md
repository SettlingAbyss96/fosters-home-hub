# ESP32 sensor nodes

*Level 2. What each node is for, what goes in it, and how it gets from `esphome/` onto the wall.*

The good commercial room sensors (Apollo's MSR-2, the Everything Presence Lite) are $35 to $40, and
they're an ESP32 running ESPHome around the same Hi-Link radar chips you can buy on their own for $3
to $6. Build it and a room node comes out at around $12 to $20, so I can put a sensor everywhere one
would answer something, instead of rationing them.

## The nodes

| Node | Parts | Roughly | Answers |
|---|---|---|---|
| `window-light` | XIAO C6, VEML7700 | $8 | how much daylight the windows let in |
| `living-sense` | XIAO C6, LD2410C radar, SHT40, VEML7700 at eye level | $18 | someone on the couch, the evening light at the eye |
| `bedroom-sense` | the same | $18 | in bed or not, someone at the desk, the light and air where you sleep |
| `bathroom-sense` | XIAO C6, LD2410C, SHT40 | $14 | someone in there, a shower by the humidity |
| `path-light` | XIAO C6, AM312 PIR, half a metre of WS2812B | $10 | a dim amber floor light from bed to bathroom at night |

The board is Seeed's XIAO ESP32-C6, about $5, with Bluetooth good enough to make every room node a
proxy. Its two quirks, the antenna switch and 4 MB of flash where the generic C6 definition assumes 8,
are handled in `esphome/common/xiao-c6.yaml`. A room node fills 83% of the space a firmware gets and
nearly all of that is the Bluetooth proxy, so that's the first thing to drop if one ever needs more.

The radar is the LD2410C because it sees people sitting still, and the light sensor is a VEML7700
because the usual BH1750 tops out at 65,535 lux and a sunny window will pin it. `bedroom-sense` has a
distance band for "at the desk" ("Desk from" and "Desk to"), both 0 until you sit there and read the
distance off it.

### Wiring

| Part | Pins, the same on every XIAO |
|---|---|
| VEML7700 and SHT40 (I2C, 0x10 and 0x44) | SDA on D4 (GPIO22), SCL on D5 (GPIO23) |
| LD2410C (UART) | its RX on D6 (GPIO16), its TX on D7 (GPIO17), 5 V from the 5V pin |
| Path light | strip data on D2 (GPIO2) through a 330 ohm resistor, PIR on D1 (GPIO1) |

### The path light decides for itself

It asks Home Assistant whether the house is in Night, falls back to the clock (10 PM to 7 AM) if it
can't, and on movement it puts the strip on at 4% amber, off again a minute and a half after the
movement stops. A night light that needs Home Assistant up to work is a night light that fails on the
night of a power cut, which is exactly when you need one.

## Building and flashing

ESPHome lives on the Hub (`host/78-esphome.sh`), pinned to 2026.9.1, and the Hub does the compiling.
The secrets stay there in `/opt/ha-hub/esphome/secrets.yaml`. The script makes the API key and the
update password the first time, and the Wi-Fi name and password are yours to put in.

```bash
tools/esphome.sh config            # check every node's YAML, builds nothing
tools/esphome.sh bin path-light    # build it, copy the image to esphome/build/
tools/esphome.sh run path-light    # after the first flash: build and update over Wi-Fi
tools/esphome.sh logs path-light   # its log, live
```

The first flash is over USB-C from your computer: `bin` drops `esphome/build/<node>.factory.bin`, and
[web.esphome.io](https://web.esphome.io) in Chrome or Edge installs it. Then Home Assistant finds the
node on its own and asks for the API key, which is the `api_key` line in the secrets file.

## What I'd like to build next

Printed enclosures, with the SHT40 kept out of the board's own heat, and a node with a small speaker
in the bedroom so the alarm doesn't depend on Home Assistant either. The vent probe, the CO2 sensor
and the blind node are in [ideas.md](ideas.md).
