# What broke along the way

*Level 1 to 2. The problems that would bite someone else too, grouped by where they live, with what
each one turned out to be. The fixes are already in the scripts and packages here.*

## The box

- There's no hardware echo cancelling on the USB stream, whatever the Hub was sold as. PipeWire's
  WebRTC canceller does it in software, and does it well ([voice.md](voice.md))
- The speaker DSP ignores USB volume requests, so volume is software only, and out of the box
  everything sits at 100%
- The presence sensor is a PIR, so someone reading the screen without moving is invisible to it. It
  can also hang on a read, and then its USB device gets reset
- cage can't draw an on-screen keyboard, labwc can, but not over a fullscreen window. So Chromium
  runs maximised in app mode instead of `--kiosk`
- The kiosk can freeze while everything still looks alive, so a watchdog takes a tiny screenshot
  every minute and restarts it after two failures. labwc also skips direct scanout
  (`WLR_SCENE_DISABLE_DIRECT_SCANOUT=1`)
- After a freeze with the GPU on, the speaker can play loud static. The only fix I know works is
  restarting the whole box, so `packages/hub.yaml` does that at a quiet moment
- A fallback needs a way back. The watchdog's software drawing used to be written into the kiosk's
  settings for good, and nothing said so. It's a file in `/run` now, gone with the next restart
- 8 GB is tight, and the speech models are what gets pushed out to swap, which makes the first
  sentence after a quiet spell seconds late. They're barred from it (`MemorySwapMax=0`), and the VM is
  held at 3 GB
- Near silence is expensive. Filters fading toward zero leave numbers so small a processor crawls on
  them (denormals), and `cpu.zero.denormals` in PipeWire's config took the echo canceller from 35% of
  a core to 10%
- A test bench on the same box as the alarm clock needs a fence round it, because one that runs out
  of memory takes Home Assistant with it. `tools/test.sh` runs under a hard memory limit

## The network

- Wi-Fi can't be bridged. A Wi-Fi client can't carry a second MAC address, so the VM would end up
  behind NAT and Home Assistant's discovery breaks in quiet, annoying ways. Ethernet isn't optional
- A power cut can move addresses, and Home Assistant knows a TV only by its IP. Reservations fix that
  ([network.md](network.md))
- avahi can see a conflict while booting and rename itself `ha-hub-2.local`. `22-mdns-name.sh`
  restarts it, and the speech engines are reached by address, not by name
- A TV that boots with its clock months out can't check the certificate of its DNS over TLS
  resolver, so nothing resolves, and the clock can't sync without DNS. Every app says there's no
  connection while plain pings work ([tv/README.md](../tv/README.md))

## Home Assistant

- A time passed through a variable comes out as text, and an automation that trips on it errors
  before it does anything. Test the real trigger against a clock, not only the script it calls
  ([testing.md](testing.md))
- A REST call setting named `max` never goes out. With nothing passed, `max` in a template is
  Jinja's own `max()`, so the payload isn't JSON
- A restart brings every sensor back as if it had just changed. Anything that asks "did this just
  happen?" has to ignore the first minute
- An automation that runs one at a time drops whatever happens while it's waiting. Wait for the
  event itself with a timeout, never for a fixed number of seconds
- A light takes 0.1 to 0.8 s to answer, and a tile that waits for the answer feels broken. The
  house's tiles flip when they're tapped and go back if nothing has changed after 5 s
- Home Assistant drops a light's `transition` before the light hears it unless the light says it can
  fade, so a fake light that doesn't say so makes every fade test pass
- Renaming an entity in the registry takes its history and statistics along, but a person keeps its
  trackers as a list of ids and nobody tells it. `tools/setup_ha.py` fixes that list
- A package entity whose unique id changes is a new entity, and the history stays with the old one.
  Rename the old one to the id the new one will come up as, remove its registry entry, then restart
- An entity can move between integrations and keep its history, as long as its registry entry moves
  before the new integration adds it. Otherwise it comes up as `_2` beside the old one
- The recorder deletes everything older than ten days by default, so a house's first weeks are gone
  before anyone looks. `packages/recorder.yaml` keeps a year, about 46 MB a day here, and Home
  Assistant Cloud's 5 GB backup limit is the first wall it'll hit

## Voice and Jarvis

- The start of a sentence goes missing when it's said in one breath with the wake word, because Home
  Assistant empties its audio queue when a run starts. A 0.256 s pre-roll and holding the audio until
  it's listening fixed both halves ([voice.md](voice.md))
- `VoiceAssistantRequest(start=False)` is Home Assistant's abort. To end a turn early and still get
  an answer, send the last audio message with `end=True`
- A voice pipeline ends at the first pause, 1.25 seconds of silence at the most and 15 seconds in all,
  which is no good for anything you have to think about ([journal.md](journal.md))
- An answer that ends in a question opens the follow-up window, and with guests over that turns into
  a running commentary. Jarvis answers speech that isn't for it with "(no reply)", which the
  satellite turns into silence
