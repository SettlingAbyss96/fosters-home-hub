# What broke along the way

*Level 1 to 2. Every problem that cost me more than an hour, grouped by where it lived, with what
it turned out to be. Mostly so nobody solves the same thing twice, me included.*

Most of these are a few watts or a few hundred milliseconds in the wrong place, and the fix is
already in the scripts and packages here. They're written down because each one looked like
something else first.

## The box

- No hardware echo cancelling. The Hub was sold as a conference speakerphone, and there's none on
  the USB stream. PipeWire's WebRTC canceller does it in software, and does it well, taking the
  speaker's own noise from -45.7 dBFS on the raw mics down to -93.3 on `hub_mic` ([voice.md](voice.md))
- The mics are quiet, only 15 to 20 dB of speech over the floor at 3 to 4 m with the hardware gain
  maxed, which is why Parakeet needs its input normalised
- The speaker DSP ignores USB volume requests, so volume is software only and the satellite's player
  does it. Out of the box everything sits at 100%, which is a lot of speaker for a kitchen
- The presence sensor is slow to start and can hang: 10 s to turn on, 21 s to the first read, and a
  stuck read gets its USB device reset. It's a PIR, so someone reading the screen without moving is
  invisible to it, which is why a touch counts as activity too
- "Off" is DDC standby, not a hard power off. The panel wakes in about 0.6 s, which is what you want
  anyway
- The touch keyboard needed a different compositor. cage has no layer-shell or input-method support,
  so an on-screen keyboard has nowhere to draw. labwc has both, but draws a fullscreen window over the
  keyboard's layer, so Chromium runs maximised in app mode instead of `--kiosk`, which turned out
  better anyway, since the page shrinks above the keyboard instead of hiding under it
- The kiosk can freeze. labwc stops presenting frames while everything still looks alive
  (`Atomic commit failed: Device or resource busy` on DP-1), most reliably a few minutes after
  opening a constantly redrawing history chart. labwc skips direct scanout
  (`WLR_SCENE_DISABLE_DIRECT_SCANOUT=1`), and a watchdog takes a tiny screenshot every minute and
  restarts the kiosk after two failures, because a frozen one can still answer simple questions
- Drawing in software was the other half of that fix for seven weeks, and it's why the screen felt
  sluggish. The CPU took up to 95 ms to put one 1920 x 1080 frame together, so a tap took 220 to
  320 ms to show and a new page came in at about 15 frames a second. With the GPU back on (and
  direct scanout still off) a frame takes 10 ms at worst and the old freeze recipe ran ten minutes
  clean. If it ever does freeze again, the watchdog puts the kiosk back in software by itself,
  until the box restarts
- It did, at 1:50 one morning in December, and the watchdog did its job. What nobody checked was
  the sound. The next thing the speaker played was the charger alarm at 3:01, at full volume, and
  it came out as loud static in the rhythm of the words, the kind of noise that has you sprinting
  across a dark flat to pull a plug. After the power cycle the same alarm sounded fine. I can't
  prove the freeze broke the audio, there's nothing in any log, but the announcements before 1:50
  were clean and the first one after wasn't, which is as close to proof as I'm getting. So now a
  freeze with the GPU on also asks for the whole box to restart, and Home Assistant
  (`packages/hub.yaml`) presses the Hub's Restart button at a quiet moment: no alarm going or due
  soon, nothing playing, nobody at the screen. Restarting is the only fix I know works, and doing
  it at 2 AM on purpose beats finding out at 3 when the alarm goes
- The software fallback had its own bug, which is that it was forever. The watchdog wrote it into the
  kiosk's settings, nothing ever wrote it back, and nothing said so either, so that one freeze left
  the screen at about 9 frames a second for two and a half days until I got fed up with it. It's a
  file in `/run` now, so the restart that fixes the sound brings the GPU back with it. I still don't
  know what sets the freeze off. `Atomic commit failed` isn't much of a clue, because it turned up
  1180 times in one evening of software drawing and nothing froze
- A light takes 0.1 to 0.8 s to answer a command (the Govee lamp is the slow one, the bedroom
  dimmer has taken 3 s), and a tile that waits for the answer feels broken even when nothing is.
  The house's tiles flip the moment they're tapped and the real state confirms it, the way the Home
  app does, and they go back if nothing has changed after 5 s
