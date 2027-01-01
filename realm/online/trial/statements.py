"""Count the server's SQL in the disposable lab. Run with try statements.py."""
import json
from pathlib import Path
import socket
import subprocess
import re
from threading import Event

from check import Proxy, listen, polling, recording, server, signed_in, sql, token, until
from rows import load, tables


CASES = (
    ("bootstrap", "player", "game-bootstrap"),
    ("explore", "travel", "explore"),
    ("won fight", "combat", "start-melee-victory"),
    ("lost fight", "combat", "start-defeat"),
    ("room", "combat", "auto-resolve-room-1"),
    ("clear site", "combat", "auto-resolve-room-2-clear"),
    ("gather", "forage", "mine-partial"),
    ("craft", "crafting", "craft-weapon-with-buff"),
    ("repair", "inventory", "repair-damaged"),
    ("equip", "inventory", "equip-sword"),
    ("buy", "shop", "shop-xp-boost"),
    ("quest board", "quests", "quests-list-repeat"),
    ("travel", "travel", "wild-travel"),
    ("guild", "guild", "guild-get-member-a"),
    ("contribute", "guild", "guild-project-turns-player-a"),
    ("boss signup", "bossfall", "finish-wolf-1-join-a"),
    ("boss 5", "bossfall", "finish-wolf-1-resolve"),
    ("boss 40", "bossfall", "finish-wolf-1-resolve"),
    ("expedition 5", "conquest", "clear-room-1"),
    ("chat", "chat", "send"),
    ("leaderboard", "overview", "leaders"),
    ("bet", "casino", "bet-straight-0"),
)

LOCK = re.compile(rb"\b(?:FOR\s+(?:(?:NO\s+KEY\s+)?UPDATE|(?:KEY\s+)?SHARE)|PG_(?:TRY_)?ADVISORY_XACT_LOCK)\b")


class Meter(Proxy):
    """Ask PostgreSQL to send its statement log to this connection. Never log parameter values."""
    def reset(self):
        self.total = self.waits = self.held = self.rows = self.completed = 0
        self.first_completion = Event()

    def up(self, near, far):
        # Forward each short message at once. Held back until the last one is acknowledged, they make a large boss round run out
        # of the server's time.
        for sock in (near, far):
            sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        # Only the server gets these startup settings. The fixture loader never logs.
        try:
            size = int.from_bytes(near.recv(4, socket.MSG_WAITALL), "big")
            packet = near.recv(size - 4, socket.MSG_WAITALL)
            assert len(packet) == size - 4 and packet[:4] == b"\0\3\0\0"
            packet = packet[:-1] + b"options\0-c log_parameter_max_length=0 -c log_statement=all -c client_min_messages=log\0\0"
            far.sendall((len(packet) + 4).to_bytes(4, "big") + packet)
            while data := self.read(near):
                self.write(far, data)
        finally:
            self.cut(near, far)

    def down(self, far, near):
        # Parse complete messages across arbitrary TCP boundaries before forwarding the reply.
        pending = 0
        locked = False
        locking = False
        buf = bytearray()
        while data := self.read(far):
            buf.extend(data)
            while len(buf) >= 5:
                end = 1 + int.from_bytes(buf[1:5], "big")
                if len(buf) < end:
                    break
                kind = buf[:1]
                if kind == b"N":
                    for field in buf[5:end].split(b"\0"):
                        if field.startswith((b"Mexecute ", b"Mstatement: ")):
                            # A dedicated connection sends only half-second health checks.
                            if field.endswith(b": SELECT 1"):
                                self.write(near, data)
                                return super().down(far, near)
                            pending += 1
                            self.total += 1
                            self.held += locked
                            locking = bool(LOCK.search(field.upper()))
                elif kind == b"D":
                    # An empty FOR SHARE probe for a running wheel takes no row lock.
                    locked |= locking
                    self.rows += 1
                elif kind in (b"C", b"E"):
                    # A View can fail the read-only check before PostgreSQL logs Execute.
                    if kind == b"E" and not pending and b"C25006\0" in buf[5:end]:
                        self.total += 1
                        self.held += locked
                        pending += 1
                    assert pending == 1, (pending, kind)
                    pending = 0
                    self.completed += 1
                    if self.completed == 1:
                        self.first_completion.set()
                elif kind == b"Z":
                    # The end of a packet, for which the server has waited once.
                    self.waits += 1
                    locked &= buf[5:6] != b"I"
                del buf[:end]
            self.write(near, data)
        self.cut(near, far)