- Stock Linux Voice Assistant can get stuck "responding" when a stream breaks off, and goes deaf
  while looking fine when the mic stream fails. `lva-player.patch` and `lva-deaf.patch` fix those
- Echo cancelling only removes the Hub's own speaker, so the TV holds turns open and gets answered.
  It mutes while the satellite listens
- Changing the prompt mid-conversation can break that conversation with a cloud model, and Home
  Assistant can't drop just one. The deploy restarts it when the prompt changes
- A provider key made at the wrong level fails with only "unexpected error". One made inside a project
  or workspace worked, and that's the natural place for a spend limit anyway
- A cloud agent can call a sentence intent as a tool but can't fill in a slot, and it'll say it did
  something when the call failed. One parameter-free script per action, and each checks the result
- A 1.7B model on Ollama got 4 of 5 device requests broken or backwards on this box, so the local one
  is off by default (`voice.local_model` brings it back)
- A briefing that reads out chores every time gets old fast, and so does one that hides bad news. Bad
  days and their reasons are told straight, and the house's upkeep stays on the dashboard
  ([caring.md](caring.md))

## The TV

- Home Assistant shows a Fire TV as "idle" with YouTube playing. `sensor.tv_status` asks the TV over
  ADB, and playing or paused comes from Android's audio players, because YouTube's media session says
  "playing" whenever it's open
- `androidtv.adb_command` reads the whole TV again before it hands back the answer, 850 ms on top of
  a command that takes 29. `house_control.tv` asks over the same connection directly
- A soundbar on HDMI has no idea what "volume 20" means. It gets one "up" or "down" per command, and
  presses that come too fast get lost, so volume goes a step at a time, checking each one. Quiet for
  listening is the mute key
- The remote's short power press is ambient mode, `KEYCODE_SLEEP` is the real off, and a TV gone off
  on its own timer can sit in `mWakefulness=Dozing`, which isn't Asleep or on
- "Select source" launches nothing on Fire OS. Apps start by package name over ADB, after a real
  power-on, because the wake key can leave the panel dark
- DIAL only answers for Netflix, AirPlay and HomeKit only add power and inputs, and there's no Google
  Cast or Android TV Remote protocol. ADB is the best of a bad lot

## Lights, plugs and the vacuum

- A Govee floor lamp's firmware hangs mid-fade when colour and brightness change together, can't do a
  slow fade at all, and can restart when an On lands a few milliseconds after a colour change. The
  gate works round all three ([lighting.md](lighting.md))
- A colour lamp switched on with no colour comes back at whatever it had last, which after dark can
  be the morning's 4000 K. The welcome borrows the mode's colour
- A firmware update can lock a side door. One shut out Home Assistant's no-login connection to a
  Tapo plug overnight, while Matter carried on. Matter is the path that keeps working
- An older Kasa plug that won't log in, whatever the password, may have moved to KLAP v2, which
  python-kasa only handles from 0.11.0.1
- The robot vacuum lists its runs oldest first and Home Assistant's library took the first as the
  newest, so the house keeps its own record of each run ([routines.md](routines.md))
- A vacuum with a dry clean tank just carries on without mopping. The house counts mop washes
  against each tank and says so a run before it's out

## Presence and the numbers about me

- The phone isn't the person, and the home Wi-Fi isn't a second witness, because both come from the
  same app and freeze together. `binary_sensor.phone_stale` is the check on them
- The last GPS fix before walking in is often where you park, and a still phone doesn't send another.
  `resident.home_radius_m` wants to cover the parking
- The phone can say home from just outside, so coming in waits for the front door to open, unless
  its sensor isn't answering
- Any light changed by hand looks like someone's in, the app included. Only the wall counts
  ([control.md](control.md))
- Power draw makes a bad "at the desk". A charging laptop sits right on the line and flips it all day,
  and a computer waiting at its sign-in screen looks like someone typing. It needs hysteresis and a
  second signal ([sensing.md](sensing.md))
- Not being in front of one sensor says nothing about where you are. A reminder that only
  goes out when the Hub has seen someone gets lost on the nights you're in another room
- Missing isn't zero. A night the ring was on the charger went in the log as 0 h and dragged the
  week's average down, so it's "unworn" now and stays out
- Bedtimes have a long tail, so one night up until dawn moves an average a long way. Use the median
- A ring's `bedtime_start` is about a quarter of an hour before sleep. Add its latency
- One-off backfill scripts each have their own idea of time zones, and the clock change is where they
  go wrong

## Choices that look like bugs

- No HACS, on purpose. It wants a GitHub login inside Home Assistant and updates from a menu, and
  then the repo isn't the truth anymore. `tools/ha-extras.sh` pins everything by version and sha256
- Port 80, not 8123. This Home Assistant OS refuses the port every guide mentions

Next: back to [the README](../README.md), or [how the house decides](control.md).
