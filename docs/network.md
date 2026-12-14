# Addresses on the home network

Home Assistant's Android TV integration only knows a TV by its IP and has no way to change it, so a
TV that comes back from a power cut on a new address just sits there retrying the old one. The fix
is a reservation on the router, and these are the ones that need it:

| Device | Why |
|---|---|
| The Hub | Home Assistant reaches Kokoro and Parakeet on it by address (`hub.address` in `house.toml`), because a name looked up over mDNS fails now and then, and every failure is a deaf or a mute assistant |
| The Home Assistant VM | the phone's app and HASS.Agent are set up with its address |
| A Fire TV | known only by address (`fire_tv.address`) |
| A Klipper printer | Moonraker is added by address (`klipper.moonraker`) |
| A Bambu printer | it's found by discovery, but a fixed address helps when discovery doesn't |

Everything else finds itself or gets found, and can have whatever the router gives it.

The bridge on the Hub (`host/20-bridge.sh`) is pinned to the Ethernet port's own MAC. Without that,
the bridge takes the lowest MAC among its ports, the VM's virtual NIC is lower, and the Hub's address
would change every time the VM started.

I like a block of addresses per kind of device, network gear at the bottom, then the server, then
TVs and so on, so a glance at an address says what it is. Some routers insist that a reservation
falls inside the DHCP pool, in which case the pool has to cover the blocks too.

## Moving to it

Reservations only apply when a device next asks for a lease, so reboot the Hub (the VM comes back
with it) and restart the TV after setting them. Then put the new addresses in `house.toml` and run
`tools/ha-apps.sh`, which removes the TV's entry for its old address and adds it again at the new
one.

The speech engines are the one thing it can't move, since a Wyoming entry has no way to change its
address. If the Hub's address changes, delete the kokoro and parakeet entries (Settings, Devices and
services, Wyoming) first, and the deploy adds them back at the new one.
