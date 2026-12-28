#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Counts how many servers use packages.azentrius.com, without keeping who they are.

    azentrius-packages-stats count         count the finished days in the access log, and today so far
    azentrius-packages-stats send          show today's numbers in Plausible (does nothing without a site)
    azentrius-packages-stats send --test   send one page view and say whether Plausible took it
    azentrius-packages-stats show          the numbers by week

Only sums are kept: no addresses (hashed neither), no complete user agents, no times. A day is counted
once it is over and the log reaches back before it. Plausible gets numbered stand-ins, never an address.

Environment (defaults for public-host):
    AZPKG_ROOT            /var/www/packages.azentrius.de            the packages that count
    AZPKG_STATS_LOGS      /var/log/azentrius-packages/access.log*   access logs, space-separated patterns
    AZPKG_STATS_STATE     /var/lib/azentrius-packages-stats         daily.jsonl, today.json, sent.json
    AZPKG_STATS_EXCLUDE   /etc/azentrius-packages/stats-exclude     own servers, one address or network a line
    PLAUSIBLE_URL         http://127.0.0.1:8000
    PLAUSIBLE_SITE        the site's domain in Plausible; empty: nothing is sent
"""
import argparse
import collections
import datetime
import glob
import gzip
import ipaddress
import json
import os
import pathlib
import re
import sys
import urllib.request

ROOT = pathlib.Path(os.environ.get("AZPKG_ROOT", "/var/www/packages.azentrius.de"))
LOGS = os.environ.get("AZPKG_STATS_LOGS", "/var/log/azentrius-packages/access.log*")
STATE = pathlib.Path(os.environ.get("AZPKG_STATS_STATE", "/var/lib/azentrius-packages-stats"))
EXCLUDE = pathlib.Path(os.environ.get("AZPKG_STATS_EXCLUDE", "/etc/azentrius-packages/stats-exclude"))
PLAUSIBLE_URL = os.environ.get("PLAUSIBLE_URL", "http://127.0.0.1:8000")
PLAUSIBLE_SITE = os.environ.get("PLAUSIBLE_SITE", "")

# nginx's "combined" format. Inside quotes nginx writes a quote as \x22, so [^"]* is safe.
LINE = re.compile(r'(\S+) \S+ \S+ \[(\d\d)/(\w{3})/(\d{4}):[^\]]*\] '
                  r'"GET ([^ "]+)[^"]*" (\d{3}) \S+ "[^"]*" "([^"]*)"')
MONTHS = {m: i for i, m in enumerate(
    ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"), 1)}
INDEX = {"/apt/dists/stable/InRelease": "apt", "/rpm/repodata/repomd.xml": "dnf"}
SETUP = ("/azentrius-repository.deb", "/azentrius-repository.rpm")
APT_UA = re.compile(r"Debian APT-HTTP/\S+ \((\d\.\d{1,2})[.)~\w]")
DNF_UA = re.compile(r"libdnf \((Fedora Linux|Red Hat Enterprise Linux|Rocky Linux|AlmaLinux|"
                    r"CentOS Stream|Oracle Linux Server) (\d{1,2})[.;]")
# Whoever asks chooses the user agent, so the list of systems has a limit; the rest is "other".
MAX_SYSTEMS = 20
# Sent only shortly before midnight: Plausible files an event under the moment it arrives.
SEND_FROM_HOUR = 23
# Plausible wants a browser and drops what looks like a bot.
STAND_IN_UA = "Mozilla/5.0 (X11; Linux x86_64; rv:140.0) Gecko/20100101 Firefox/140.0"


def write(path, text):
    tmp = path.with_name("." + path.name + ".part")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


def packages_there():
    """Path in the log -> (package, version), for the packages that are in the repository."""
    found = {}
    for path in (ROOT / "apt" / "pool" / "main").glob("*.deb"):
        name, version = path.name.split("_")[:2]
        found["/apt/pool/main/" + path.name] = (name, version.rsplit("-", 1)[0])
    for path in (ROOT / "rpm").glob("*.rpm"):
        name, version = path.name.rsplit("-", 2)[:2]
        found["/rpm/" + path.name] = (name, version)
    return found


def excluded():
    if not EXCLUDE.exists():
        return []
    lines = (line.split("#")[0].strip() for line in EXCLUDE.read_text(encoding="utf-8").splitlines())
    return [ipaddress.ip_network(line, strict=False) for line in lines if line]


def client(address, own):
    """What counts as one server: an IPv4 address or an IPv6 /64. None: not to be counted."""
    try:
        ip = ipaddress.ip_address(address)
    except ValueError:
        return None
    if any(ip in network for network in own):
        return None
    return ip if ip.version == 4 else ipaddress.ip_network((ip, 64), strict=False)


def manager(agent):
    if "APT-HTTP" in agent:
        return "apt"
    if "dnf" in agent.lower():
        return "dnf"
    return None


def system(kind, agent):
    if kind == "apt":
        m = APT_UA.match(agent)
        return f"apt {m[1]}" if m else "other"
    m = DNF_UA.match(agent)
    return f"{m[1]} {m[2]}" if m else "other"


class Day:
    """The addresses of one day, in memory only."""

    def __init__(self):
        self.active = {"apt": set(), "dnf": set()}
        self.systems = {"apt": collections.defaultdict(set), "dnf": collections.defaultdict(set)}
        self.packages = collections.defaultdict(set)
        self.setup = set()


def read_logs():
    """(first day in the logs, {day: Day})"""
    there, own = packages_there(), excluded()
    days, first = collections.defaultdict(Day), None
    files = sorted({f for pattern in LOGS.split() for f in glob.glob(pattern)})
    if not files:
        raise RuntimeError(f"no access log at {LOGS}")
    for name in files:
        opener = gzip.open if name.endswith(".gz") else open
        with opener(name, "rt", encoding="utf-8", errors="replace") as lines:
            for line in lines:
                m = LINE.match(line)
                if not m or m[3] not in MONTHS:
                    continue
                address, day, month, year, path, status, agent = m.groups()
                date = datetime.date(int(year), MONTHS[month], int(day))
                first = min(first or date, date)
                kind = manager(agent)
                index = kind and INDEX.get(path) == kind and status in ("200", "304")
                package = there.get(path) if kind and status in ("200", "206") else None
                setup = path in SETUP and status == "200" and (kind or agent.startswith(("curl/", "Wget/")))
                if not (index or package or setup):
                    continue
                who = client(address, own)
                if who is None:
                    continue
                if index:
                    days[date].active[kind].add(who)
                    days[date].systems[kind][system(kind, agent)].add(who)
                if package:
                    days[date].packages[package].add(who)
                if setup:
                    days[date].setup.add(who)
    return first, days


def package_sums(sets):
    sums = {}
    for (name, version), who in sorted(sets.items()):
        sums.setdefault(name, {})[version] = len(who)
    return sums


def system_sums(systems):
    ranked = sorted(((n, w) for n, w in systems.items() if n != "other"), key=lambda e: (-len(e[1]), e[0]))
    sums = {name: len(who) for name, who in ranked[:MAX_SYSTEMS]}
    rest = set().union(systems.get("other", ()), *(who for _, who in ranked[MAX_SYSTEMS:]))
    if rest:
        sums["other"] = len(rest)
    return sums


def sums_of(date, days, first):
    day = days.get(date, Day())
    record = {
        "day": date.isoformat(),
        "active": {"apt": len(day.active["apt"]), "dnf": len(day.active["dnf"]),
                   "all": len(day.active["apt"] | day.active["dnf"])},
        "systems": {kind: system_sums(day.systems[kind]) for kind in ("apt", "dnf")},
        "packages": package_sums(day.packages),
        "setup": len(day.setup),
        "week": None,
    }
    # Sums of single days cannot be added up (the same server comes back), so the seven days are
    # counted from the log, and only when it covers all of them.
    span = [date - datetime.timedelta(n) for n in range(7)]
    if first < span[-1]:
        seen, packages = collections.Counter(), collections.defaultdict(set)
        for d in span:
            if d in days:
                seen.update(days[d].active["apt"] | days[d].active["dnf"])
                for package, who in days[d].packages.items():
                    packages[package] |= who
        record["week"] = {"active": len(seen), "regular": sum(n > 1 for n in seen.values()),
                          "packages": package_sums(packages)}
    return record


def read_daily():
    path = STATE / "daily.jsonl"
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


def count(today):
    records = read_daily()   # before the work: an unreadable file is never overwritten
    first, days = read_logs()
    if first is None:
        raise RuntimeError("the access log has no readable line")
    have = {r["day"] for r in records}
    new = []
    # The first day in the log may have begun before it.
    date = first + datetime.timedelta(1)
    while date < today:
        if date.isoformat() not in have:
            new.append(sums_of(date, days, first))
        date += datetime.timedelta(1)
    if new:
        records = sorted(records + new, key=lambda r: r["day"])
        write(STATE / "daily.jsonl", "".join(json.dumps(r) + "\n" for r in records))
    write(STATE / "today.json", json.dumps(sums_of(today, days, first)) + "\n")
    print("counted", ", ".join(r["day"] for r in new) or "no new finished day")


def events(record):
    """(number of the stand-in, event) for a day's sums; the numbers of a day overlap as the servers do."""
    base = "https://" + PLAUSIBLE_SITE
    active = record["active"]
    for kind, offset in (("apt", 0), ("dnf", active["all"] - active["dnf"])):
        # A server with two systems counts in both, so there are at least as many entries as servers.
        entries = [name for name, n in record["systems"][kind].items() for _ in range(n)]
        for i, name in enumerate(entries):
            yield offset + i % active[kind], {"name": "pageview", "url": f"{base}/{kind}", "props": {"system": name}}
    for package, versions in record["packages"].items():
        for version, n in versions.items():
            for i in range(n):
                yield i, {"name": "Package download", "url": base + "/", "interactive": False,
                          "props": {"package": package, "version": version}}
    for i in range(record["setup"]):
        yield i, {"name": "Repository setup", "url": base + "/", "interactive": False}


