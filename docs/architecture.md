# How it fits together

*Level 2. The one box, what runs where, how devices get in, how a change gets deployed, and what
keeps working when a piece goes down.*

Anyone who's built a machine at work will recognise the shape of this: one controller, a few
processes on it that each own one job, and a clear line between the parts that have to keep running
and the parts that are allowed to fail. Everything runs on one retired conference-room console on
a counter. That was the point and it's also the risk, so most of this page is about where the lines
are drawn inside it: what lives on Debian, what lives in the Home Assistant VM, and which parts can
fail without taking the rest with them.

## Debian on the metal, Home Assistant in a VM

```mermaid
---
config:
  themeCSS: ".edgeLabel, .edgeLabel p, .labelBkg { background-color: var(--bgColor-default) !important } .edgeLabel rect { opacity: 1 !important; fill: var(--bgColor-default) !important }"
---
flowchart TD
    subgraph D[Debian 13]
        V[Voice satellite<br/>Linux Voice<br/>Assistant]
        R[hub-ring]
        K[Kiosk<br/>labwc +<br/>Chromium]
        X[hub-screen,<br/>hub-stats]
        Dg[hub-digest<br/>:10230]
        Jn[hub-journal<br/>:10231]
    end
    subgraph VM[Home Assistant OS VM]
        HA[Home Assistant]
        MQ[Mosquitto]
        MS[Matter Server]
    end
    subgraph S[Speech, also on Debian]
        P[Parakeet<br/>:10310]
        Ko[Kokoro<br/>:10210]
    end
    R -.- V
    V -->|ESPHome API| HA
    K --> HA
    X -->|MQTT| MQ
    HA -->|REST| Dg
    HA -->|REST| Jn
    HA -->|Wyoming| S
```

Debian runs on the metal because it's what drives the touchscreen (I2C touch on the stock kernel),
the USB audio and the panel's DDC brightness. Home Assistant OS runs in a VM (3 vCPUs, 3 GB with a fourth held back by the balloon) on a
bridge, `br0`, with its own address, so it keeps its app store and its backups and looks like any
other Home Assistant on the network. The two talk over the LAN like strangers would, which is a
feature: either side can be rebuilt without the other noticing.

The speech engines live on the Debian side because that's where the spare CPU and memory are, and
the digest behind the welcome home and the journal do too, since Home Assistant OS has nowhere to
keep a service of your own running. Each is fenced with nftables so only the VM's MAC (and the Hub itself) can reach
its port.

| Service | Where | Port | What |
|---|---|---|---|
| `linux-voice-assistant` | Hub, user service | 6053 | the satellite: wake word, Smart Turn, pre-roll ([voice.md](voice.md)) |
| `parakeet-wyoming` | Hub | 10310 | speech to text |
| `kokoro-wyoming` | Hub | 10210 | text to speech |
| `hub-digest` | Hub | 10230 | what the welcome home talks about, kept so nothing's said twice ([routines.md](routines.md#what-jarvis-says-when-you-get-in)) |
| `hub-journal` | Hub | 10231 | where you stayed and what kind of place it was, the question after the welcome home and the answers, trips and the patterns in them, and why a night went the way it did ([journal.md](journal.md)) |
| `hub-screen`, `hub-stats` | Hub | MQTT | panel power and brightness, the PIR, CPU and temperatures |
| `hub-ring` | Hub | local websocket | the LED ring follows the satellite |
| `ha-kiosk` and its watchdog | Hub | | the dashboard on the touchscreen |
| ESPHome | Hub, a tool, not a service | | builds the ESP32 sensor nodes and updates them over Wi-Fi ([esp32.md](esp32.md)) |
| Home Assistant, Mosquitto, Matter Server | VM | 80, 1883 | the house |

## How devices get in

```mermaid
flowchart LR
    HA[Home Assistant] --> MT[Matter] & HK[HomeKit, local] & ADB[ADB, LAN] & CL[Cloud APIs]
    MT --> T[Lights and plugs] & B[A bridge: door<br/>sensors, faces]
    HK --> D[Doorbell camera]
    ADB --> TV[Fire TV]
    CL --> C[Vacuum, washer,<br/>printers, the agent]
```

