# Salt Fiber

A Home Assistant integration that reads the fibre status of a **Salt Fiber
Box** (Arcadyan, firmware v1.01.42a): link, the optical transceiver's
temperature and power, and when the fibre last came up.

It exists to catch the box's fibre drops (Nov 2026: a minute or so, one or two
a day, seen on the box's own page as `DISCONNECTED`) and to see whether they
follow the transceiver's temperature, which idles at 67–68 °C in the closed
cupboard, close to the 70 °C common optics are rated for.

Not affiliated with Salt. The box has no API: this reads the script behind its
*Overview > Fiber* page, the way the page does.

## Entities

One device, *Salt Fiber Box*:

| Entity | What |
|---|---|
| *Fiber link* | Connectivity: on while the box sees light on the fibre, with `upstream` and `downstream` (10G) |
| *Connected since* | When the fibre connection last came up: now minus the box's uptime. It moves on every drop, **even one shorter than a read**, as the box's uptime starts again at zero. Unknown while the link is down |
| *Transceiver temperature* | °C |
| *Optical Rx power* | dBm: light arriving from Salt. XGS-PON copes down to about −28 dBm; this box reads about −14.6 |
| *Optical Tx power*, *Laser bias current*, *Transceiver voltage* | Diagnostics: dBm, mA, V |
| *Firmware* | Diagnostic: the version the box's login page shows, e.g. `v1.01.42a build01`. Salt updates the box remotely and publishes no release notes, so this sensor's history is the only record of when an update landed. The device's firmware follows it while Home Assistant runs |

*Connected since* is held steady between reads (`SINCE_TOLERANCE`, 30 s):
reads land a second or two apart, and a new value every minute would look like
a drop each time.

When the box can't be read, everything is unavailable, and the log says why.

## Setup

Add *Salt Fiber* under Settings > Devices & services, with the box's address
(10.69.1.1 here, behind the UniFi router; Salt's factory default is
192.168.1.1), username (`admin`) and password. The setup reads the box once
before saving. The password stays in Home Assistant's config entry.

**The box allows one admin login at a time.** Each read logs in, reads and
logs out again (every 60 s, five requests), so the box's own page stays usable.
While you are logged in to it yourself, a read can fail (`err=2`): the entities
go unavailable for that minute and come back.

A wrong password stops the reads and asks for the login again (*Reconfigure*
in the repair notice): retrying it every minute would get the box to lock its
login after five wrong ones.

## How the box is read

Learned from its own pages (`js/global.js`), and recorded in
`custom_components/salt_fiber/box.py`:

1. `GET /login.htm`: every page hides a token in its last `data:` image
   (base64 from character 78, the text after 48 more characters).
2. `POST /login.cgi` with `httoken`, and `usr`/`pws` each hashed as SHA-512
   (hex) of their MD5 (hex). The box answers 302 to `/index.htm` and a `SID`
   cookie, or to `/login.htm?err=N`: 1 wrong login, 2 someone else logged in,
   3 bad token, 7 locked for a minute.
3. `GET /index.htm` for a fresh token.
4. `GET /cgi/cgi_pon_status.js?_tn=<index token>&_t=<ms>` **with index.htm as
   the Referer**: anything else is a 404. It returns JavaScript:
   `traciver_status`, `xgspon_phy_status` and `upTime`.
5. `POST /logout.cgi`.

The `SID` cookie is kept by hand: the box sets it for a bare IP address, which
aiohttp's cookie jar ignores.

## Tests

```bash
task test:salt-fiber
```

The integration runs in Home Assistant's test harness against a fake box that
is as strict as the real one (`tests/conftest.py`): the login page saved from
the box, a status script saved from it, and 404s for the wrong token or
Referer. Nothing touches the network.

## Deploy

As HACS only installs `custom_components/alert_pills` from this repo, copy it
over SSH, as for Andermatt Live:

```bash
cp .deploy.env.example .deploy.env   # once: HA_SSH, port and key
scripts/deploy.sh                    # copy, config check, ask to restart
```

## Pills

`dashboards/mobile-alerts/pills.py` reads it:

- **Salt fibre dropped**: on while the link is down, and for an hour after
  *Connected since* moves.
- **Salt Box running hot**: transceiver above 72 °C, off again at 70 °C
  (`FIBER_HOT`).