- 8 GB is tight, and the VM is the one that hoards it. Given 4 GB, it filled 2 of them with its own
  disk cache while the Hub pushed most of Kokoro and a good part of Parakeet out to swap, so the
  first sentence after a quiet spell took 1.9 s to start instead of 0.8, all of it the voice coming
  back from disk. The balloon holds the VM at 3 GB now, which still leaves it over a gigabyte of
  cache, and the fourth comes back without a reboot if it needs it. 16 GB fixes it properly
- It still went out to swap, only slower. On an ordinary afternoon 787 MB of Parakeet was on the disk
  and the first thing said to it took 3.5 s to come back as text, where the next one took 0.44. Both
  speech services are barred from swap now (`MemorySwapMax=0`) and the first one takes 0.44 too. It
  costs about 600 MB that something else has to give up, and if the box does run out they're killed
  before Home Assistant is
- A restart brings every sensor back as if it had just changed, and the front door was one nobody had
  thought of. For ten minutes after a restart, anything moving in an empty flat counted as someone
  who'd come in by the door, which puts the lights on and skips the "Someone's in?" alert
  (`door_used` in `estimates.jinja` ignores the first minute now)
- I looked at rewriting the Hub's Python in Rust and didn't. All of it together uses under half a
  percent of one core, and of the 1,071 ms before Jarvis says a sentence, 1,070 are the voice model,
  which is C++ already. What worked was having less to do. One `sh` loop reading the motion sensor
  with `cat` and `sleep` was using more than all those services combined, four new processes a second,
  for a number bash can read by itself