def post(number, event):
    """True if Plausible took the event. It tells visitors apart by address, so each gets a private one."""
    address = str(ipaddress.IPv4Address("10.0.0.1") + number)
    request = urllib.request.Request(
        PLAUSIBLE_URL.rstrip("/") + "/api/event", json.dumps(dict(event, domain=PLAUSIBLE_SITE)).encode(),
        {"Content-Type": "application/json", "User-Agent": STAND_IN_UA, "X-Forwarded-For": address})
    with urllib.request.urlopen(request, timeout=10) as answer:
        return answer.headers.get("x-plausible-dropped") is None


def send(now, test=False):
    if not PLAUSIBLE_SITE:
        print("no PLAUSIBLE_SITE, nothing sent")
        return
    if test:
        if not post(0, {"name": "pageview", "url": f"https://{PLAUSIBLE_SITE}/test"}):
            raise RuntimeError(f"Plausible dropped the event: is there a site {PLAUSIBLE_SITE}?")
        print("Plausible took the event")
        return
    today = now.date().isoformat()
    if now.hour < SEND_FROM_HOUR:
        print("the day is not nearly over, nothing sent")
        return
    record = json.loads((STATE / "today.json").read_text(encoding="utf-8"))
    if record["day"] != today:
        raise RuntimeError(f"today.json is of {record['day']}, nothing sent")
    sent = STATE / "sent.json"
    if sent.exists() and json.loads(sent.read_text(encoding="utf-8"))["day"] == today:
        print("already sent today")
        return
    # Noted first: a day that is cut short shows as a gap, never as twice the servers.
    write(sent, json.dumps({"day": today}) + "\n")
    taken = [post(number, event) for number, event in events(record)]
    print(f"sent {len(taken)} events")
    if not all(taken):
        raise RuntimeError(f"Plausible dropped {taken.count(False)} of {len(taken)} events")


