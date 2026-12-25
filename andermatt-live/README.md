# Andermatt Live

A Home Assistant integration for the lifts, slopes, snow and car parks of
**Andermatt+Sedrun+Disentis**, read from the resort's
[A+S+D Live Dashboard](https://live.andermatt-sedrun-disentis.ch).

Not affiliated with Andermatt-Sedrun Sport AG. The dashboard has no API: its
pages are read the way a browser gets them, three per sector every 10 minutes.
The site was a beta at `beta.andermatt-sedrun-disentis.ch` until December 2026
and can still change; the live checks (below) notice when it does.

## Entities

One device per sector (Gemsstock, Andermatt-Oberalppass, Oberalppass-Dieni,
Sedrun, Disentis), with:

| Entity | What |
|---|---|
| *Open* | On while at least one of the sector's lifts runs |
| A binary sensor per lift, e.g. *15 Gemsstock-Bahn* | Open or closed, with `number`, `kind`, `status` (`open`, `closed` or `preparing`), `first_ride` and `last_ride` |
| A binary sensor per slope, e.g. *70 Sonnenpiste* | Open or closed, with `status`, `difficulty` (blue, red, black, freeride) and `length` in m |
| *Lifts open*, *Slopes open* | Counts, with the `total` and how many are `preparing` |
| *Slopes open length* | In km, with the `total` |
| *Snow depth*, *New snow 24 h* | cm, as the resort reports them |
| A sensor per car park, e.g. *PP Gemsstock/Nordic* | `free` or `full` (full or closed), with the site's `text` |

Whether something is open comes from the status class of its row on the site,
not from its German label. *In preparation* ("Vorbereitung", about to open) is
a status of its own: off, like closed, as the site doesn't count it as open,
but kept apart in `status` and in the `preparing` counts. A lift or slope the
site stops listing becomes unavailable; one it adds appears after a reload.
When the site can't be read, everything is unavailable rather than closed, and
the log says why: a lifts page without any lifts, or the site refusing the
request (HTTP 403 or 429, or its bot check's "Please wait while your request is
being verified" page, which comes with HTTP 200). On busy mornings the site can
take up to a minute per page; each is waited for up to 90 seconds, so an update
of all five sectors can then take several minutes.

## Setup

Choose the sectors when adding the integration (Gemsstock and
Andermatt-Oberalppass are suggested); change them later under *Configure*.

## Installing

HACS installs only Alert Pills from this repository (`custom_components/` at
its root), so this one is copied over SSH: `scripts/deploy.sh` (settings in
`.deploy.env`, from `.deploy.env.example`) copies it to Home Assistant, checks
the configuration before swapping the files in, and offers to restart.

## Development

From the repository root:

```bash
task test:andermatt-live        # against saved pages, in its own venv
task test:andermatt-live:live   # against the real site
```

`tests/fixtures` holds pages saved from the site on 22 November 2026, when only
Gemsstock was open. The *Andermatt Live checks* workflow runs `tests_live`
twice a day, on the home runner, and opens an issue (label
`andermatt-live-checks`) when it fails.
The pages it read are then kept with the run for 30 days (artifact
`live-dashboard-pages`, named like the fixtures), as the site may look fine
again by the time anyone looks. `ANDERMATT_LIVE_PAGES=<folder>` keeps them
on a local run too.

## Home runner

The live checks run on a GitHub Actions runner at home, in an LXC on Proxmox,
with the label `home`. From home the Live Dashboard serves its real pages; it
puts GitHub's own runners behind a bot check now and then ("One moment,
please..."). Pull requests from forks still run on GitHub's runners: the
repository is public, and their code is not to run at home.

1. **Container.** A Debian 13 template (`pveam update`, then
   `pveam available --section system | grep debian-13`), unprivileged, with
   nesting for systemd:

   ```bash
   pct create <id> local:vztmpl/<debian-13 template> --hostname gha-runner \
     --unprivileged 1 --features nesting=1 --cores 1 --memory 2048 --swap 512 \
     --rootfs local-lvm:8 --net0 name=eth0,bridge=vmbr0,ip=dhcp --onboot 1
   pct start <id>
   ```

   It needs the internet and nothing else at home: put it on its own VLAN
   (`tag=<vlan>` on `--net0`) or firewall it to outgoing internet only.
2. **Token.** Settings > Actions > Runners > *New self-hosted runner*, Linux:
   copy the token from its `config.sh` line (valid for an hour, used once).
3. **Runner.** Copy `scripts/setup-runner.sh` to the Proxmox host, then
   `pct push <id> setup-runner.sh /root/setup-runner.sh` and `pct enter <id>`,
   and as root in the container:

   ```bash
   read -rs RUNNER_TOKEN && export RUNNER_TOKEN
   bash /root/setup-runner.sh
   ```

   It installs git, gh, jq and the latest runner (checked against GitHub's
   SHA-256), registers it with the label `home` and starts it as a service,
   on every boot too. It shows as *Idle* under Settings > Actions > Runners.
   Running the script again only updates the container's packages; the
   runner updates itself.
4. **Forks.** Settings > Actions > General > *Approval for running fork pull
   request workflows*: require approval for all external contributors.

While the runner is off, the checks wait for it (a scheduled run gives up
after 24 hours) rather than running elsewhere.
