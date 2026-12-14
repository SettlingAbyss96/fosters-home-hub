# What the house can actually see

*Level 2 to 3. Every signal the house has, what it really says, how late, and how far to trust it.
The estimates built on top of them are in [control.md](control.md).*

The house has very few sensors in the usual sense: one PIR in the Hub, wherever the Hub is, a few
door sensors and a doorbell if there are any. Everything else it knows, it works out. From the
controls side that's state estimation, where you can't put a sensor on the thing you care about ("is
he asleep", "is someone in"), so you watch what you can measure and reason backwards.

## The signals

Roughly from fastest to slowest. Anything that triggers has to come from the top half:

| Signal | What it really says | How late | Trust |
|---|---|---|---|
| Phone Shortcuts (Wi-Fi joined, charger, alarm stopped, car parked) | That exact thing, the moment it happens | Instant | High, but only the ones set up on the phone |
| Door sensors | That door moved. The front one is the truth for leaving and arriving | Under a second | High |
| A light switched | Someone touched it, if no automation did (see below) | About a second (Matter) | High |
| Doorbell ring, motion, faces | Someone's at the door. Faces are a guess | A second or two | Ring: high. Motion: medium. Face: "looks like" |
| Hub motion | Someone moved in front of the Hub. Or the robot vacuum rolled past | A second, then 30 s to clear | Medium |
| Computer input and lock (HASS.Agent) | Hands on the keyboard. Touched in the last 5 minutes is someone at the desk (`binary_sensor.computer_in_use`), in the last 90 s someone up for the alarm. The screen on says nothing, Windows wakes itself | 15 s | High for input, none for the screen |
| Desk and lamp watts (plugs) | Something's on. Not who | Seconds | High for "on", useless for "who" |
| TV (Android Debug Bridge) | What's on, playing or paused | 5 to 10 s | High |
| Washer (LG ThinQ) | Running, done, what went wrong | Seconds to a minute, cloud | High |
| Printers | Everything, in detail | Seconds | High |
| Phone app sensors (charging, Focus, SSID) | The same things Shortcuts say, eventually | Whenever the phone feels like waking the app | Low on timing |
| Phone GPS (person.resident) | Roughly where the phone is | Minutes, and it wanders | Medium. Never alone |
| Oura ring | How the night actually went | Hours. Only after it syncs | The best truth there is, after the fact |

## Who switched that light

This is the most useful thing in the whole system and nobody talks about it. "The kitchen light came
on" splits into three very different facts:

- an automation did it, which means nothing about people
- the dashboard did it, so someone with my login, possibly not home
- the wall switch did it, and **a person is standing in that room right now**

Without this, "no sign of life for 40 minutes" fails the moment the house dims its own lights. Home
Assistant's context isn't enough to tell them apart, since an automation started by the clock leaves
no parent on what it changes and a light reporting back late from a fade carries no context at all.
So every light command is written down before it's sent, and a change that doesn't match a recent
one is a person ([control.md](control.md)).

## Combining signals

Put two or three signals together and some conclusions stop being guesses:

| When | Then | Used in |
|---|---|---|
| Away, no guests, a wall switch flips | Someone's inside who isn't you | `security.yaml` |
| Away, no guests, the computer unlocked and used | Same, and they're at the desk | `security.yaml` |
| Away, and the desk is still drawing power 30 min later | It got left on | Phone offers lock or sleep |
| The washer said done 45 minutes ago and still says done | The laundry's still in it | One reminder, then another |
| A face match while you're out | Probably that person. Probably | Notification, hedged |

Nothing ever flips the house into or out of Away on one weak signal. It takes two things that can't
both be wrong the same way, and that's easy to get wrong. The phone's GPS and the phone joining the
Wi-Fi look like two signals, but they're one phone, and the day it spends an afternoon somewhere
without you both are wrong together. The front door doesn't care where the phone is. How leaving and
arriving use all this is in [routines.md](routines.md).

## Asleep

The fuzzy one, and it's a Bayes filter ([control.md](control.md)). The ring can't be a trigger,
because it syncs when its app wakes up and its newest heart rate is usually hours old, but it makes
a good answer key. Every morning its real bedtime gets compared with when the house first said
asleep, and the gap goes in `sensor.asleep_guess_error`.

"At the desk" counts as typing, and typing tells the filter you're awake a thousand to one, so a
false one spoils the whole night. A locked laptop charging sits at 35 to 40 W here and the desk in
use draws 55 to 95 W, so the line's at 50 W (`input_number.desk_in_use_watts`, set yours a little
over what your desk draws locked) with 5 W of hysteresis. Even then the plug only counts alongside
the computer unlocked, its screen on and touched in the last half hour. Once the bedroom radar node
is up, the radar takes over from the plug.

## Reading the phone through Shortcuts

The app's own sensors are fine for "where's the phone, roughly" and terrible for "right now",
because iOS decides when the app gets to wake up. Each Shortcuts personal automation made on the
phone runs one script here (`packages/inference.yaml`), and on Android, Tasker can run the same
ones:

| On the phone | Runs | What the house does with it |
|---|---|---|
| Wi-Fi: joins your network | Phone joined the home Wi-Fi | Arrival |
| Wi-Fi: leaves your network | Phone left the home Wi-Fi | Leaving, the moment the door's check says nobody's in |
| CarPlay or the car's Bluetooth: disconnects / connects | Car parked / car started | Parking counts like the Wi-Fi on the way in, starting is leaving |
| Charger: connected / disconnected | Phone went on / came off the charger | A fact for "probably asleep", a sign of life |
| Alarm: any, is stopped / is snoozed | Phone alarm stopped / snoozed | A sign of life (not "up", people stop alarms in their sleep) |
| Sleep: bedtime begins / waking up | Phone says bedtime / waking up | Logged, for the asleep sensor to learn from |

## Sensors worth buying

I don't want a drawer of sensors that each tell the house something it never uses, so the rule is
one sensor per decision it changes. What it can't see yet is who's in bed, showers, and which room
anyone's in, and the radar nodes in [esp32.md](esp32.md) are for that.

Door and leak sensors are Aqara's Zigbee ones, because for those a battery and Zigbee beat a USB
cable. They pair to the G410 doorbell's chime, which is already a Zigbee hub and passes them on over
its Matter bridge. A Zigbee stick for Home Assistant itself is the better answer the day there are
ten sensors, and I'd skip the Thread versions, because Home Assistant here has no Thread network of
its own.