def show():
    records = read_daily()
    if not records:
        print("Nothing counted yet: a day counts once it is over and the log reaches back before it.")
        return
    weeks = {}
    for r in records:
        year, week, _ = datetime.date.fromisoformat(r["day"]).isocalendar()
        weeks.setdefault(f"{year}-W{week:02d}", []).append(r)
    print(f"{'week':<10}{'days':>5}{'apt/day':>9}{'dnf/day':>9}{'regular':>9}{'change':>8}")
    before = None
    for name, rs in list(weeks.items())[-13:]:
        regular = next((r["week"]["regular"] for r in reversed(rs) if r["week"]), None)
        change = f"{(regular - before) / before:+.0%}" if regular is not None and before else ""
        apt, dnf = (round(sum(r["active"][k] for r in rs) / len(rs)) for k in ("apt", "dnf"))
        print(f"{name:<10}{len(rs):>5}{apt:>9}{dnf:>9}{'' if regular is None else regular:>9}{change:>8}")
        before = regular
    print("\nregular: addresses seen on at least two of the last seven days")
    last = next((r for r in reversed(records) if r["week"]), None)
    if last:
        print(f"\nAddresses that took a package in the seven days to {last['day']}:")
        for package, versions in last["week"]["packages"].items():
            print(f"  {package}: " + ", ".join(f"{v} {n}" for v, n in versions.items()))


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("count")
    sub.add_parser("send").add_argument("--test", action="store_true")
    sub.add_parser("show")
    args = parser.parse_args()
    now = datetime.datetime.now()
    if args.cmd == "count":
        count(now.date())
    elif args.cmd == "send":
        send(now, args.test)
    else:
        show()


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, ValueError) as e:
        sys.exit(f"failed: {e}")