- Silence was the expensive part. From the first sound after a restart the echo canceller used 35% of a
  core, for as long as the box stayed up, where 10% does the job. Its filters fade toward zero and never
  get there, and a processor is far slower on numbers that small (denormals). One line in PipeWire's
  config rounds them to zero (`cpu.zero.denormals`, `host/60-audio.sh`). With the wake word's half of
  it ([voice.md](voice.md#nothing-to-listen-to)) the idle Hub went from about 75% of one core to 27%,
  and its clock drops to 1.2 GHz now where it used to sit at 2.7
- The test bench took the house down for 23 minutes on 14 December. It lives on the same box, and a
  scratch script sat in a folder Python looks in first, under the name of a library every test
  imports. Each test run started by running another one, until the memory was gone and Home Assistant
  with it. Everything came back without help, but a bench that can do that has no business next to an
  alarm clock without a fence round it. `tools/test.sh` runs under a hard memory limit now (2.6 GB, no
  swap), and a run that goes over gets killed on its own
- Home Assistant asked the Hub for the car's and the journal's numbers before it had loaded the Hub's
  address, and spent 5 seconds of every start looking up a host called "unknown". It asks itself
  instead until the address is in, which fails at once, and the next try gets the real thing

## The network

- Wi-Fi can't be bridged. A Wi-Fi client can't carry a second MAC address, so the VM would end up
  behind NAT and Home Assistant's discovery breaks in quiet, annoying ways. Ethernet isn't optional
- A power cut can move things. A TV that came back on a new address left Home Assistant's Android TV
  integration retrying the old one, since it knows a TV only by IP and has no reconfigure, and avahi,
  booting mid-shuffle, saw a conflict for `ha-hub.local` and renamed itself `ha-hub-2.local`.
  Reservations fix the first ([network.md](network.md)), `22-mdns-name.sh` restarts avahi for the
  second, and the speech engines are reached by address now, not by name

## Voice and Jarvis

- The start of a sentence went missing. Said in one breath, "Hey Jarvis, who am I" came out "where am
  I": the next word can start before the wake word fires, and Home Assistant empties its audio queue
  when a run starts. A 0.256 s pre-roll and holding the audio until Home Assistant is listening fixed
  both ([voice.md](voice.md))
- Ending the turn early got no answer. `VoiceAssistantRequest(start=False)` is Home Assistant's abort.
  The last audio message with `end=True` is the normal stop
- A deploy undid the end-of-speech setting. An older line further down a deploy script set it back
  to default a few seconds after the pipeline step set it to relaxed, and nothing noticed until the
  history showed it flipping. One setting, one place
- The welcome home was a list of chores. It read out `sensor.needs_attention` every time, so a print
  that needed maintenance and a paused vacuum got announced at the door four times in one evening.
  It's a short briefing written on the way in now, and the house's upkeep stays on the dashboard
  ([routines.md](routines.md#what-jarvis-says-when-you-get-in))
- "Not negative" turned into no bad news. The chores at the door were the problem, and a prompt that
  said good or neutral only led a down market with whatever went well and never said why it fell.
  The news is told straight now, bad days and their reasons included, and only maintenance and
  chores stay out
- The morning briefing said nothing about the night. Its overnight was a printer finishing, so
  reminders or the doorbell at 2 AM never made it in, and words written on a false wake got said
  hours later, and asking for it again got the short version. A log of the night, stale words
  written again, and a repeat in full ([routines.md](routines.md#mornings-and-bedtime))
- The morning briefing went at 4 AM. A few minutes in front of the Hub at 4:00, an hour and a half
  before the alarm, and the briefing played to an empty room, once a day, so there was nothing when
  it was time to get up. The house's Night-to-Morning rule already knew a night trip isn't the
  morning, and the briefing waits for it now ([routines.md](routines.md#mornings-and-bedtime))
- Only a good night got a mention. Under a sleep score of 70 the morning briefing said nothing about
  sleep at all, the same good-news-only rule in another place. Every night is in it now, compared with
  the month only past a deadband, and the markets and stories follow the same idea: said once, and
  again only when they've moved ([routines.md](routines.md#when-something-gets-said-again))
- Then the briefing was the same every evening. Asking for the day's news means two web searches
  that find the same market and the same headlines every time. The digest on the Hub keeps the
  material instead, draws a different way of telling it, and retires whatever's been heard
- The overnight log kept every restart. A day of deploys restarts Home Assistant over and over, and
  a restart that everything came back from is nothing to know. A restart only gets a line now when
  something's still offline ten minutes on, and the backup only when it failed
  ([caring.md](caring.md#owning-it-isnt-caring-about-it))
- Proximity scored a daily driver like a hobby. The car's name weighed as much as the printer's, so
  everyday news about a car you only drive outscored a sport you love, which has no proximity at
  all. Using something and caring about it are separate terms in the model now
  ([caring.md](caring.md#owning-it-isnt-caring-about-it))
- The journal cut people off. Asked through the voice pipeline, a journal answer ends at the first
  pause, since Home Assistant waits 1.25 seconds of silence at the most and listens for 15 seconds
  in all. The Hub listens itself, through pauses and for up to three minutes
  ([journal.md](journal.md#listening-while-you-think))
- A REST call setting named `max` never went out. With nothing passed, `max` in a template is
  Jinja's own `max()`, not a number, so the payload isn't JSON. The bench fakes every REST call
  without rendering it, so a test reads them for names like that
- Jarvis wouldn't leave a conversation alone. With guests over, two false wakes turned into a running
  commentary: an answer ending in a question opened the long follow-up window, which heard more side
  talk, and so on until it got muted. openWakeWord went back to its default 0.5, and Jarvis answers
  speech that isn't for it with "(no reply)", which the satellite turns into silence and no window
- Jarvis got stuck mid-answer. Stock Linux Voice Assistant only counts an answer as played when the
  audio ends cleanly, so a stream that broke off left it "responding" with the ring white until a
  restart. `lva-player.patch` counts an error as the end too, and a watchdog stops any answer still
  playing well past its length (0.6 s a word plus 15 s, at least 30 s)
- Jarvis could go deaf and look fine. When the mic stream fails, stock Linux Voice Assistant ends the
  thread that listens and nothing else, so the service stays up, the ring works and nobody's home.
  Restarting PipeWire is all it takes. `lva-deaf.patch` takes the whole satellite down with it, and
  systemd has it listening again five seconds later
- The TV talks over you. Echo cancelling only removes the Hub's own speaker. TV dialogue held one turn
  open for 14 s, and YouTube's "Thanks for watching!" got answered. The TV mutes outright while the
  satellite listens, and a stray "thanks for watching" in a follow-up window closes it silently
- Changing the prompt mid-conversation broke the conversation. A cloud model's reasoning from earlier
  turns can be tied to the exact system prompt it was made under, so after a change every request in
  that conversation failed. Home Assistant can't drop one conversation, so the deploy fingerprints
  everything the prompt is built from and restarts Home Assistant when it changes
- A provider key made at the wrong level can fail with Home Assistant only saying "unexpected
  error", because the integration throws the provider's message away. A key made inside a project or
  workspace worked, and that's the natural place for a spend limit anyway
- The fast, cheap model read out headlines. With web search on, a smaller model glued search-result
  titles onto its answers, whatever the prompt said. A bigger one from the same provider gave clean
  sentences on the same questions, and was faster with search, for about three times the price, which
  at voice volumes is pocket change
- Home Assistant's own volume sentences went for the wrong speaker. "Set the TV volume to 3" set the
  Hub's speaker to 3%, because the built-in sentences dropped "TV" and used the room the request came
  from. The TV has its own sentences, one intent per direction, because the cloud agent can call a
  sentence intent as a tool but can't fill in a slot
- The cloud agent never actually opened an app. It called a generic "open app" script without saying
  which app, every run stopped at "which app?", and Jarvis still said it had. Now there's one
  parameter-free script per app, and each checks what's actually in front afterwards
- A small local model was slow and shaky with devices. A 1.7B model on Ollama managed about 8 tokens
  a second at Home Assistant's 3,000-token prompt, took 70 to 95 s on the first loose question after a
  restart, and got 4 of 5 device requests broken or backwards. It's off by default
  (`voice.local_model` brings it back), and its 2 GB is worth more to the rest of the box

## The TV

- Home Assistant can't see what a Fire TV is doing. It shows "idle" with YouTube playing. So
  `sensor.tv_status` asks the TV over ADB every 15 s, and straight after anything changes: off,
  ambient mode, the home screen, or the app in front, plus volume, mute and the title when the app
  publishes one. Playing or paused comes from Android's audio players, because YouTube's media session
  says "playing" whenever it's open, menus included. A TV that's asleep only gets asked whether it's
  awake, since the whole reading, `dumpsys audio` and all, every 15 s around the clock is about 5,800
  a day, mostly to a TV that's off
- Every question to the TV cost a second. Home Assistant's `androidtv.adb_command` reads the whole TV
  again before it hands back the answer, 850 ms on top of a command that takes 29, and turning the TV
  on or opening an app is a string of questions. Spotify by voice took anywhere from 7 to 22 s. The
  house asks over the same connection directly now (`house_control.tv`), and the waiting happens on
  the TV, ten times a second, instead of from across the network. Whether it's awake still takes the TV
  itself 200 ms to say, and waking the panel takes what it takes. On the real one that's 2.7 s to turn
  on, about 2 to turn off, and 1.4 to 3.1 for an app (5.8 from off)
- A soundbar on HDMI has no idea what "volume 20" means. The TV sends it one "up" or one "down" per
  command, whatever level the command asks for, and presses that come too fast get lost (4 sent,
  2 arrived). So with the soundbar on, Jarvis listening turned the TV from 7 down to 6. Nothing complained,
  because the command succeeds either way, and it took reading the TV's own HDMI log to see it. The
  volume goes a step at a time now, checking each one, which is slow over a long way (0.45 s a step).
  Quiet for listening is the mute key, one press and it comes back where it was. A sleeping TV takes
  neither, and a soundbar that's just waking up puts its own level back on top of whatever was set
- Off is ambient mode. The remote's short power press flips between awake and the ambient pictures,
  `KEYCODE_SLEEP` is the real off, and the TV turns ambient mode off by itself after a few hours. "All
  the way off" is its own sentence
- "Select source" launches nothing on Fire OS, and the wake key can wake the Fire TV side and leave
  the panel dark. Apps start by package name over ADB, after a real power-on
- The other ways in are worse. DIAL only answers for Netflix, AirPlay and HomeKit only add power and
  inputs, there's no Google Cast or Android TV Remote protocol on Fire OS, and Alexa means a cloud
  trip for what ADB does on the LAN. Screenshots over ADB come back empty under the DRM apps, so the
  dashboard's picture hides itself there
- The private DNS can take the whole TV down after a restart. A TV that comes back with its clock
  months out can't check the certificate of its DNS over TLS resolver, so nothing resolves, and the
  clock can't sync without looking up a time server. Every app says there's no connection while plain
  pings work. The keeper parks the private DNS on opportunistic while the clock is earlier than the
  keeper was built, and puts it back once the clock is right ([tv/README.md](../tv/README.md#the-keeper))
- Off isn't always Asleep. Gone off on its own sleep timer, a TV can sit in a screen-off doze
  (`mWakefulness=Dozing`), which read as On and left "off" waiting forever

## Lights and plugs

- A lamp wobbled 202, 203, 202, 203. Not rounding: a Govee floor lamp's firmware gets stuck mid-fade
  when one command changes colour and brightness together with a transition. The gate sends them as
  two commands ([control.md](control.md))
- Then it wobbled with nothing but a brightness. Asked for 60% to 63% over a minute, the same lamp
  stayed at 60 and was wobbling 153, 154 within eight seconds, so the next blend tick sent the same
  step again, every minute for as long as the curve wanted it higher. The same step sent straight
  there landed inside a second and held still. A lamp like that gets the `no_fade` job now, and
  everything to it goes with no fade. Straight there it lands a point under most levels, so a blend
  step a light didn't take isn't sent again either ([lighting.md](lighting.md#blending-not-switching))
- A firmware update can lock a side door. A Tapo update shut out Home Assistant's no-login TP-Link
  connection overnight (a 403), while Matter carried on with on, off and dimming, and the same update
  put power and energy on the plug's Matter side, which is better anyway (instant, no polling). Matter
  is the path that keeps working
- Leaving left the alarm's lights on. The alarm holds its lights at priority 1, which leaving's
  "release everything" keeps on purpose, so leaving early on an alarm morning drove off with both on.
  Leaving lets go of the alarm's holds now, and waits for the arbiter to drop them before it goes
  Away: the release had landed 30 ms after the Away look checked
- Leaving left the lights on for 10 minutes. The door's check waited ten minutes for a sign of life,
  then the GPS had to be out for three more. Now it's five minutes on the door and the moment the phone
  says it's gone, which makes the same exits 5.7 to 7.5 minutes
  ([control.md](control.md#estimating-someone-home-the-wasp-in-a-box))
- The doorbell swallowed the door. Seeing someone at the door started a fixed seven-second wait for
  the door to open, and since the automation runs one at a time, the door actually opening two
  seconds later was dropped. It waits for the door now, seven seconds at most
- Day switched off the lamps with someone home, and they got switched straight back on by hand. Day
  keeps them on, and a harsh kitchen ceiling only comes on when someone asks
  ([routines.md](routines.md#the-four-layers))
- A colour lamp came home cold. Arriving before the clock said Evening, the welcome look turned it on
  with no colour, so it came back at the morning look's 4000 K. It borrows the mode's colour now
- The GPS said home from just outside. The phone was in the zone but not on the Wi-Fi, nothing
  opened the door, and the 15-minute fallback lit the empty flat until the door really opened, the
  best part of an hour later. The fallback is only for a door sensor that isn't answering now, and a
  door that opens late still counts ([routines.md](routines.md#leaving-and-arriving))
- Away by hand skipped leaving. Away picked in the app on the way out left the wake-up's hold on the
  bedroom lamp, and the phone leaving minutes later found the house already Away, so nothing asked
  about the vacuum. Away by hand runs the leaving routine now
- A colour lamp dropped off Matter. Dozens of commands timed out over two days, so it stayed on
  through departures and missed a welcome, and twice it restarted itself at its own 4000 K and
  blended back for 40 minutes. Away gives a light that's still on a few more tries, and a restart
  goes straight back ([lighting.md](lighting.md#blending-not-switching))
- Then the house was what rebooted it. Home Assistant follows a colour-only command with an On, and
  an On a few milliseconds after a colour change is what the same lamp's firmware can fall over on,
  back at 4000 K ten times in twenty minutes, most of them 12 seconds after a blend step. The
  colour command carries the brightness the lamp's already at, which means no On. The restart guard
  had also been leaving a jump alone while the house's own fade was running, so a jump to the
  restart colour during a fade toward a look nowhere near it counts as a restart now, and a light's
  timed-out command no longer sets off the "something broke" alert
- The vacuum's pause sent it home on the way out. Started from its own app as the door closed, the
  pause took it for the app's schedule and sent it back 10 seconds later. A start within three
  minutes of the front door gets to clean
- The vacuum's last clean was a month old all November. The robot lists its runs oldest first and
  Home Assistant's library took the first as the newest, so leaving sent it out every time, an hour
  after a clean or not. The house keeps its own record of each run now
  ([routines.md](routines.md#the-vacuum))
- Twelve runs didn't mop. The clean tank ran dry twice and the robot just carried on vacuuming, for
  a week the first time and nearly three the second. The house counts mop washes against each tank
  and says so a run before it's out
- Calm jumped. At a fixed 9:30 PM it took the floor lamp to 40% amber in three seconds, whatever the
  bedtime, and the amber itself was a second dimming on top: below 2700 K a lot of colour lamps lose
  most of their light. Calm is the hour before the planned bedtime, on the curve, and the clock's mode
  changes blend in a small step a minute ([lighting.md](lighting.md#blending-not-switching))
- Two commands in one second. The gate waits for the arbiter to note a command before sending it, and
  it took any note from the last second as its own. With the blend tick and a mode change both
  reaching a lamp at the top of the minute, the second command went out on the first one's note and
  the lamp's answer looked like a hand at the switch (the test bench caught it). It waits for its own
  note now
- The GPS said "not home" while home. The last fix before walking in is often where you park, which
  can be further from the zone's centre than the zone reaches, and the phone doesn't send another
  while it's still. At 150 m that read as not home for the whole time I was in. The zone's size is
  `resident.home_radius_m`, and it wants to cover the parking
- "At the desk" chattered 14,000 times a day. A locked laptop charging drew 35 to 40 W, right on a
  35 W line, and every flip told the asleep filter someone was typing. That night the house never
  noticed I'd gone to sleep, and the lights stayed on until I left in the morning. 50 W with
  hysteresis now, and the line is a setting ([sensing.md](sensing.md#asleep))
- "At the desk" at 3 AM with nobody there. With HASS.Agent not answering, the desk's power alone
  counted as someone sitting at it, and a computer restarted for an update waits at the sign-in
  screen drawing 50 to 140 W before the agent has started. The asleep filter read it as typing.
  With the agent down, power counts for nothing now ([sensing.md](sensing.md#asleep))
- The computer got blamed for late nights it had nothing to do with. Counting the screen on and
  the session unlocked as using it put hours past the planned bedtime on nights nobody touched it.
  Only real keyboard or mouse input counts now, minus what the house caused by talking through it
  ([journal.md](journal.md#why-a-night-went-the-way-it-did))
- Switching a lamp off from the app made the house think someone was in. The wasp in a box counted
  any light changed by hand, the app included, so the house stayed occupied after I'd gone. Only the
  wall counts now ([control.md](control.md#estimating-someone-home-the-wasp-in-a-box))
- Home Assistant couldn't log in to an older Kasa plug, whatever login it got. Its firmware had moved
  to KLAP v2, which python-kasa handles from 0.11.0.1 while Home Assistant was still on 0.10.2. Next time
  an old TP-Link plug won't log in, I'm checking that before the password
- The bench couldn't see a fade. Home Assistant drops a light's `transition` before the light hears
  it unless the light says it can fade, and the bench lights never said so, which means the two tests
  that checked fades only ever saw 0 and couldn't fail. The bench lights that dim say so now, the way
  a Matter light does, and one can be told to ignore a fade like the Govee floor lamp
  ([testing.md](testing.md#the-bench))

## The numbers about me

Eight weeks in I had all the house's logs analysed properly, and the first thing the analysis found
was the house telling me things that weren't true.

- A night with no ring line went in the sleep log as 0 h. The ring was on the charger, and the
  house's own asleep estimate had me asleep for nearly six hours, so a week that was really 5.2 h a
  night read as 4.4. Missing isn't zero. The noon close now asks how long the house had me asleep
  (`sensor.asleep_last_night`), and two hours or more makes the night "unworn", which stays out of
  every average
- One night at work until dawn took the Lately card's bedtime 43 minutes later on its own, because it
  averaged, and the week was really a minute off. Bedtimes have a long tail, so Lately and the stepped
  target use the median now
- "Asleep around" was the ring's `bedtime_start`, which is when its sleep period starts, about a
  quarter of an hour before sleep. `onset` is bed plus the ring's latency
- The bedtime nudge skipped its second reminder whenever the Hub hadn't seen anyone for 20 minutes,
  figuring I'd be in bed. The Hub is in the cafe, so 17 of the first 57 nudges were logged and sent
  nowhere. Not being in front of one sensor says nothing about where you are. It goes to the phone now
  whenever there's a sign I'm up, and after half an hour with nothing it skips and says why in the
  logbook, which also stops the stepped target buzzing the phone after I've already dozed off
- From 18 to 29 November the phone only reported from home, so `person.resident` and the home Wi-Fi
  both said home for eleven days while I came and went. I'd counted the Wi-Fi as a second witness,
  but it comes from the same app, and when the app goes quiet they freeze together.
  `binary_sensor.phone_stale` is nothing from the phone for two hours while the door says the house
  is empty, and that counts as gone
- An event at 2 AM on the work calendar became the first meeting, which made the wake-up 0:25 and the
  plan 4:47 in the afternoon. A meeting has a time and starts after 4 AM now
- The October rows of the morning log came from a backfill script that hard-coded UTC-5 because
  there was "no DST change in these weeks". There was, on 1 November. Every one-off backfill had its
  own idea of time zones, which is the real bug, so the repair checked every row against the recorder
  before touching it and marks the rows it changed

## Moving a house onto it

My own house ran on its own copy of all this until October 2026, with its own entity names, and
moving it onto the standard ones taught four things worth knowing before you try it with yours.

- Renaming an entity in the registry takes its history and its long-term statistics along, because
  the recorder follows the rename. A person doesn't: it keeps its trackers as a list of entity ids
  and nobody tells it, so after the phone's tracker got its new name the person sat at unknown, and
  every presence automation with it, until its list was fixed. `tools/setup_ha.py` fixes the list
  itself now when it renames a tracker
- A package entity whose unique id changes is a new entity, and the old one's history stays behind
  under the old id. The way round it is to rename the old one to the id the new one will come up as
  (its history moves), remove its registry entry, and restart, and the new one carries on where the
  old one stopped. It only works if nothing's used that id before, which the recorder checks
- A template entity's id comes from its name, so a name that doesn't spell the id the packages use
  puts it somewhere nothing reads ([testing.md](testing.md) has the one that did)
- An entity can move from one integration to another and keep its id, its history and its settings,
  as long as its registry entry moves before the new integration adds it. That's how the control
  core took over the arbiter and the asleep filter from the templates. Home Assistant won't take a
  "new" unique id that's the same as the old one, though: it sees the id as taken (by the entry
  itself) and the new integration comes up with `_2` entities beside the old ones. `test_core.py`
  caught that one before it reached a house

## Choices that look like bugs

- No HACS, on purpose. Moonraker, the map card and the rest come straight from their GitHub
  releases, pinned by version and sha256 in `tools/ha-extras.sh`. HACS wants a GitHub login inside
  Home Assistant and updates from a menu, and then the repo isn't the truth anymore
- Nobody had put Kokoro in Home Assistant. It comes as a Python library, so `kokoro_wyoming.py` is the
  Wyoming bridge, about 150 lines. Parakeet got the same treatment
- Port 80, not 8123. This Home Assistant OS refuses the port every guide mentions
- A year of history, not ten days. Home Assistant's recorder deletes everything older than ten
  days by default, every night at 4:12, so the first weeks of a house are gone before anyone thinks
  to look, and after that they only live in backups until the rotation takes those too.
  `packages/recorder.yaml` keeps a year of everything, about 46 MB a day here, and the first wall
  it'll hit is Home Assistant Cloud's 5 GB backup limit, months out. I'd rather the old history get
  an archive of its own by then than keep less of it

Next: back to [the README](../README.md), or [how the house decides](control.md).
