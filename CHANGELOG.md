# Changelog

## 1.7.0 – 2026-12-28

The server counts how many servers use the repository, without keeping who they are.

- **Usage count:** `azentrius-packages-stats` counts, once a day and from the web server's access log,
  the addresses that ask for updates, that take a package (by version) and that set the repository up.
  Only the sums are kept; no address, hashed or not, and no complete user agent is stored. The add-ons
  themselves report nothing. It runs as a user of its own, without network and without access to the
  signing key.
- **Plausible (optional):** with a site set in `/etc/azentrius-packages/stats.env`, the day's sums are
  shown in a Plausible on the same server, under numbered stand-ins instead of addresses.
- **Access log:** the site has a log of its own, deleted after about nine days instead of two weeks.
- The web page and the README say what is counted. The package `azentrius-repository` is unchanged
  apart from its version.

## 1.6.3 – 2026-12-26

The catalog knows the menu editor of Host Settings.

- **Catalog:** Cockpit's Applications page describes Host Settings with its second tab, Cockpit,
  which arranges Cockpit's own menu for all users or just for yourself, as its metainfo does since
  0.4.0. In English and German. The other entries are level with their add-ons already, and the
  package is unchanged apart from the catalog.

## 1.6.2 – 2026-11-01

The catalog describes Status Board 0.4.0, Host Settings 0.3.0, Update Gaps 0.7.2 and Cron Jobs
2.11.0, and says for every add-on what it covers and where it stops.

- **Catalog:** each entry joins the paragraphs of its add-on's metainfo, as the catalog's own
  comment asks: Status Board with what needs attention, the coverage and the target profiles
  first, and the deprecated host switcher as a limit; Host Settings with the target profile, the
  coverage messages and the watchdog, and that neither a channel nor the watchdog shows that
  someone read a message; Security Monitor for Debian and Ubuntu, assessed from the server's own
  data with no port tested from outside; Update Gaps working from apt and dpkg on Debian and
  Ubuntu, with no complete inventory of security issues; Image Update Monitor changing only
  containers started with Docker Compose, with dumps that are no complete backup; Cron Jobs with
  exit code and output only for the runs it records. Security Monitor and Image Update Monitor
  take the clarified texts of their `main`, which hold for their released versions as well. In
  English and German. The package is unchanged apart from the catalog.

## 1.6.1 – 2026-11-01

The catalog describes what Status Board 0.3.0, Security Monitor 0.4.0 and Host Settings 0.2.0 do.

- **Catalog:** Cockpit's Applications page describes Status Board with hosts that do not answer,
  locked SSH keys, add-ons missing on a host and out-of-date data, the tab "Needs attention" with
  its tasks, the roles from the target profile that Host Settings sends, the coverage per host and
  the planned scope; Security Monitor with fail2ban (what each jail watches and bans, and where
  Docker forwards published ports past a ban) and its status for Status Board and Cockpit's menu,
  without addresses or user names; and Host Settings with the signal to an external watchdog
  (Healthchecks or Uptime Kuma) after every run. In English and German.
- **Tests:** the repository set-up is also tested on Rocky Linux and AlmaLinux 9 and 10, with the
  repository's real key imported first; the README says so. The package is unchanged apart from
  the catalog.

## 1.6.0 – 2026-10-23

The repository serves Host Settings.

- **Server:** the sync takes the releases of
  [Azentrius/cockpit-host-settings](https://github.com/Azentrius/cockpit-host-settings), with the
  same checks as for every add-on (SHA256SUMS, the digest GitHub reports, the build provenance of
  its own release workflow). Its releases carry a `.deb` and a `.rpm`.
- **Catalog:** Cockpit lists Host Settings (`cockpit-host-settings`) under Applications, in step
  with the add-on's metainfo. It belongs on each server that should send messages.

## 1.5.1 – 2026-10-23

The catalog describes what Update Gaps and Status Board do now, and the README says more exactly
how packages get into the repository.

- **Catalog:** Cockpit's Applications page describes Update Gaps with its newer checks (packages
  dpkg left half done, room in /boot for the next kernel, CPU vulnerabilities, firmware updates,
  snaps, expired signing keys of the sources, failed runs of the automatic updates), since when each
  finding has been there, phased updates, acknowledged findings and the optional network data; and
  Status Board with the entries of a tile, the switch for what needs attention and the hint that
  another host runs a newer version of an add-on. In English and German.
