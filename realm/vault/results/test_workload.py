"""Offline tests. No server, sockets, native binary or game checkout required.

Reference hashes came from Node 24 with the pinned 49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31
Git objects. To reproduce, from realm/checks feed the prefix of vault-world.mjs
before 'const four = await campaign' plus these lines to
node --input-type=module - --game ../../game

    const den = wolves(0);
    for (const slot of den.slots) slot[2] = 1;
    await campaign('bench', start(den,10,{turns:2000,copies:5,forest:true}),
      Array.from({length:20},(_,i)=>({id:3+Math.floor(i/4)})));
    const {initial,steps} = games[0];
    const traces = steps.map(({stored:s,result:r}) => {
      const b = s.last;
      const w = room(b.hp,b.stamina,b.mana,100,b.seed,b.party.map(([m,r,p])=>[m,p,r]),15);
      const rows = Array.from({length:w[1]},(_,i)=>w.slice(11+i*5,16+i*5));
      return [s.seed,w[9],w[10],rows,r.loot?.materials??[],r.loot?.piece??null];
    });
    console.log(JSON.stringify([[initial,...steps.map(x=>x.stored)],traces]));
    await adapter.terminate();

Hash concatenated vault_world.encode snapshots and compare.canonical traces separately.
"""
from contextlib import nullcontext
from hashlib import sha256
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "checks"))
import compare
import hunt_bench
import lifecycle
import vault_bench as bench


NOW = 1_700_000_000_000


def stats(p):
    return (f"<small>Turns · Free</small><strong>{p.turns:,} <span>/ 64,800</span></strong>"
            f"<b>{p.hp} <span>/ 130</span></b><b>{p.stamina} <span>/ 202</span></b><b>53 <span>/ 53</span></b>"
            f'<div class="meta"><span>Deep Forest</span><span>Save {p.rev}</span></div>')


def sites(p):
    forms = "".join(
        '<p>Room 1 · 2 opponents · 100 turns</p><form method="post" action="/play/world-room">\n'
        f'<input type="hidden" name="rev" value="{p.rev}"><input type="hidden" name="terms" value="0-0-0">'
        f'<input type="hidden" name="site" value="{i}">\n'
        '<input type="hidden" name="room" value="1"><input type="hidden" name="count" value="2">'
        f'<button aria-label="Auto-fight room 1 at site #{i} for 100 turns">Auto-fight room 1 · 100 turns</button></form>'
        for i in range(7, 2, -1))
    return ("<h2>Discovered sites · 5</h2>" + forms + stats(p)).encode()


def log(p):
    role = {1: "Elite", 4: "Mini-boss"}.get(p.room, "Ordinary")
    final = p.room == 4
    title = "Site cleared" if final else "Room cleared"
    kills = {1: (1, 1, 0), 4: (1, 0, 1)}.get(p.room, (2, 0, 0))
    body = (f"<small>Deep Forest · Room log</small>\n<h1>{title}</h1><h2>Site #{p.site} · Room {p.room} of 4</h2>"
            f"<p>Automatic battle · {len(p.rounds)} rounds · Spent 100 turns<br>Rooms cleared automatically · {p.room}"
            f" · Elites defeated · 1 · Mini-bosses defeated · {int(final)}</p>"
            f'<div class="notice">+{p.xp} Melee XP · +{int(p.xp * 0.3)} character XP')
    if final:
        body += "<h3>Site chest · Loot rolled</h3>"
        for item, n in p.drops:
            body += f'<div class="drop"><img alt="" src="/item.webp">{n} × {bench.MATERIALS[item]}</div>'
        if p.site == 7:
            body += "<span>Recipe learned · <b>Wolfsbane Blade</b></span>"
        body += '</div><a href="/sites">View sites</a>'
    else:
        body += f'</div><a href="/sites#site-{p.site}">Return to site #{p.site}</a>'
    body += (f"<p>Melee level 100 · Hits dealt {p.dealt} · Hits taken {p.taken}<br>\n"
             f"Your HP {p.start_hp} → {p.hp} · Stamina {p.start_stamina} → {p.stamina} · Mana 53 → 53</p>"
             f"<p>Defeated this attempt · {kills[0]} ordinary · {kills[1]} elite · {kills[2]} mini-boss</p>")
    for label in ("Ordinary", role):
        body += f"<li>Young Wolf · Weak · {label} · Level 4 · <b>Defeated</b></li>"
    for i, (hp, stamina, enemy) in enumerate(p.rounds, 1):
        body += (f"<details><summary>Round {i} <span>{hp} HP</span></summary>\n"
                 f'<p><b>You</b> · {hp} HP · {stamina} stamina · 53 mana</p><ol class="opponents">'
                 "<li>Young Wolf · Weak · Ordinary · <b>0 HP</b></li>"
                 f"<li>Young Wolf · Weak · {role} · <b>{enemy} HP</b></li></ol></details>")
    return (body + stats(p)).encode()