def newer(names):
    """The tables that only later versions of the original have. Those that refer to others have to be emptied with them."""
    for file in "numbers.sql", "road_scenes.sql", "template_parts.sql":
        sql(Path(file).read_text())
    names += ["combat_template_reactions", "combat_template_slot_aims", "player_road_scenes", "player_zone_effects", "road_scenes"]


def report(label, meter):
    assert meter.total == meter.completed >= meter.waits > 0, (label, meter.total, meter.completed, meter.waits)
    print(f"| {label} | {meter.total} | {meter.waits} | {meter.held} | {meter.rows} |", flush=True)
    return meter.total


def prepare(names, label, suite, step, who):
    changes, action = until(suite, step)
    load(names, changes)
    sql("TRUNCATE rattle.cooldowns, rattle.room_fights, rattle.expedition_fights, rattle.pending_loot")
    request, = action["requests"]
    if label == "lost fight":
        # The recording sent B to the high-level zone with one HP. Give A that same start.
        sql(f"""UPDATE players SET current_zone_id='49b2bb4e-0000-4000-8000-00000000000b',
               current_hp=1,last_hp_regen_at=TIMESTAMP '2026-06-17 12:00' WHERE id='{who}'""")
    if step == "finish-wolf-1-resolve":
        extra = 3 if label == "boss 5" else 38
        sql(f"""UPDATE boss_encounters SET current_hp=1000000,max_hp=1000000,base_hp=1000000;
            INSERT INTO boss_participants(id,encounter_id,player_id,round_number,turns_committed,current_hp)
            SELECT p.id,b.id,p.id,1,200,100 FROM players p CROSS JOIN boss_encounters b
            WHERE p.is_bot ORDER BY p.id COLLATE "C" LIMIT {extra}""")
    if label == "expedition 5":
        sql("""UPDATE guild_expeditions SET next_round_at=TIMESTAMP '2099-01-01',
               room_definitions=jsonb_set(room_definitions,'{0,mobs,0,hp}','10000'::jsonb);
            INSERT INTO guild_expedition_members(id,expedition_id,player_id,current_hp,max_hp,
                current_stamina,max_stamina,current_mana,max_mana)
            SELECT p.id,e.id,p.id,504,504,160,160,110,110 FROM players p CROSS JOIN guild_expeditions e
            WHERE p.is_bot ORDER BY p.id COLLATE "C" LIMIT 3""")
        request["url"] = request["url"].removesuffix("/auto-resolve") + "/force-round"
    return request, action["responses"][0]


def main():
    assert sql("SELECT current_database()") == [["pocketrealm_parity"]]
    names = tables()
    actor = recording("players")["users"]["a"]
    who = actor["id"]
    meter = Meter()
    meter.reset()
    load(names)
    newer(names)
    with server("./standstill", meter.url, WORKERS=1, log=subprocess.DEVNULL) as s:
        s.tokens[who] = token(who, accountId=actor["accountId"], username=actor["username"])
        # Warm the worker and first visit outside the measured requests.
        assert s.ask("GET", "/api/v1/turns", who)[0] == 200
        assert s.ask("GET", "/api/v1/turns", who)[0] == 200
        # The server looks for the tables of the templates until it has found them.
        assert s.ask("GET", "/api/v1/templates/active", who)[0] == 200
        print("| Request | Statements | Waits | After lock | Rows read |\n|---|---:|---:|---:|---:|")
        for label, suite, step in CASES:
            request, expected = prepare(names, label, suite, step, who)
            if label == "chat":
                # Connect acknowledges the socket before its one room lookup finishes.
                meter.reset()
                sid = signed_in(s, who)
                assert meter.first_completion.wait(30)
                assert meter.total == meter.completed == meter.rows == 1
                meter.reset()
                polling(s, sid, "42" + json.dumps([request["event"], *request["args"]]))
                listen(s, sid, lambda text: "chat:message" in text)
            else:
                meter.reset()
                status, result, _ = s.ask(request["method"], request["url"], who, request.get("body"), headers=request["headers"])
                assert status == expected["status"], (label, status, result.get("error", {}).get("code"))
                if label.endswith("fight"):
                    assert result["combat"]["outcome"] == expected["json"]["combat"]["outcome"]
                elif label in ("room", "clear site"):
                    assert result["outcome"] == expected["json"]["outcome"]
                elif step.endswith("resolve"):
                    assert result["encounter"]["roundNumber"] == 1 and len(result["participants"]) == int(label.split()[1])
                elif label == "expedition 5":
                    assert result["roundNumber"] == 1 and sql("SELECT count(*) FROM guild_expedition_members") == [["5"]]
            report(label, meter)


if __name__ == "__main__":
    main()
