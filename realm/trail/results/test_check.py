"""Offline journey, timing and evidence controls. No executable or saved results required."""
from contextlib import nullcontext
from copy import deepcopy
from functools import cache
from hashlib import sha256
import json
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from realm.trail.results import check
import journey_bench as bench

FIGHT = b"PR51 0 0 1 1700000000000 1 1 1 0 0 0 0 0 0 "  # The history of one fight, in front of the save.


def synthetic(old, outcome=1):
    """Fabricate simple combat results on real masks. No service or combat oracle."""
    x = old[:272]
    nodes, sites = bench.report(old)[:2]
    events = []
    hits, seed = bench.tape(x[20], x[249], x[250])
    spent, lost, wins, draws = 500, 0, 0, 0
    for turn, kind in hits:
        if kind == 1:
            x[7] -= 10
            x[90] |= 1
            draws += 14
            if outcome == 1:
                x[91] += 1
                x[5] -= 2
                wins += 1
            else:
                spent = turn
                x[5] = (0, 1, 18)[outcome - 2]
                lost = int(x[21] * (.30, .15, .05)[outcome - 2])
                if outcome == 2:
                    x[11], x[17:19] = 125, [0, 2]
            events.append([turn, 1, 1, 0, 0, outcome, 1, x[5]])
            if outcome != 1:
                break
        elif kind == 2:
            sites.append([x[251], bench.NOW, 0, 0, 2] + [1, 0, 0, 1] * 2)
            events.append([turn, 2, x[251], 0, 0, 2, 0, 0])
            x[251] += 1
            draws += 11
        elif kind == 3:
            nodes.append([x[251], 1, bench.NOW, 60, 0])
            events.append([turn, 3, x[251], 1, 60, 0, 0, 0])
            x[251] += 1
            draws += 2
        elif kind == 4:
            events.append([turn, 4, 0, 2, 0, 0, 1, 2])
            x[52] += 2
            x[253] += 1
            draws += 7
        elif kind == 5 and x[249] >= 12_000 and not x[250]:
            events.append([turn, 5, 1, 0, 0, 0, 0, 0])
            x[250] = 1
            draws += 1
        elif kind == 6:
            events.append([turn, 6, 2, 0, 0, 0, 0, 0])
            draws += 2
    for _ in range(draws):
        seed = bench.word(seed)
    x[0] += 1
    x[1] -= spent
    x[20] = seed
    x[21] -= lost
    x[22] += wins
    x[63] += 4 * wins
    x[64] += 4 * wins
    x[67] += wins
    summary = [bench.NOW, 500, spent, 1 + x[249] // 7500, x[249], old[250],
               4 * wins, wins, lost, 125, x[5]]
    x[249] += spent
    return bench.pack(x + [len(nodes)] + sum(nodes, []) + [len(sites)] + sum(sites, [])
                      + summary + [wins] + [0] * 11 + [len(events)] + sum(events, []))


@cache
def trajectory():
    campaign = bench.Campaign()
    commits = []
    for i in range(20):
        raw = synthetic(campaign.fields, 2 if i == 0 else 1)
        campaign.accept(raw)
        commits.append(raw.decode())
        campaign.counts["replays"] += 1
        if i < 19:
            list(campaign.prepare())
    return commits, campaign.result()


