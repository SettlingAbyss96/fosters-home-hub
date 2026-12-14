# How it fits together

Everything runs on one retired conference-room console on a counter. That was the point and it's
also the risk, so most of this page is about where the lines are drawn inside it, and which parts
can fail without taking the rest with them.

## Debian on the metal, Home Assistant in a VM

Debian runs on the metal because it's what drives the touchscreen (I2C touch on the stock kernel),
the USB audio and the panel's DDC brightness. Home Assistant OS runs in a VM (3 vCPUs, 3 GB with a
fourth held back by the balloon) on a bridge, `br0`, with its own address, so it keeps its app store
and its backups and looks like any other Home Assistant on the network. The two talk over the LAN
like strangers would, so either side can be rebuilt without the other noticing.

The speech engines live on the Debian side because that's where the spare CPU and memory are, and
the digest and the journal do too, since Home Assistant OS has nowhere to keep a service of your own
running. Each is fenced with nftables so only the VM's MAC and the Hub itself can reach its port.

| Service | Where | Port | What |
|---|---|---|---|
| `linux-voice-assistant` | Hub, user service | 6053 | the satellite: wake word, Smart Turn, pre-roll ([voice.md](voice.md)) |
| `parakeet-wyoming` | Hub | 10310 | speech to text |
| `kokoro-wyoming` | Hub | 10210 | text to speech |
| `hub-digest` | Hub | 10230 | what the welcome home talks about ([routines.md](routines.md)) |
| `hub-journal` | Hub | 10231 | where you stayed, the question after the welcome home, trips ([journal.md](journal.md)) |
| `hub-screen`, `hub-stats` | Hub | MQTT | panel power and brightness, the PIR, CPU and temperatures |
| `hub-ring` | Hub | local websocket | the LED ring follows the satellite |
| Home Assistant, Mosquitto, Matter Server | VM | 80, 1883 | the house |

Devices come in local first, cloud where there's no choice, and nothing time-critical depends on the
cloud ones. [devices.md](devices.md) has the list.

## How fast each loop runs

The same house runs control loops at very different speeds, and keeping them apart is half of what
makes it manageable. Each layer treats the one below as instant and the one above as constant, and a
faster loop never waits on a slower one:

| Time scale | Loop | Decides |
|---|---|---|
| 32 ms | Silero and Smart Turn in the satellite | is this the end of the sentence |
| about 1 s | the gate and the by-hand detector | may this light change, was that a person |
| 1 min | the asleep filter, the occupancy tick, reminders | what's true about the person right now |
| 1 min | the light curve, and the blend into a new look | how bright and how warm the lamps are |
| minutes to hours | the house mode | what the house is doing |

## Deploying a change

This repo and your house folder are the truth. Nothing gets edited in Home Assistant's UI and left
there, because the next deploy puts it back.

```mermaid
flowchart LR
    R[This repo] -->|bench build| B[Test bench<br/>on the Hub]
    R --> D[tools/build.py]
    F[Your house folder] --> D
    B -->|all pass| A[tools/ha-apps.sh]
    D --> A
    A -->|config, apps,<br/>names, labels| HA[Home Assistant]
    R -->|tools/push.sh| H[host/ scripts<br/>on Debian]
```

`tools/ha-apps.sh` checks `house.toml`, runs the [scenario tests](testing.md), then hands over to
`tools/setup_ha.py`. That copies into `/config` what changed and removes what the last deploy put
there and this one doesn't, has Home Assistant check it, and restarts only if something changed. A
failed check puts every file back the way it was. Then it sets up the apps and integrations it can,
renames your entities, labels the lights and builds the dashboard. `setup_ha.py --plan` prints each
change it would make and makes none of them.

Everything third party is pinned, Python packages by version, models and community pieces by sha256.

## The look

A dashboard is read in about a second, from across the room as often as up close, so it gets one
obvious thing to look at first and a fixed grid for everything else. Tiles are dark glass when off
and near-white when on.

`themes/hub.yaml` is the colours, the glass, the corners and the type, all through Home Assistant's
own theme variables, so an update doesn't quietly break it the way CSS hacks do. Hub is the default
theme for every device, and Hub wall is the same look for the Hub's screen, minus the blur. The type
is San Francisco on an iPhone and Inter everywhere else, because Apple's licence doesn't let San
Francisco be served to a Linux box.

The widgets and tiles are button-card templates, since built-in tiles can't change their background
with their state. `ha-extras.sh` installs button-card, kiosk-mode (which hides the header on the
wall dashboard) and Inter. kiosk-mode needs a new release for nearly every Home Assistant update, so
I check its notes before updating either.

A tile flips the moment it's tapped and the light catches up, because lights take anything from 0.1
to 0.8 s to answer and a tile that waits for them reads as a screen that didn't hear you. The flip
comes off when the real state arrives, or after 5 s if it never does.

The drift is worked out in `packages/lately.yaml`, from the nightly sleep log in
`packages/health.yaml`, as lines with the number and how far it is from your own usual. "Usual" is
the four weeks before the last seven nights for sleep and the body, and the three weeks before this
one for the house's hours and counts, because one odd week against another odd week tells you
nothing. The engine's dashboard doesn't build a page for it, so it's `sensor.lately` and its `facts`
for a page of your own. A night with no sleep counts as 0 hours (`ring: none`), and a night with the
ring on the charger (`ring: unworn`) stays out of everything.

## What keeps working when something breaks

| If this is down | Still works | Gone |
|---|---|---|
| The internet | lights, modes, the wake-up, the local sentences, the voice | the cloud agent's open questions, phone notifications away from home, cloud devices |
| A Matter bridge with door sensors | lights, voice, the phone for presence | door sensors, so "someone home" falls back to the phone |
| A Matter light | every other light in the same look | that light |
| Parakeet | everything but speech; Whisper is still installed in the VM to point the pipeline at | speech to text until one of them is answering |
| Home Assistant | the kiosk shows its error, the satellite waits | nearly everything |
| The Hub | nothing | everything |

The last row is the weak spot. What I'd like to add for it is an ESP32 alarm in the bedroom that
doesn't need Home Assistant, and a path light that decides on its own chip ([esp32.md](esp32.md)).
Home Assistant's own scheduled backups, with Matter Server and Mosquitto in them, mean a dead SSD
costs an evening, not the house.
