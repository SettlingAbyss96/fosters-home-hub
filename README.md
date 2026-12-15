<div align="center">

# Foster's House OS

A retired Teams Rooms console on the counter, running a whole house: touchscreen, ears, voice, and a
control system behind them. Set up the way I set up mine, for anyone with the same box.

![License](https://img.shields.io/badge/license-MIT-2ea44f?style=flat-square)
![Hardware](https://img.shields.io/badge/Lenovo-ThinkSmart%20Hub%20500-e2231a?style=flat-square)
![Debian](https://img.shields.io/badge/Debian-13%20trixie-a81d33?style=flat-square)
![Home Assistant](https://img.shields.io/badge/Home%20Assistant-2026.12%20in%20a%20VM-41bdf5?style=flat-square)

</div>

---

The Lenovo ThinkSmart Hub 500 was built to sit on a conference table and run Microsoft Teams, and
under the plastic it's a quad-core i5 mini PC with a 1080p touchscreen, a two-mic array and a pair
of decent speakers in one box. Lenovo stopped supporting it in October 2025, which is how it got
cheap enough to leave on a counter as the house's brain. This repo is mine made generic: the scripts
that build the Debian host, the Home Assistant config that runs in a VM on it, the voice satellite
and its speech engines, and the tests, with my own house taken out and replaced by one file that's
yours.

I'm a controls engineer by day, so the house is built the way I'd build a machine at work: estimate
the state properly, settle arguments between automations with priorities, test against a clock, and
keep working with a part missing. You can skip all of that and still have a house that works.

The numbers in here came off my Hub, with my own voice and my own nights, so they're one box and one
person rather than a benchmark. One person living alone is the design point too. I haven't yet
watched someone else build theirs from these steps, so an issue saying where it's unclear is the
most useful thing anyone could send.

## What you get

- A touchscreen dashboard made from your rooms and lights
- "Hey Jarvis" on the Hub itself, with local wake word, speech to text and voice, and a cloud agent
  of your choice behind Home Assistant's own sentences. About 2.6 s from the last word to the first
  sound on mine
- Lights that follow a curve through the day, blending too slowly to see, with a hand at the switch
  always winning for three hours
- Modes and routines (morning, evening, calm, movie night, goodnight, leaving, arriving) that run
  themselves and stop when you tell them to
- Presence from the phone and the front door together, so a phone left somewhere doesn't make the
  house think it's empty
- A welcome home that never says the same thing twice, from the newsletters, repos and forums you pick
- A sunrise wake-up that won't give up until you're up, with a backstop that shares nothing with it
- The drift nobody decides on, against your own usual: bedtime sliding later, HRV, time out of the
  house
- Optional parts for a Fire TV, a robot vacuum, a doorbell, a Windows computer, Klipper and Bambu
  printers, an LG washer, a car, a work calendar and an Oura ring, each sitting quietly until you
  have one

You need a Hub 500, an Ethernet cable to your router (Wi-Fi can't be bridged), a USB stick, and a
computer with `bash`, `ssh`, `git` and Python 3.11 or newer. 16 GB of RAM in the Hub is worth the
cost, and a phone with the Home Assistant app makes presence work.

## How it fits together

```mermaid
flowchart LR
    D[Devices<br/>Matter, Zigbee,<br/>ADB, cloud] --> HA[Home Assistant<br/>in a VM]
    Sat[Voice satellite<br/>wake, turn,<br/>pre-roll] --> HA
    HA --> STT[Parakeet] & TTS[Kokoro]
    HA --> Agent[Cloud agent]
    HA --> Screen[Kiosk<br/>dashboard]
```

Your house goes in a folder of its own, kept next to this repo rather than in it. The deploy renames
your devices onto a set of standard names the packages read, labels your lights by layer and job,
and builds the dashboard from your rooms, so the packages never change from house to house.

## Where to start

Levels as in my handbook: 1 is no math, 4 is in the weeds.

| If you want... | Read | Level |
|---|---|---|
| To set one up, step by step | [setup](docs/setup.md) | 1 |
| The names the house expects of your devices | [devices](docs/devices.md) | 1 |
| What stays home, and checks before pushing a fork | [privacy](docs/privacy.md) | 1 |
| Which addresses to reserve | [network](docs/network.md) | 1 |
| The hardware, measured | [hardware](docs/hardware.md) | 1 to 2 |
| What runs where, and what survives a failure | [architecture](docs/architecture.md) | 2 |
| Modes, looks, leaving and arriving, the wake-up | [routines](docs/routines.md) | 2 to 3 |
| Lights by layer and the curve they follow | [lighting](docs/lighting.md) | 3 |
| The voice, with the models and the math | [voice](docs/voice.md) | 4 |
| The asleep filter, occupancy, priorities and holds | [control](docs/control.md) | 3 to 4 |
| Every signal and how far to trust it | [sensing](docs/sensing.md) | 2 to 3 |
| The math of what's worth saying | [caring](docs/caring.md) | 3 to 4 |
| Where you stayed, trips, and the journal Jarvis keeps | [journal](docs/journal.md) | 2 to 3 |
| The car's drives, charges and battery | [car](docs/car.md) | 2 to 3 |
| ESP32 sensor nodes to build | [esp32](docs/esp32.md) | 2 |
| Tuning a soundbar to the room | [sound](docs/sound.md) | 3 |
| Plans: a climate model, blinds, airflow, virtual sensors | [ideas](docs/ideas.md) | 2 to 4 |
| The scenario tests and their bench | [testing](docs/testing.md) | 2 to 3 |
| What broke along the way, and why | [lessons](docs/lessons.md) | 1 to 2 |

## What's in here

```text
house.example.toml  your house, as an example: copy it into a folder of your own as house.toml
host/               scripts that build the Debian host, run in order, each says what it does at the top
hub/                code that runs on the Hub: screen, stats, ring, speech engines, digest, journal
ha/                 Home Assistant's side: packages (one file per feature), sentences, templates,
                    the control core (custom_components/house_control) and the dashboard's parts
esphome/            the ESP32 sensor nodes
tests/              scenario tests on the real Home Assistant with a frozen clock
tools/              run from your computer
  ha-apps.sh          the deploy: checks house.toml, runs the tests, then setup_ha.py
  push.sh             copies host/ and hub/ to the Hub and runs host scripts there
  test.sh             the scenario tests on their own
  privacy_check.py    keeps your house out of the repo, by hand and as git hooks
pc/                 HASS.Agent's sensors and commands for a Windows computer
tv/                 the Fire TV: a debloat list, the app that keeps ADB on, the sound check app
docs/               the write-ups
```

## Credits

- [jethac/thinksmart-hub-hal](https://github.com/jethac/thinksmart-hub-hal) mapped most of the
  weird hardware on Debian 13 before I got there
- [Radeon24/lnxlink-thinksmart-hub-500](https://github.com/Radeon24/lnxlink-thinksmart-hub-500)
  for the LED ring, brightness and presence entities
- The [Home Assistant community thread](https://community.home-assistant.io/t/lenovo-thinksmart-hub-500/916239)
  that figured out why HAOS has no touch on this box
- [Home Assistant](https://www.home-assistant.io/) and
  [Linux Voice Assistant](https://github.com/OHF-Voice/linux-voice-assistant)
- [Smart Turn](https://github.com/pipecat-ai/smart-turn), [Silero VAD](https://github.com/snakers4/silero-vad),
  [sherpa-onnx](https://github.com/k2-fsa/sherpa-onnx), NVIDIA's Parakeet, Kokoro, microWakeWord and
  openWakeWord, which do the actual listening and talking

The "levels" come from [Foster's Extruded
Thoughts](https://github.com/SettlingAbyss96/fosters-extruded-thoughts), my 3D printing handbook.

MIT, see [`LICENSE`](LICENSE). Spotted something wrong, or running one of these boxes yourself? Open
an issue.