def run_data(scale=1):
    commits, result = trajectory()
    groups = []
    for number in range(1, 9):
        samples = []
        for cycle in range(5, 21):
            ns = ((number - 1) * 16 + cycle - 4) * scale * 1_000_000
            samples.append(dict(cycle=cycle, explore=ns, replay=ns // 10))
        groups.append(dict(process=number, ready_ns=number * 10**6, first_explore_ns=number * 2 * 10**6,
                           elapsed_ns=number * 10**9, peak_kib=1000 + number, **deepcopy(result),
                           responses_sha256="a" * 64, samples_ns=samples))
    return dict(binary_sha256="b" * 64, warmups=4, journeys=commits.copy(), processes=groups)


class Projection(unittest.TestCase):
    def test_tapes(self):
        # Independent examples in realm/trail/src/tests.rt, including one-shot cursor shifts.
        for progress, exits, seed, hits, end in (
            (0, 0, 0, [], 3512527160),
            (0, 0, 1513, [(16, 3), (18, 1), (18, 2), (72, 1), (91, 3)], 3031995265),
            (0, 0, 253, [(1, 5), (51, 1), (68, 1)], 2682144668),
            (0, 3, 253, [(1, 6), (5, 3), (94, 1)], 2647103496),
            (29999, 1, 663, [(28, 5), (46, 6), (53, 2)], 282706169),
        ):
            self.assertEqual(bench.tape(seed, progress, exits, 100), (hits, end))
        self.assertEqual([bench.tier(p) for p in (7499, 7500, 14999, 15000, 22499, 22500, 30000)],
                         [1, 2, 2, 3, 3, 4, 4])

    def test_abort_and_return(self):
        c = bench.Campaign()
        self.assertEqual(c.form(), dict(rev=37, turns=500, tier=1))
        raw = synthetic(c.fields, 2)
        summary, events, abort = c.accept(raw)
        self.assertEqual(summary, [bench.NOW, 500, 411, 1, 5400, 0, 0, 0, 35, 125, 0])
        self.assertEqual([e[:3] for e in events], [[32, 2, 3], [316, 3, 4], [411, 1, 1]])
        page = ("<span>Save 38</span><h1>Knocked out</h1><h2>Tier 1 · 411 turns spent of 500 offered</h2>"
                "<strong>63,589 <span>/ 64,800</span>89 turns refunded · Lost 35 gold"
                "Health 125 → 0 HP<br>Exploration 5,400 → 5,811 / 30,000 turns"
                "+0 Melee XP · +0 character XP<small>Turn 32</small><h3>Site discovered</h3>"
                "<small>Turn 316</small><h3>Gathering spot</h3><small>Turn 411</small><h3>Ambush</h3>")
        bench.verify_page((200, page.encode()), c.fields, summary, events, abort)
        for key in ("Save 38", "Knocked out", "411 turns", "63,589", "89 turns", "5,811", "Turn 316"):
            with self.assertRaises(AssertionError):
                bench.verify_page((200, page.replace(key, "?").encode()), c.fields, summary, events, abort)
        steps = list(c.prepare())
        self.assertEqual([(path, form) for path, form, _ in steps], [
            (bench.RECOVER, dict(rev=38)), ("/play/travel", dict(rev=39, destination=1)),
            (bench.REST, dict(rev=40, pool=0, turns=50))])
        for step, values in zip(steps, [(39, 63464, 31, 96, 0), (40, 63414, 31, 96, 1),
                                        (41, 63382, 125, 106, 1)]):
            x = bench.unpack(step[2])
            self.assertEqual((x[0], x[1], x[5], x[7], x[17]), values)
            self.assertEqual(x[249:], bench.unpack(raw)[249:])
        for outcome in (3, 4):
            c = bench.Campaign()
            c.accept(synthetic(c.fields, outcome))
            self.assertEqual([p for p, _, _ in c.prepare()], [bench.REST])

    def test_replay(self):
        post = (200, b"last journey")
        for body, saved, inode, stamp in ((post, b"s", 1, 2), ((200, b"stale"), b"s", 1, 2),
                                          (post, b"x", 1, 2), (post, b"s", 2, 2), (post, b"s", 1, 3)):
            save = Mock()
            save.read_bytes.side_effect = [b"s", saved]
            save.stat.side_effect = [SimpleNamespace(st_ino=1, st_mtime_ns=2),
                                     SimpleNamespace(st_ino=inode, st_mtime_ns=stamp)]
            save.parent.glob.return_value = []
            with patch.object(bench, "timed", return_value=(body, 100)) as timed:
                if (body, saved, inode, stamp) == (post, b"s", 1, 2):
                    self.assertEqual(bench.replay(1, save, post), (post, 100))
                else:
                    with self.assertRaises(AssertionError):
                        bench.replay(1, save, post)
                timed.assert_called_once_with(1, "/journey")

    def test_verdict(self):
        binary = Path("synthetic")
        for image, verdict, axioms in [(b"bin", b"other", False), (b"bin", b"bin", True), (b"", b"", False)]:
            with patch.object(Path, "read_bytes", side_effect=[image, verdict]), \
                    patch.object(bench.os.path, "lexists", return_value=axioms), self.assertRaises(ValueError):
                bench.checked_binary(binary)

    def test_private_process_schedule(self):
        saves, result = trajectory()
        save = Mock()
        save.parent.glob.return_value = []
        save.read_bytes.return_value = bench.initial()
        state = bench.Campaign()
        expected = []
        for cycle, raw in enumerate(saves, 1):
            expected.append(("/play/explore", state.form(), raw.encode()))
            expected.append(("/journey", None, raw.encode()))
            state.accept(raw.encode())
            if cycle < 20:
                expected.extend(state.prepare())

        def respond(port, path, form=None):
            self.assertEqual(port, 1234)
            if path == "/explore":
                return 200, b'action="/play/explore" name="rev" value="37" <option value="1" selected>Tier'
            route, controls, raw = expected.pop(0)
            self.assertEqual((path, form), (route, controls))
            save.read_bytes.return_value = FIGHT + raw
            return 200, f"<span>Save {bench.unpack(raw)[0]}</span>".encode()

        def timed(port, path, form=None):
            self.assertIn(path, ("/play/explore", "/journey"))
            return respond(port, path, form), 10

        with patch.object(bench, "fixture", return_value=nullcontext(save)) as fixture, \
                patch.object(bench, "instance", return_value=nullcontext((1234, SimpleNamespace(pid=1)))) as start, \
                patch.object(bench, "request", side_effect=respond), patch.object(bench, "timed", side_effect=timed), \
                patch.object(bench, "verify_page") as verify, patch.object(Path, "read_text", return_value="VmHWM: 111 kB"):
            group, commits = bench.group("binary", "assets", 1)
        fixture.assert_called_once_with(bench.initial())
        start.assert_called_once_with("binary", "assets", save.parent, bench.NOW)
        self.assertEqual(verify.call_count, 20)
        self.assertEqual(expected, [])
        self.assertEqual(commits, saves)
        self.assertEqual({key: group[key] for key in result}, result)
        self.assertEqual(group["samples_ns"], [dict(cycle=n, explore=10, replay=10) for n in range(5, 21)])
        self.assertEqual(group["peak_kib"], 111)


class Reader(unittest.TestCase):
    def test_table(self):
        self.assertEqual(check.table(run_data(), run_data(2))[2:], [
            "| Explore (ms) | 128 | 64.5000 | 122.0000 | 129.0000 | 244.0000 |",
            "| Replay (ms) | 128 | 6.4500 | 12.2000 | 12.9000 | 24.4000 |",
            "| Ready (ms) | 8 | 4.5000 | 8.0000 | 4.5000 | 8.0000 |",
            "| First explore response (ms) | 8 | 9.0000 | 16.0000 | 9.0000 | 16.0000 |",
            "| Process elapsed (ms) | 8 | 4500.0000 | 8000.0000 | 4500.0000 | 8000.0000 |",
            "| Server peak (KiB) | 8 | 1004.5 | 1008 | 1004.5 | 1008 |",
        ])
        commits, result = trajectory()
        counts = result["counts"]
        self.assertEqual(result["final_progress"], 5400 + 10_000 - 89)
        self.assertEqual(result["final_rev"], 37 + 20 + 2 + counts["rests"])
        self.assertEqual(result["final_turns"], 64000 - 9911 - 175 - counts["rest_turns"])
        self.assertEqual(result["save_sha256"], sha256(commits[-1].encode()).hexdigest())

    def test_corrupt_journals(self):
        commits = trajectory()[0]
        for bad in (commits[:-1], commits[::-1], [None] + commits[1:], ["PR5 0\n"] + commits[1:],
                    [commits[0].strip()] + commits[1:], [commits[0] + "0\n"] + commits[1:]):
            with self.assertRaises(ValueError):
                check.history(bad)
        for index in (0, 1, 2, 3, 5, 7, 11, 17, 20, 21, 24, 63, 90, 237, 249, 250, 251, 252,
                      272, 273, 276, 278, 279, 283, 292, 294, 295, 296, 300, 315, -8, -7, -3, -1):
            x = bench.unpack(commits[0].encode())
            x[index] += 1
            with self.subTest(index=index), self.assertRaises(ValueError):
                check.history([bench.pack(x).decode()] + commits[1:])

    def test_schedule_and_types(self):
        for change in (
            lambda p: p.pop(), lambda p: p.reverse(), lambda p: p[0].update(process=True),
            lambda p: p[0].update(extra=1), lambda p: p[0].pop("final_rev"),
            lambda p: p[1].update(final_turns=1234), lambda p: p[2].update(final_progress=15311.0),
            lambda p: p[3].update(ready_ns=8_000_000), lambda p: p[4].update(elapsed_ns=500_000_000),
            lambda p: p[0]["counts"].update(refunded=90), lambda p: p[0]["counts"].update(aborts=True),
            lambda p: p[2]["samples_ns"].pop(), lambda p: p[3]["samples_ns"].reverse(),
            lambda p: p[0]["samples_ns"][0].update(cycle=4), lambda p: p[1]["samples_ns"][1].pop("explore"),
            lambda p: p[0]["samples_ns"][1].update(total=10),
            lambda p: p[1]["samples_ns"][1].update(explore=p[1]["samples_ns"][1].pop("explore")),
        ):
            run = run_data()
            change(run["processes"])
            with self.assertRaises(ValueError):
                check.validate(run)
        for key in (*check.METRICS, "cycle", *check.MODES):
            for value in (0, -1, True, 5.0, "5", None):
                run = run_data()
                group = run["processes"][0]
                target = group if key in check.METRICS else group["samples_ns"][0]
                target[key] = value
                with self.assertRaises(ValueError):
                    check.validate(run)

    def test_repeat(self):
        for other in (None, {}, dict(run_data(), extra=True), dict(run_data(), warmups=4.0),
                      dict(run_data(2), binary_sha256="c" * 64), run_data()):
            with self.assertRaises(ValueError):
                check.table(run_data(), other)
        for key in ("save_sha256", "saves_sha256", "responses_sha256"):
            for n in (1, 8):
                run = run_data(2)
                for group in run["processes"][:n]:
                    group[key] = "f" * 64
                with self.assertRaises(ValueError):
                    check.table(run_data(), run)
        with patch.object(Path, "read_bytes", return_value=b'{"warmups":4,"warmups":4}'):
            with self.assertRaises(ValueError):
                check.read("timing", check.HERE)


def build_data():
    common = dict(revision=check.REVISION, input_sha256="1" * 64, output_sha256="2" * 64)
    results = {
        "trail_replay": dict(common, rows=6, counts=dict(tape=1, ambush=1, node=1, exit=1, site=1,
                                                       cacheFamily=1), turns=100, tapeDraws=600,
                             emptyTapes=1, simultaneousTurns=1, slots=2, layouts=1),
        "finds_replay": dict(common, rows=16, caches=6, events=[1] * 10, gems=[[1] * 3] * 2,
                             gear=[2, 1, 1, 1, 1], rarity=[1] * 6),
        "ambush_replay": dict(input_sha256="3" * 64, output_sha256="4" * 64, fights=3, rounds=105,
                              draws=496, counts=dict(victory=1, defeat=1, draw=1)),
        "journey_compare": dict(revision=check.REVISION, oracle_sha256="5" * 64, replay_sha256="6" * 64,
                                games=2, submissions=5, accepted=dict(explore=4), refused=dict(STALE_FORM=1),
                                events=dict(ambush=4, site=2, resource=2, cache=1, exit=1, event=1),
                                outcomes=dict.fromkeys(check.RESULTS[1:], 1), tiers=dict.fromkeys("1234", 1),
                                roles=dict(trash=3, elite=1), spend=dict(full=1, partial=3)),
        "journey_restart": dict(passed=["restart", "duplicate"], rejected=12),
    }
    files = {name: json.dumps(data).encode() for name, data in results.items()}
    records = {name: dict(binary_sha256=("e" if name in check.PROBES else "b") * 64,
                          result_sha256=sha256(raw).hexdigest()) for name, raw in files.items()}
    build = dict(binary_sha256="b" * 64, binary_bytes=100, native_tests=10, probe_sha256="e" * 64,
                 source_sha256={name: "a" * 64 for name in check.SOURCES}, observations=records,
                 contract_commit="c" * 40, initial_integration="d" * 40, affinity=[0, 1],
                 successful_builds=[dict(run="example", wall_s=1.5, peak_kib=123)])
    return build, files


class Evidence(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(check, "SOURCE_COUNT", len(check.SOURCES)))

    def test_binding(self):
        build, files = build_data()
        check.verify_build(build)
        with patch.object(Path, "read_bytes", lambda path: files[path.stem]):
            check.observations(build)
            for name in files:
                bad = deepcopy(build)
                bad["observations"][name]["binary_sha256"] = ("b" if name in check.PROBES else "e") * 64
                with self.assertRaises(ValueError):
                    check.verify_build(bad)
                bad = deepcopy(build)
                bad["observations"][name]["result_sha256"] = "c" * 64
                with self.assertRaises(ValueError):
                    check.observations(bad)
        for change in (lambda b: b["observations"].pop("journey_compare"),
                       lambda b: b["source_sha256"].pop(check.SOURCES[0]),
                       lambda b: b["source_sha256"].update({"../bad": "a" * 64}),
                       lambda b: b.update(binary_bytes=True), lambda b: b.update(probe_sha256=None),
                       lambda b: b.update(affinity=[0, 0]), lambda b: b.update(successful_builds=[])):
            bad = deepcopy(build)
            change(bad)
            with self.assertRaises(ValueError):
                check.verify_build(bad)
        with patch.object(Path, "is_file", return_value=True), patch.object(Path, "read_bytes", return_value=b"x"):
            with self.assertRaisesRegex(ValueError, "Recorded source differs"):
                check.verify_build(build, True)

    def test_observation_errors(self):
        _, files = build_data()
        for name, changes in (("trail_replay", dict(tapeDraws=601)), ("ambush_replay", dict(fights=True)),
                              ("finds_replay", dict(caches=5)), ("journey_compare", dict(revision="other")),
                              ("journey_compare", dict(submissions=4)), ("journey_compare", dict(oracle_sha256="")),
                              ("journey_restart", dict(passed=["same", "same"]))):
            with self.assertRaises(ValueError):
                check.evidence(name, dict(json.loads(files[name]), **changes))

    def test_ambush_grid_without_draws(self):
        _, files = build_data()
        data = json.loads(files["ambush_replay"])
        data["counts"].update(victory=2, draw=0)
        check.evidence("ambush_replay", data)
        for bad in (-1, False, 0.0):
            data["counts"]["draw"] = bad
            with self.assertRaises(ValueError):
                check.evidence("ambush_replay", data)

    def test_recorded_and_external(self):
        first, repeat = run_data(), run_data(2)
        build, files = build_data()
        files.update(timing=json.dumps(first).encode(), repeat=json.dumps(repeat).encode(),
                     build=json.dumps(build).encode())
        report = "\n".join(check.table(first, repeat))
        with patch.object(Path, "read_bytes", lambda path: files[path.stem]), \
                patch.object(sys, "argv", ["check.py"]), patch("builtins.print") as output:
            with patch.object(Path, "read_text", return_value=report):
                check.main()
                self.assertEqual(output.call_args.args, tuple(report.splitlines()))
            for bad in (report.replace("244.0000", "244.0001"), report + "\n" + report, ""):
                with patch.object(Path, "read_text", return_value=bad), self.assertRaises(ValueError):
                    check.main()
            files.pop("build")
            with patch.object(sys, "argv", ["check.py", "--timings", "synthetic"]):
                check.main()


if __name__ == "__main__":
    unittest.main()