class Workload(unittest.TestCase):
    def test_reference_campaign(self):
        start, cycles, summary = bench.schedule()
        self.assertEqual((bench.GROUPS, bench.WARMUPS, bench.CYCLES, len(cycles)), (8, 4, 20, 20))
        self.assertEqual((start.rev, start.turns, start.hp, start.stamina), (37, 2000, 130, 103))
        self.assertTrue(start.save.startswith(b"PR9 "))
        self.assertEqual(sha256(start.save).hexdigest(), "8748382e22877211e27c76e2c5eb7cd751bd0fb14b1331b2a8a58b4ca081e9fe")
        history = sha256(start.save)
        traces = []
        previous = start
        for i, steps in enumerate(cycles):
            p = steps["room"]
            site, room = 3 + i // 4, 1 + i % 4
            self.assertEqual((p.site, p.room, p.form), (site, room, (("rev", 37+i), ("site", site), ("room", room), ("count", 2))))
            self.assertEqual((p.rev, p.turns, p.start_hp, p.start_stamina),
                             (previous.rev+1, previous.turns-100, previous.hp, previous.stamina))
            touched = [] if room == 4 else [site, (1 << (2*room))-1, 0, room]
            role = (1, 0, 0, 2)[room-1]
            xp = (24, 20, 20, 30)[room-1]
            self.assertEqual(p.xp, xp)
            complete = int(room == 4)
            head, inner = p.save.split(b" PR9 ")
            self.assertEqual(head.split()[0], b"PR10")
            self.assertEqual(list(map(int, head.split()[1:])), [
                1, 4294967297 if i == 19 else 1, 1-complete, *touched,
                NOW, site, 2, 3, room, 4, previous.hp, previous.stamina, 53, 100, 15,
                int(previous.save.split(b" PR7 ")[1].split()[20]), 119, 2, 11, 0, 1, 11, role, 1,
                complete, room, 1, complete, 1, xp, xp*3//10])
            fields = list(map(int, inner.split(b" PR7 ")[1].split()))
            self.assertEqual(fields[:12], [p.rev, p.turns, 51, NOW, 0, p.hp, NOW, p.stamina, NOW, 53, NOW, 0])
            self.assertEqual(p.rounds[-1], (p.hp, p.stamina, 0))
            traces.append([fields[20], p.dealt, p.taken, [[h, s, 53, 0, e] for h, s, e in p.rounds],
                           [[bench.MATERIALS[item], n] for item, n in p.drops],
                           "Wolfsbane Blade" if p.learned else None])
            history.update(p.save)
            previous = p
        self.assertEqual(sha256(compare.canonical(traces).encode()).hexdigest(),
                         "eab9f743e2b2f313908d6d69131ed7ad2912148a75b9c2d752bb9a549aedf10e")
        self.assertEqual(history.hexdigest(), "6717cae7d75d36aeccde7674e30917ecc401ccdac7660a91113650a32316d80d")
        self.assertEqual(summary, dict(
            counts=dict(rooms=20, logs=20, cleared=5, kills=40, spent=2000, rounds=52, skill_xp=470, character_xp=140),
            final_rev=57, final_turns=0, final_hp=77, final_stamina=202, final_gold=119, final_seed=1880220668,
            final_recipes=4294967297, final_sites=0, saves_sha256=history.hexdigest(),
            save_sha256="d596ddb01a04383b066013bb47712775b2e8a098d438f0f506f6a427d42eead4"))
        self.assertEqual(summary["save_sha256"], sha256(previous.save).hexdigest())
        with patch.object(bench, "LIMIT", len(start.save)), self.assertRaisesRegex(AssertionError, "input limit"):
            bench.schedule()

    def test_receipts(self):
        start, cycles, _ = bench.schedule()
        for verify, plan, render, markers in (
            (bench.verify_sites, start, sites, ("sites · 5", "2 opponents", "100 turns", 'value="37"', 'value="6"',
             'name="room" value="1"', 'name="count" value="2"')),
            (bench.verify_log, cycles[0]["room"], log, ("Save 38", "1,900", "Room cleared", "Room 1 of 4",
             "Site #3", "Spent 100", "+24 Melee", "+7 character", "Hits dealt 3", "103 → 123", "Elite · Level",
             "Round 2", "109 stamina", "21 HP", "Return to site #3")),
            (bench.verify_log, cycles[-1]["room"], log, ("Site cleared", "View sites", "Mini-bosses defeated · 1",
             "77 HP", "17 HP", "109 × Wolf Pelt", "Wolfsbane Blade", "Site chest")),
        ):
            body = render(plan)
            verify((200, body), plan)
            for marker in markers:
                with self.subTest(marker=marker), self.assertRaises(AssertionError):
                    verify((200, body.replace(marker.encode(), b"?")), plan)
            for bad in ((409, body), (200, body + b'<div role="status">extra</div>')):
                with self.assertRaises(AssertionError):
                    verify(bad, plan)
        early = cycles[1]["room"]
        with self.assertRaisesRegex(AssertionError, "merged drops"):
            bench.verify_log((200, log(early) + "<div>1 × Wolf Fang</div>".encode()), early)

    def simulate(self, fault=None):
        start, cycles, summary = bench.schedule()
        save = Mock()
        save.stat.return_value = SimpleNamespace(st_ino=1, st_mtime_ns=1)
        save.parent.glob.return_value = []
        save.read_bytes.return_value = start.save
        history = sha256(sites(start))
        clock = calls = 0

        def ready(pipe):
            nonlocal clock
            clock += 0 if fault == "ready" else 5
            return 42

        def first(port, path):
            nonlocal clock
            clock += 10
            if fault == "startup":
                save.read_bytes.return_value = b"changed"
            return 200, sites(start)

        def request(port, path, form=None):
            nonlocal calls, clock
            i, read = divmod(calls, 2)
            calls += 1
            p = cycles[i]["room"]
            expected = ("/room-log", None) if read else (
                "/play/world-room", (("rev", 37+i), ("site", 3+i//4), ("room", 1+i%4), ("count", 2)))
            self.assertEqual((port, path, form), (42, *expected))
            if fault != ("zero read" if read else "zero paid"):
                clock += calls
            body = log(p)
            if not read:
                save.read_bytes.return_value = p.save + (b" " if fault == "paid" else b"")
            elif fault == "rewrite":
                save.stat.return_value = SimpleNamespace(st_ino=2, st_mtime_ns=1)
            elif fault == "mutate":
                save.read_bytes.return_value = start.save
            elif fault == "replay":
                body += b" "
            history.update(body)
            return 200, body

        def stale(port, path, form):
            nonlocal clock
            clock += 1000
            if fault == "retry":
                save.read_bytes.return_value = start.save
            return 409, b"<small>NOT_FOUND</small>" if fault == "code" else b"<small>STALE_FORM</small>"

        verify = bench.verify_log

        def validate(response, plan):
            nonlocal clock
            clock += 100
            verify(response, plan)

        status = "VmHWM: 0 kB\n" if fault == "peak" else "VmHWM:\t123 kB\n"
        with patch.object(bench, "fixture", return_value=nullcontext(save)) as fixture, \
                patch.object(compare.subprocess, "Popen") as launch, \
                patch.object(compare, "ready", ready), \
                patch.object(bench, "request", side_effect=first) as opening, \
                patch.object(bench, "verify_log", validate), \
                patch.object(bench, "perf_counter_ns", lambda: clock), \
                patch.object(hunt_bench, "perf_counter_ns", lambda: clock), \
                patch.object(hunt_bench, "request", request), \
                patch.object(lifecycle, "request", side_effect=stale) as retry, \
                patch.object(Path, "read_text", return_value=status):
            group = bench.group("binary", "assets", 1, start, cycles, summary)
            fixture.assert_called_once_with(start.save)
            launch.assert_called_once()
            self.assertEqual(launch.call_args.args, (["binary", save.parent, "assets", "0", str(NOW)],))
            self.assertEqual(launch.call_args.kwargs["cwd"], save.parent)
            self.assertEqual(launch.call_args.kwargs["env"], {})
            launch.return_value.terminate.assert_called_once_with()
            opening.assert_called_once_with(42, "/sites")
            retry.assert_called_once_with(42, "/play/world-room", (("rev", 56), ("site", 7), ("room", 4), ("count", 2)))
        self.assertEqual(calls, 40)
        rows = [{"cycle": i, "room": 2*i-1, "room-log": 2*i} for i in range(5, 21)]
        self.assertEqual(group, dict(summary, process=1, ready_ns=5, first_sites_ns=15, peak_kib=123,
                                     elapsed_ns=15 + sum(range(1, 41)) + 20*100, samples_ns=rows,
                                     responses_sha256=history.hexdigest()))
        for row in group["samples_ns"]:
            self.assertEqual(tuple(row), ("cycle", "room", "room-log"))

    def test_driver(self):
        self.simulate()
        failures = {"ready": "startup order", "startup": "format", "paid": "save bytes",
                    "replay": "replayed receipt", "mutate": "preserved save", "rewrite": "rewrote",
                    "retry": "preserved save", "code": "refusal code", "zero paid": "positive request",
                    "zero read": "positive request"}
        for fault, reason in failures.items():
            with self.subTest(fault=fault), self.assertRaisesRegex(AssertionError, reason):
                self.simulate(fault)
        with self.assertRaisesRegex(ValueError, "peak memory"):
            self.simulate("peak")

    def test_processes(self):
        groups = [dict(process=i, responses_sha256="a"*64) for i in range(1, 9)]
        with patch.object(bench, "checked_binary", return_value="b"*64), \
                patch.object(bench, "group", side_effect=groups) as group:
            self.assertEqual(bench.measure(None, None), dict(binary_sha256="b"*64, warmups=4, processes=groups))
            self.assertEqual([call.args[2] for call in group.call_args_list], list(range(1, 9)))
        with patch.object(bench, "checked_binary", side_effect=["b"*64, "c"*64]), \
                patch.object(bench, "group", side_effect=groups), self.assertRaisesRegex(AssertionError, "executable"):
            bench.measure(None, None)
        groups[-1]["responses_sha256"] = "d"*64
        with patch.object(bench, "checked_binary", return_value="b"*64), \
                patch.object(bench, "group", side_effect=groups), self.assertRaisesRegex(AssertionError, "histories"):
            bench.measure(None, None)


if __name__ == "__main__":
    unittest.main()