Local first, cloud where there's no choice. Matter lights and plugs pair from the phone and stay
local. A doorbell that's also a Zigbee hub and a Matter bridge, like the Aqara G410, brings its door
sensors in as plain Matter contact sensors with nothing extra in Home Assistant, and the doorbell
itself comes over HomeKit Controller, local, out of Apple Home. A Fire TV comes over ADB on the LAN
because everything else it offers is worse ([lessons.md](lessons.md)). A Klipper printer is Moonraker
on the LAN, a Windows computer is HASS.Agent, and the phone is the Home Assistant app plus a few
Shortcuts. The cloud ones are cloud because that's the only way in, and nothing time-critical
depends on them.

## How fast each loop runs

The same house runs control loops at very different speeds, and keeping them apart is half of what
makes it manageable. A faster loop never waits on a slower one:

| Time scale | Loop | Decides |
|---|---|---|
| 32 ms | Silero and Smart Turn in the satellite | is this the end of the sentence |
| about 1 s | the gate and the by-hand detector | may this light change, was that a person |
| 1 min | the asleep filter, the occupancy tick, reminders | what's true about the person right now |
| 1 min | the light curve, and the blend into a new look | how bright and how warm the lamps are, a step at a time ([lighting.md](lighting.md)) |
| minutes to hours | the house mode | what the house is doing |
| days to weeks | a sleep tracker comparison, and (later) looks learning from overrides | are the numbers right |

That's hierarchical control in the textbook sense: each layer treats the one below as fast enough
to be instant, and the one above as slow enough to be constant. The details are in
[control.md](control.md).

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

`tools/ha-apps.sh` checks `house.toml`, runs the scenario tests ([testing.md](testing.md)), then
hands over to `tools/setup_ha.py`. That builds the config for your house (`tools/build.py`, the
packages with your words filled in and your own files laid over them), copies into `/config` what
changed and removes what the last deploy put there and this one doesn't, has Home Assistant check
it, and restarts only if something changed. A failed check puts every file back the way it was, so
neither the running house nor the next restart ever sees a broken config. Then it sets up the apps
and integrations it can, renames your entities onto the standard names ([devices.md](devices.md)),
labels the lights, sets starting values once, builds the dashboard, and restarts again if the
agent's prompt changed (a changed prompt breaks any conversation still open). `setup_ha.py --plan`
does the whole run as questions instead: it asks Home Assistant what's there and prints each change
it would make, and only the ones that really are changes. `tools/push.sh` copies `host/` and `hub/` to the Hub and runs the named
scripts there as root. Everything third party is pinned: Python packages by version, models and
community pieces by sha256.

## The look

A dashboard is read in about a second, from across the room as often as up close, so it gets one
obvious thing to look at first and a fixed grid for everything else. The idea is borrowed from
Apple's Home app and widgets. The time, the date and the weather are the biggest things on the
screen. Tiles are dark glass when off and flip to near-white when on, which is the biggest change in
brightness a tile can make and the easiest thing to read from the sofa. Every card sits on one
gutter with one corner radius, so nothing leaves a gap.

`themes/hub.yaml` is the colours, the glass, the corners and the type, all through Home Assistant's
own theme variables, so an update doesn't quietly break it the way CSS hacks do. Hub is the
default theme for every device (`packages/screen.yaml` sets it at startup). Hub wall is the same
look for the Hub's screen, minus the blur. A blur over a smooth gradient looks no different from no
blur, so it would just be wasted work. The wallpaper is
three radial gradients rather than a picture, sharp at any size and free to draw. The type is San
Francisco on an iPhone and Inter everywhere else, because Apple's licence doesn't let San Francisco
be served to a Linux box.

The big widgets and the tiles are button-card templates. Built-in tiles can't change their
background with their state, and button-card can. A house's dashboards carry the templates
(`hub_tile`, `hub_capsule`, `hub_scene`, `hub_date`, `hub_weather`, `hub_alarm`, `hub_printer`), and
`ha-extras.sh` installs button-card, kiosk-mode (which hides the header on the wall dashboard) and
Inter, pinned like everything else. kiosk-mode really does need a new release for nearly every Home
Assistant update, so I check its notes before updating either.

Speed is part of the look, and most of it is not waiting. The Hub's screen draws with its GPU, so a
frame takes 10 ms at worst rather than the 95 the CPU needed ([lessons.md](lessons.md)). Anything
you can tap sinks a little under the finger, which is only a transform and costs nothing to draw. A
tile flips the moment it's tapped and the light catches up, because lights take anything from 0.1
to 0.8 s to answer and a tile that waits for them reads as a screen that didn't hear you. The flip
is a class on the card that comes off when the real state arrives, or after 5 s if it never does,
so the tile can't end up lying about a light.