- **README:** Update Gaps and Security Monitor release only a `.deb`; the digest GitHub reports is
  compared when GitHub reports one; `azentrius-packages add` puts packages in without the checks
  and is a way out for root on the server only; the signing key has no passphrase and does not
  expire, only file permissions protect it; a new add-on also needs `server/setup.sh` run again on
  the server, since only that installs the tool with the new entry in `REPOS`.

## 1.5.0 – 2026-10-21

The repository serves Security Monitor.

- **Server:** the sync takes the releases of
  [Azentrius/cockpit-security-monitor](https://github.com/Azentrius/cockpit-security-monitor), with
  the same checks as for every add-on (SHA256SUMS, the digest GitHub reports, the build provenance
  of its own release workflow).
- **Catalog:** Cockpit lists Security Monitor (`cockpit-security-monitor`) under Applications, in
  step with the add-on's metainfo. Its 0.1 releases carry only a `.deb`: on Fedora and RHEL the
  entry shows up, but dnf finds no package to install. README and the web page say "Debian and
  Ubuntu only".

## 1.4.0 – 2026-10-21

The repository serves Status Board.

- **Server:** the sync takes the releases of
  [Azentrius/cockpit-status-board](https://github.com/Azentrius/cockpit-status-board), with the same
  checks as for every add-on (SHA256SUMS, the digest GitHub reports, the build provenance of its own
  release workflow).
- **Catalog:** Cockpit lists Status Board (`cockpit-status-board`) under Applications, in step with
  the add-on's metainfo. Its releases carry a `.deb` and an `.rpm`. It belongs on the Cockpit host
  from which the others are reached; README and the web page say so.

## 1.3.0 – 2026-10-20

The repository serves Update Gaps.

- **Server:** the sync takes the releases of
  [Azentrius/cockpit-update-gaps](https://github.com/Azentrius/cockpit-update-gaps), with the same
  checks as for every add-on (SHA256SUMS, the digest GitHub reports, the build provenance of its own
  release workflow).
- **Catalog:** Cockpit lists Update Gaps (`cockpit-update-gaps`) under Applications, in step with
  the add-on's metainfo. Its releases carry only a `.deb` so far: on Fedora and RHEL the entry shows
  up, but dnf finds no package to install. README and the web page say "Debian and Ubuntu only".

## 1.2.0 – 2026-10-18

The repository has a new address: **https://packages.azentrius.com**.

- **`azentrius-repository`** points apt and dnf at `https://packages.azentrius.com/apt` and
  `https://packages.azentrius.com/rpm`. Servers that installed an earlier version move over with
  this update; until then packages.azentrius.de keeps serving the same files, without a redirect.
- The signing key stays the same (fingerprint `D264 AD8E ABB3 6515 FCD4 FA58 6076 85C4 2A3F C9E7`),
  including its user ID `packages@azentrius.de`.
- Maintainer address: support@azentrius.com.
- **Server:** the nginx site answers under both names; paths and the certificate keep the first
  name, so `server/setup.sh` updates an existing set-up in place. README, SECURITY, NOTICE and the
  web page name the new address.

## 1.1.0 – 2026-10-16

Image Update Monitor has a new package name.

- **Catalog:** the add-on is listed as Image Update Monitor, the same in every language, with the
  package `cockpit-image-update-monitor`, which replaces `cockpit-image-updates`. README and the web page
  say the same.
- `tools/build-packages.sh` is the new shared version, which can name packages a package replaces
  (`CONFLICTS`); `azentrius-repository` sets none.

## 1.0.0 – 2026-10-16

The package repository of the Azentrius Cockpit add-ons, packages.azentrius.de.

- `azentrius-repository` (`.deb` and `.rpm`) adds the repository to apt or dnf with its signing key
  (`/usr/share/keyrings/azentrius.asc`) and installs an AppStream catalog
  (`/usr/share/swcatalog/xml/azentrius.xml`), so Cockpit lists Cron Jobs (`cockpit-cronjobs`) and
  Image updates (`cockpit-image-updates`) under Applications. Removing it takes the repository out
  of apt and dnf again.
- `server/azentrius-packages.py` fills the repository from the GitHub releases of the add-ons: it adds a
  package only if its SHA-256 matches `SHA256SUMS` and the digest GitHub reports, and if
  `gh attestation verify` confirms that the release workflow of its own repository built it. It
  signs the RPMs and the APT metadata with a key that stays on the server.
- `server/setup.sh` sets up the server: tools, service user, signing key, nginx with a Let's Encrypt
  certificate, and an hourly timer.
