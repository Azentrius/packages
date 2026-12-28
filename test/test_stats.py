# SPDX-License-Identifier: Apache-2.0
"""azentrius-packages-stats on made-up log lines (documentation addresses only)."""
import contextlib
import datetime
import gzip
import http.server
import importlib.util
import io
import json
import pathlib
import tempfile
import threading
import unittest

SERVER = pathlib.Path(__file__).resolve().parent.parent / "server" / "azentrius-packages-stats.py"
spec = importlib.util.spec_from_file_location("stats", SERVER)
stats = importlib.util.module_from_spec(spec)
spec.loader.exec_module(stats)

APT = "Debian APT-HTTP/1.3 (3.0.4) non-interactive"
DNF = "libdnf (Fedora Linux 44; server; Linux.x86_64)"
IN_RELEASE = "/apt/dists/stable/InRelease"
REPOMD = "/rpm/repodata/repomd.xml"
CRON = "/apt/pool/main/cockpit-cronjobs_2.11.1-1_all.deb"
TODAY = datetime.date(2026, 12, 20)


def line(day, address, path=IN_RELEASE, agent=APT, status=200, method="GET"):
    return (f'{address} - - [{day:02d}/Dec/2026:10:00:00 +0000] "{method} {path} HTTP/1.1" {status} 10 "-" '
            f'"{agent}"\n')


