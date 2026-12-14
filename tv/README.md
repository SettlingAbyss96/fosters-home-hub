# The Fire TV

Everything here goes down the ADB connection Home Assistant already has to the TV (port 5555, from
`fire_tv.address` in `house.toml`), with `tools/tv.py`. All of it is optional, and the TV module works
without it.

## The debloat

A Fire TV ships with Amazon's content recognition (it watches what's on screen, HDMI included), ad
feeders, telemetry uploads and a row of preloaded apps.
[CleanYourTV](https://github.com/Gathin23/cleanyourtv) (MIT) keeps a list per TV model of what can be
switched off safely. `debloat.example.txt` is theirs for a Hisense Fire TV (AFTCIBFBD1, Fire OS 8):
copy it to `tv/debloat.txt` (yours, not committed), check their list for your model, and keep anything
you use. Packages are disabled, nothing is uninstalled, and the state from before goes into
`tv/before.txt` the first time.

```bash
python tools/tv.py check     # what's drifted (a Fire OS update brings packages back), exit 1 if any
python tools/tv.py apply     # the list again
python tools/tv.py restore   # back to before.txt, and takes the keeper off
```

The list's private DNS line (AdGuard's resolver) takes out the third-party ad in Home's banner, at the
price of AdGuard seeing every name the TV looks up. Leave the ambient pictures package on if you use
the house's "TV off", which is the TV's ambient mode.

## The keeper

A Fire OS update or a reset can switch ADB debugging off, and nothing over the network can switch it
back. `keeper/` is a small app with no screen and no network permission that runs at boot and every 15
minutes, and puts back `adb_enabled` to 1 and `adb_allowed_connection_time` to 0, so Home Assistant's
approved key never expires (Android forgets one after 7 days without a connection).

It also keeps the private DNS from taking the TV offline. A TV can come back from a restart with its
clock months out, DNS over TLS can't check a certificate against a clock like that, and the clock
can't sync because finding the time server takes DNS too. So while the clock is earlier than the day
the keeper was built, it parks the private DNS on the router's. It only puts back one it parked itself.

```bash
tools/push.sh host/79-android.sh     # the build tools onto the Hub, once
tools/tv-keeper.sh                   # build it on the Hub, the app lands in tv/keeper/build/
python tools/tv.py install-keeper    # onto the TV, permission granted, started once
```

The signing key stays on the Hub. Network debugging left on is the usual way a TV stays open to the
network, but a device still can't connect without someone accepting its key on the TV screen.

## The sound check

`soundcheck/` is a second small app that plays one sweep per speaker, so a microphone on the computer
can measure the soundbar ([docs/sound.md](../docs/sound.md)). Only ADB can start it, and
`python tools/tv.py remove-soundcheck` takes it off again.