Every page is about now, what's on and what's running, and what you decided to do you already know
about. What nobody sees is the drift, so `packages/lately.yaml` works it out, with the nightly sleep
log in `packages/health.yaml`, and my own dashboard gives it a Trends page. The engine's dashboard
doesn't build that page yet, so for now it's `sensor.lately` and its `facts` for a page of your own.
Going to sleep an hour later than a month ago, HRV lower for a fortnight, half as many hours out of
the house as usual, the washer every ten days when it used to be every five. Each line is the number
and how far it is from your own usual, green when that's better, amber when it's worse, grey when
it's only different. "Usual" is the four weeks before the last seven nights for sleep and the body,
and the three weeks before this one for the house's hours and counts, because one odd week against
another odd week tells you nothing. A line through five weeks of bedtimes catches the slide that no
single week shows, and a thirty-night picture of asleep-to-awake bars makes it visible without
reading a number. Home shows the four lines that moved furthest for their kind, a worse change
counting half again as much as a better one. I'm not sure half again is right; it's a guess that a
week of short nights should outrank a week of more TV.

The hole in all of that was a night with no sleep. The sleep log only got a line when the ring synced
a night, so a night I was up straight through never had one, and every average just skipped it and
came out looking fine. Now the house closes last night itself at noon, with its plan and the
screens, and once the ring has synced that afternoon with nothing for it, the line says `ring:
none`. It counts as 0 hours for how much sleep, the debt and the health trends, stays out of
anything about when, gets its own Lately line and shows on the thirty nights as a faint red column.
That fix had a hole of its own, which was a night with the ring on the charger looking exactly like a
night without sleep, so the noon close now asks the house's own asleep estimate first, and two hours
or more of it makes the line `ring: unworn`, which stays out of everything.
The ring's numbers had a quieter problem too. Each morning the new day's score turns up hours before
its bedtime does, and it was landing in the night before's line, so a long night could end up with
the next day's terrible score next to it. Every number now has to carry the same `data_date` as the
bedtime before it gets filed.

The evening and the morning get more than a line, because that's where time goes missing. Each night
is written down against its plan along with the minutes of TV and of the computer really in use
after it (`packages/patterns.yaml`), and each morning from the alarm to first being seen up to out
of the door. The bedtime the screen asks for steps from where you really are, a quarter of an hour
earlier than the last week's average and never earlier than the plan (`sensor.bedtime_target`),
because a target that's never met stops being read. From three hours before it until you're asleep,
the alarm slot on my wall turns into the runway (`binary_sensor.evening_runway`), what falling
asleep right now would leave before the alarm, and from the alarm to the door it says when to leave
and how long that is from now. None of it diagnoses anything or nags harder. It puts the time where
it can be seen.

## What keeps working when something breaks

Every piece here will fail at some point, so the question is what's left when it does:

| If this is down | Still works | Gone |
|---|---|---|
| The internet | lights, modes, the wake-up on the Hub and the lights, the local sentences ("turn off the lamp"), the voice | the cloud agent's loose questions, notifications on the phone away from home, cloud devices |
| The cloud agent | everything Home Assistant's own sentences and this repo's cover | open questions |
| A Matter bridge with door sensors | lights, voice, the phone for presence | door sensors, so "someone home" falls back to the phone |
| A Matter light | every other light in the same look (each light is its own call, and errors are carried past) | that light |
| Parakeet | everything but speech; Whisper is still installed in the VM to point the pipeline at | speech to text until one of them is answering |
| Home Assistant | the kiosk shows its error, the satellite waits | nearly everything |
| The Hub | nothing | everything |

The last row is the weak spot, since everything runs on the one box. What I'd like to add for it
is an ESP32 alarm in the bedroom that doesn't need Home Assistant ([control.md](control.md)) and a
path light that decides on its own chip ([esp32.md](esp32.md)). And Home Assistant's own scheduled
backups, with Matter Server and Mosquitto in them, mean a dead SSD costs an evening, not the house.

Next: [the hardware, measured](hardware.md), or straight to [the voice](voice.md).