class Stats(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.dir = pathlib.Path(folder.name)
        (self.dir / "repo/apt/pool/main").mkdir(parents=True)
        (self.dir / "repo/rpm").mkdir()
        (self.dir / "repo" / CRON[1:]).touch()
        (self.dir / "repo/rpm/cockpit-cronjobs-2.11.1-1.noarch.rpm").touch()
        (self.dir / "state").mkdir()
        saved = {k: getattr(stats, k) for k in
                 ("ROOT", "LOGS", "STATE", "EXCLUDE", "PLAUSIBLE_URL", "PLAUSIBLE_SITE")}
        self.addCleanup(lambda: [setattr(stats, k, v) for k, v in saved.items()])
        stats.ROOT, stats.STATE = self.dir / "repo", self.dir / "state"
        stats.LOGS, stats.EXCLUDE = str(self.dir / "access.log*"), self.dir / "exclude"

    def log(self, *lines, name="access.log"):
        opener = gzip.open if name.endswith(".gz") else open
        with opener(self.dir / name, "wt", encoding="utf-8") as f:
            f.writelines(lines)

    def quiet(self, function, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            function(*args)
        return out.getvalue()

    def count(self):
        self.quiet(stats.count, TODAY)
        return {r["day"][-2:]: r for r in stats.read_daily()}

    def test_counts_addresses_once_and_by_the_time_in_the_line(self):
        self.log(line(17, "192.0.2.9"), line(18, "192.0.2.1"), name="access.log.2.gz")
        self.log(line(18, "192.0.2.1"), line(18, "192.0.2.2", status=304), line(18, "192.0.2.3", REPOMD, DNF),
                 line(18, "192.0.2.1", CRON), line(18, "192.0.2.1", CRON, status=206),
                 line(18, "192.0.2.3", "/rpm/cockpit-cronjobs-2.11.1-1.noarch.rpm", DNF),
                 line(18, "192.0.2.4", "/azentrius-repository.deb", "curl/8.0"), name="access.log.1")
        self.log(line(20, "192.0.2.1"))
        days = self.count()
        self.assertEqual(sorted(days), ["18", "19"])   # the 17th may have begun before the log
        self.assertEqual(days["18"]["active"], {"apt": 2, "dnf": 1, "all": 3})
        self.assertEqual(days["18"]["systems"], {"apt": {"apt 3.0": 2}, "dnf": {"Fedora Linux 44": 1}})
        self.assertEqual(days["18"]["packages"], {"cockpit-cronjobs": {"2.11.1": 2}})
        self.assertEqual(days["18"]["setup"], 1)
        self.assertIsNone(days["18"]["week"])
        self.assertEqual(days["19"]["active"]["all"], 0)

    def test_leaves_out_what_is_no_server_or_not_in_the_repository(self):
        self.log(line(17, "192.0.2.1"),
                 line(18, "192.0.2.1", agent="Mozilla/5.0"), line(18, "192.0.2.2", status=404),
                 line(18, "192.0.2.3", method="HEAD"), line(18, "192.0.2.4", REPOMD),
                 line(18, "192.0.2.5", "/apt/pool/main/made-up_1.0.0-1_all.deb"),
                 line(18, "192.0.2.6", CRON, "curl/8.0"), line(18, "192.0.2.7", "/azentrius-repository.deb", "a bot"),
                 "rubbish\n", line(18, "not-an-address"), line(18, "192.0.2.8", agent='x\\x22 200 1 \\x22'))
        day = self.count()["18"]
        self.assertEqual((day["active"]["all"], day["packages"], day["setup"]), (0, {}, 0))

    def test_own_servers_and_ipv6_networks(self):
        stats.EXCLUDE.write_text("# mine\n192.0.2.1\n2001:db8:1::/48 # home\n", encoding="utf-8")
        self.log(line(17, "192.0.2.1"), line(18, "192.0.2.1"), line(18, "2001:db8:1::5"),
                 line(18, "2001:db8:2::1"), line(18, "2001:db8:2::2"), line(18, "2001:db8:2:1::1"))
        self.assertEqual(self.count()["18"]["active"]["all"], 2)

    def test_week_needs_the_whole_week_in_the_log(self):
        self.log(*(line(d, "192.0.2.1") for d in range(12, 20)), line(15, "192.0.2.2"), line(19, "192.0.2.3", CRON))
        days = self.count()
        self.assertIsNone(days["18"]["week"])   # the 12th, its first day, may be incomplete
        self.assertEqual(days["19"]["week"],
                         {"active": 2, "regular": 1, "packages": {"cockpit-cronjobs": {"2.11.1": 1}}})

    def test_counts_a_day_once_and_keeps_old_days(self):
        self.log(line(17, "192.0.2.1"), line(18, "192.0.2.1"))
        self.count()
        self.log(line(18, "192.0.2.1"), line(19, "192.0.2.1"), line(19, "192.0.2.2"))
        self.quiet(stats.count, TODAY + datetime.timedelta(1))
        self.assertEqual([(r["day"][-2:], r["active"]["all"]) for r in stats.read_daily()],
                         [("18", 1), ("19", 0), ("20", 0)])

    def test_an_unreadable_result_is_not_overwritten(self):
        self.log(line(17, "192.0.2.1"), line(18, "192.0.2.1"))
        daily = stats.STATE / "daily.jsonl"
        daily.write_text("{broken\n", encoding="utf-8")
        with self.assertRaises(ValueError):
            stats.count(TODAY)
        self.assertEqual(daily.read_text(encoding="utf-8"), "{broken\n")

    def test_no_address_is_written(self):
        self.log(line(17, "192.0.2.77"), line(18, "192.0.2.77"), line(18, "192.0.2.77", CRON, "Debian APT-HTTP/1.3 (secret)"),
                 line(20, "192.0.2.77", agent="Debian APT-HTTP/1.3 (secret)"))
        self.count()
        for path in stats.STATE.iterdir():
            text = path.read_text(encoding="utf-8")
            self.assertNotIn("192.0.2", text)
            self.assertNotIn("secret", text)

    def test_systems_have_a_limit(self):
        self.log(line(17, "192.0.2.1"),
                 *(line(18, f"192.0.2.{i}", agent=f"Debian APT-HTTP/1.3 (1.{i}.1)") for i in range(1, 60)))
        systems = self.count()["18"]["systems"]["apt"]
        self.assertEqual((len(systems), systems["other"]), (stats.MAX_SYSTEMS + 1, 59 - stats.MAX_SYSTEMS))

    def plausible(self, dropped=False):
        got = []

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                got.append((self.headers["X-Forwarded-For"], body))
                self.send_response(202)
                if dropped:
                    self.send_header("x-plausible-dropped", "1")
                self.end_headers()

            def log_message(self, *args):
                pass

        server = http.server.HTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        stats.PLAUSIBLE_URL, stats.PLAUSIBLE_SITE = f"http://127.0.0.1:{server.server_port}", "packages.example"
        return got

    def test_plausible_gets_each_server_once_as_a_stand_in(self):
        got = self.plausible()
        # .1 has two systems, .3 asks with apt and dnf.
        self.log(line(17, "192.0.2.1"), line(20, "192.0.2.1"), line(20, "192.0.2.1", agent="Debian APT-HTTP/1.3 (2.8.4)"),
                 line(20, "192.0.2.2"), line(20, "192.0.2.3"), line(20, "192.0.2.3", REPOMD, DNF),
                 line(20, "192.0.2.4", REPOMD, DNF), line(20, "192.0.2.2", CRON))
        self.count()
        late = datetime.datetime(2026, 12, 20, 23, 50)
        self.quiet(stats.send, late.replace(hour=9))
        self.assertEqual(got, [])
        self.quiet(stats.send, late)
        views = [(a, b) for a, b in got if b["name"] == "pageview"]
        by_page = {p: {a for a, b in views if b["url"].endswith(p)} for p in ("/apt", "/dnf")}
        self.assertEqual((len(by_page["/apt"]), len(by_page["/dnf"]), len({a for a, _ in views})), (3, 2, 4))
        self.assertTrue(all(a.startswith("10.0.0.") for a, _ in got))
        self.assertEqual([b["props"] for _, b in got if b["name"] == "Package download"],
                         [{"package": "cockpit-cronjobs", "version": "2.11.1"}])
        n = len(got)
        self.quiet(stats.send, late)
        self.assertEqual(len(got), n)   # once a day

    def test_plausible_refusals_and_old_sums_are_errors(self):
        self.plausible(dropped=True)
        self.log(line(17, "192.0.2.1"), line(20, "192.0.2.1"))
        self.count()
        with self.assertRaisesRegex(RuntimeError, "of 2026-12-20"):
            stats.send(datetime.datetime(2026, 12, 21, 23, 50))
        with self.assertRaisesRegex(RuntimeError, "dropped 1 of 1"):
            self.quiet(stats.send, datetime.datetime(2026, 12, 20, 23, 50))
        with self.assertRaisesRegex(RuntimeError, "is there a site"):
            stats.send(datetime.datetime(2026, 12, 20, 9), True)

    def test_nothing_is_sent_without_a_site(self):
        stats.PLAUSIBLE_SITE = ""
        self.assertIn("nothing sent", self.quiet(stats.send, datetime.datetime(2026, 12, 20, 23, 50)))

    def test_show(self):
        self.assertIn("Nothing counted yet", self.quiet(stats.show))
        self.log(*(line(d, "192.0.2.1") for d in range(1, 20)), line(19, "192.0.2.1", CRON))
        self.count()
        out = self.quiet(stats.show)
        self.assertIn("2026-W51", out)
        self.assertIn("cockpit-cronjobs: 2.11.1 1", out)


if __name__ == "__main__":
    unittest.main()
