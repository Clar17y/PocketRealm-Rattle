"""Concurrent black-box trial for the disposable online lab. See STORM.md."""
from __future__ import annotations

import argparse
import base64
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import http.client
import json
import os
import random
import socket
import subprocess
import sys
import threading
from time import monotonic, sleep

import check
import rows

TOWN = "49b2bb4e-0000-4000-8000-000000000001"
FOREST = "49b2bb4e-0000-4000-8000-000000000002"
MOUSE = "49b2bb4e-0000-4000-8000-000000000136"
WOLF = "49b2bb4e-0000-4000-8000-000000000143"
RECIPE = "49b2bb4e-0000-4000-8000-000000000332"
MONDAY = 1781481600000
WEEK = 604800000
GROUP = 8


def database(statement):
    # Suppress SQL context, including any server-generated credentials in a failing row.
    try:
        return check.sql("SET storm.fixture='on';\n" + statement)
    except (RuntimeError, subprocess.TimeoutExpired):
        raise RuntimeError("storm SQL failed in " + statement.strip().splitlines()[0][:80]) from None


# Only the closed box uses these transaction witnesses. Keep the observer independent of the server.
AUDIT = """
CREATE SCHEMA storm;
CREATE TABLE storm.changes(x bigint, kind text, who text, amount bigint, detail text);
CREATE TABLE storm.expected(n int PRIMARY KEY, spent bigint, members int, leader int, treasury bigint);
CREATE TABLE storm.sent(subject text PRIMARY KEY, sender int, recipient int, outcome text);
CREATE TABLE storm.earned(who text, achievement text);
CREATE TABLE storm.paid(x bigint, action uuid);
CREATE FUNCTION storm.watch() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE x bigint := txid_current();
BEGIN
  IF current_setting('storm.fixture',true)='on' THEN RETURN NULL; END IF;
  IF TG_TABLE_NAME='receipts' THEN
    INSERT INTO storm.paid VALUES(x,NEW.action);
  ELSIF TG_TABLE_NAME='turn_banks' AND TG_OP='UPDATE' THEN
    -- A free account earns one turn per whole second between persisted timestamps.
    INSERT INTO storm.changes VALUES(x,'regen',NEW.player_id,
      least(64800-OLD.current_turns,greatest(0,floor(extract(epoch FROM NEW.last_regen_at-OLD.last_regen_at)))),NULL);
  ELSIF TG_TABLE_NAME='players' AND TG_OP='UPDATE' THEN
    -- A background visit changes only last_active_at and intentionally has no receipt.
    IF (to_jsonb(NEW)-'last_active_at')=(to_jsonb(OLD)-'last_active_at') THEN RETURN NULL; END IF;
    INSERT INTO storm.changes VALUES(x,'gold',NEW.id,NEW.gold-OLD.gold,NULL);
  ELSIF TG_TABLE_NAME='friend_mails' AND TG_OP='INSERT' THEN
    IF NEW.is_system THEN RETURN NULL; END IF;
    INSERT INTO storm.changes VALUES(x,'mail',NEW.sender_id,NEW.gold_cost,NEW.subject);
  ELSIF TG_TABLE_NAME='player_skills' AND TG_OP='UPDATE' THEN
    INSERT INTO storm.changes VALUES(x,'skill',NEW.player_id,NEW.xp-OLD.xp,NEW.skill_type);
  ELSIF TG_TABLE_NAME='items' AND TG_OP!='DELETE' THEN
    INSERT INTO storm.changes VALUES(x,'loot',NEW.owner_id,NEW.quantity-coalesce(OLD.quantity,0),NEW.template_id);
  ELSIF TG_TABLE_NAME='boss_encounters' AND TG_OP='UPDATE' THEN
    IF NEW.rewards_by_player IS NOT DISTINCT FROM OLD.rewards_by_player THEN RETURN NULL; END IF;
    INSERT INTO storm.changes VALUES(x,'boss',NEW.id,1,NULL);
  ELSE
    INSERT INTO storm.changes VALUES(x,TG_TABLE_NAME,NULL,NULL,NULL);
  END IF;
  RETURN NULL;
END $$;
DO $$
DECLARE t regclass;
BEGIN
  FOR t IN SELECT oid::regclass FROM pg_class WHERE relnamespace='public'::regnamespace AND relkind='r'
           UNION ALL SELECT 'rattle.receipts'::regclass
           UNION ALL SELECT 'rattle.pending_loot'::regclass LOOP
    EXECUTE format('CREATE TRIGGER storm_watch AFTER INSERT OR UPDATE OR DELETE ON %s FOR EACH ROW EXECUTE FUNCTION storm.watch()',t);
  END LOOP;
END $$;
"""

FIXTURE = """
-- A pair per guild uses legacy equal IDs for sparring. Cascades preserve the registered accounts.
UPDATE accounts a SET id=p.id FROM players p WHERE p.account_id=a.id AND p.username ~ '^Storm[0-9]+$'
  AND substring(p.username from 6)::int%8 IN (0,1);
CREATE TABLE storm.people AS
SELECT id,account_id,substring(username from 6)::int AS n FROM players WHERE username ~ '^Storm[0-9]+$';
ALTER TABLE storm.people ADD PRIMARY KEY (n);
UPDATE accounts SET role='admin' WHERE id=(SELECT account_id FROM storm.people WHERE n=0);
UPDATE players SET character_level=60,character_xp=360000,gold=20000,current_hp=300,
  tutorial_step=-1 WHERE id IN (SELECT id FROM storm.people);
UPDATE player_skills SET level=60,xp=360000 WHERE player_id IN (SELECT id FROM storm.people);
UPDATE turn_banks SET current_turns=60000,regen_progress=0,last_regen_at=date_trunc('milliseconds',now())
  WHERE player_id IN (SELECT id FROM storm.people);
INSERT INTO player_quest_state(id,player_id,last_daily_reset,last_weekly_reset,quest_tokens)
  SELECT gen_random_uuid()::text,id,current_date-1,date_trunc('week',now()),300 FROM storm.people
  ON CONFLICT(player_id) DO UPDATE SET quest_tokens=300;
INSERT INTO items(id,owner_id,template_id,quantity,in_stash,current_durability,max_durability)
  SELECT gen_random_uuid()::text,p.id,t.id,k.qty,k.stash,
         CASE WHEN k.qty=1 THEN 15 END, CASE WHEN k.qty=1 THEN t.max_durability END
  FROM storm.people p CROSS JOIN (VALUES ('026',40,false),('064',4,false),('093',12,true),('0b4',1,false)) k(code,qty,stash)
  JOIN item_templates t ON t.id='49b2bb4e-0000-4000-8000-000000000'||k.code;
INSERT INTO rattle.pending_loot(player_id,session_id,items,expires_at)
  SELECT id,gen_random_uuid()::text,
    '[{"templateId":"49b2bb4e-0000-4000-8000-00000000006d","templateName":"Storm","rarity":"common","quantity":1}]',
    4102444800000 FROM storm.people;
SELECT p.n,sword.id,ore.id,leather.id,node.id,loot.session_id
FROM storm.people p
JOIN items sword ON sword.owner_id=p.id AND right(sword.template_id,3)='0b4'
JOIN items ore ON ore.owner_id=p.id AND right(ore.template_id,3)='026'
JOIN items leather ON leather.owner_id=p.id AND right(leather.template_id,3)='093'
JOIN player_resource_nodes node ON node.player_id=p.id AND right(node.resource_node_id,3)='1d4'
JOIN rattle.pending_loot loot ON loot.player_id=p.id ORDER BY p.n;
"""

# Every query returns witnesses of a violation. Check against a single snapshot between waves.
CHECKS = {
    "balances": """
    -- Spendable balances, pools, treasury and physical stacks have lower bounds.
    SELECT player_id FROM turn_banks WHERE current_turns<0 OR regen_progress NOT BETWEEN 0 AND 99
    UNION ALL SELECT id FROM players WHERE least(gold,current_hp,expedition_tokens,current_mana,current_stamina)<0
    UNION ALL SELECT player_id FROM player_quest_state WHERE quest_tokens<0
    UNION ALL SELECT id FROM items WHERE quantity<=0
    UNION ALL SELECT id FROM guilds WHERE treasury_turns<0
    UNION ALL SELECT id FROM boss_encounters WHERE current_hp<0
    UNION ALL SELECT id FROM boss_participants WHERE current_hp<0
    UNION ALL SELECT id FROM guild_expedition_members WHERE current_hp<0
    """,
    "turns": """
    -- Opening grant plus clock ticks less accepted actions. No automatic boss re-enrolment.
    SELECT e.n,b.current_turns,60000+coalesce(r.credit,0)-e.spent FROM storm.expected e
    LEFT JOIN storm.people p USING(n) LEFT JOIN turn_banks b ON b.player_id=p.id
    LEFT JOIN (SELECT who,sum(amount) credit FROM storm.changes WHERE kind='regen' GROUP BY who) r ON r.who=p.id
    WHERE b.current_turns IS DISTINCT FROM 60000+coalesce(r.credit,0)-e.spent
    """,
    "quests": """
    -- The one weekly scroll costs 40. Count the quest once even when two devices claim together.
    SELECT p.n FROM storm.people p LEFT JOIN player_quest_state s ON s.player_id=p.id
      LEFT JOIN player_quests q ON q.player_id=p.id AND q.status='claimed'
      GROUP BY p.n,s.quest_tokens HAVING count(q.id)<>1 OR s.quest_tokens IS DISTINCT FROM 260+sum(q.reward_amount)
    """,
    "loot": """
    -- A duplicate claim must consume the seeded session once and grant exactly one matching template.
    SELECT p.n FROM storm.people p JOIN rattle.pending_loot l ON l.player_id=p.id
      WHERE l.expires_at=4102444800000
    UNION ALL SELECT p.n FROM storm.people p LEFT JOIN storm.changes c ON c.who=p.id AND c.kind='loot'
      AND c.detail='49b2bb4e-0000-4000-8000-00000000006d' AND c.x IN
        (SELECT x FROM storm.changes WHERE kind='pending_loot')
      GROUP BY p.n HAVING sum(c.amount) IS DISTINCT FROM 1
    """,
    "items": """
    -- A carried or stashed stack belongs to a player. An equipped stack has exactly one matching slot.
    SELECT i.id FROM items i LEFT JOIN players p ON p.id=i.owner_id LEFT JOIN player_equipment s ON s.item_id=i.id
    GROUP BY i.id,p.id HAVING p.id IS NULL OR count(s.item_id)>1 OR bool_or(s.player_id<>i.owner_id OR i.in_stash)
    UNION ALL SELECT s.item_id FROM player_equipment s LEFT JOIN items i ON i.id=s.item_id
    WHERE s.item_id IS NOT NULL AND i.id IS NULL
    """,
    "guild": """
    -- Compare the HTTP roster count with distinct memberships and the sole designated leader.
    SELECT e.n FROM storm.expected e JOIN storm.people p USING(n)
    LEFT JOIN guilds g ON g.leader_id=p.id LEFT JOIN guild_members m ON m.guild_id=g.id WHERE e.members IS NOT NULL
    GROUP BY e.n,g.id,e.members HAVING count(m.player_id)<>e.members OR count(DISTINCT m.player_id)<>e.members
      OR count(*) FILTER (WHERE m.role='leader')<>1 OR count(*) FILTER (WHERE m.role='leader' AND m.player_id=g.leader_id)<>1
    UNION ALL SELECT e.n FROM storm.expected e JOIN storm.people p USING(n) JOIN storm.people l ON l.n=e.leader
    LEFT JOIN guild_members m ON m.player_id=p.id LEFT JOIN guilds g ON g.id=m.guild_id WHERE g.leader_id IS DISTINCT FROM l.id
    """,
    "treasury": """
    -- Opening funding + player taxes - successful guild contributions and launches.
    SELECT e.n,g.treasury_turns,e.treasury,sum(m.total_turns_contributed) FROM storm.expected e
    JOIN storm.people p USING(n) JOIN guilds g ON g.leader_id=p.id JOIN guild_members m ON m.guild_id=g.id
    GROUP BY e.n,g.id,e.treasury HAVING g.treasury_turns<>e.treasury+sum(m.total_turns_contributed)
    """,
    "project": """
    -- The leader pays 100 from the treasury once. Player contributions must fill the rest exactly.
    SELECT p.id FROM guild_projects p LEFT JOIN guild_project_contributions c ON c.project_id=p.id
      GROUP BY p.id HAVING p.turns_contributed<>100+coalesce(sum(c.turns_contributed),0)
    """,
    "boss": """
    -- Exactly one payout transaction per kill. Match every participant to its skill credit in that transaction.
    WITH kills AS (SELECT b.id,b.status,b.rewards_by_player AS rewards,count(c.x) AS paid,min(c.x) AS x
      FROM boss_encounters b LEFT JOIN storm.changes c ON c.kind='boss' AND c.who=b.id GROUP BY b.id),
    winners AS (SELECT DISTINCT k.id,k.x,k.rewards,p.player_id FROM kills k JOIN boss_participants p ON p.encounter_id=k.id
      WHERE k.status='defeated')
    SELECT id FROM kills WHERE paid<>(status='defeated')::int OR (status='defeated' AND
      (SELECT count(*) FROM jsonb_object_keys(rewards)) IS DISTINCT FROM (SELECT count(*) FROM winners w WHERE w.id=kills.id))
    UNION ALL SELECT w.player_id FROM winners w LEFT JOIN storm.changes c ON c.x=w.x AND c.kind='skill' AND c.who=w.player_id
      AND c.detail=w.rewards->w.player_id->'xp'->>'skillType'
    GROUP BY w.id,w.player_id,w.rewards HAVING count(c.x)<>1 OR
      sum(c.amount) IS DISTINCT FROM (w.rewards->w.player_id->'xp'->>'xpAfterEfficiency')::bigint
    """,
    "boss_loot": """
    -- Fold repeated templates before comparing claimed loot with actual increments.
    WITH drops AS (SELECT c.x,w.key AS who,v->>'itemTemplateId' AS template,sum((v->>'quantity')::int) qty
      FROM boss_encounters b JOIN storm.changes c ON c.kind='boss' AND c.who=b.id
      CROSS JOIN LATERAL jsonb_each(b.rewards_by_player) w CROSS JOIN LATERAL jsonb_array_elements(w.value->'loot') v
      GROUP BY c.x,w.key,v->>'itemTemplateId'),
    saved AS (SELECT x,who,detail AS template,sum(amount) qty FROM storm.changes WHERE kind='loot'
      AND x IN (SELECT x FROM storm.changes WHERE kind='boss') GROUP BY x,who,detail)
    SELECT who FROM drops FULL JOIN saved USING(x,who,template) WHERE drops.qty IS DISTINCT FROM saved.qty
    """,
    "expedition": """
    -- Tier one, manually advanced. Each cleared room pays once, completion repeats the total.
    WITH due AS (SELECT e.id,coalesce(sum(CASE room->>'roomType' WHEN 'mini_boss' THEN 12 WHEN 'final_boss' THEN 20
      WHEN 'elite' THEN 8 WHEN 'event' THEN 8 ELSE 5 END)
      FILTER(WHERE pos<=e.current_room OR e.status='completed'),0)*CASE WHEN e.status='completed' THEN 2 ELSE 1 END qty
      FROM guild_expeditions e CROSS JOIN LATERAL jsonb_array_elements(e.room_definitions) WITH ORDINALITY r(room,pos)
      GROUP BY e.id)
    SELECT p.id FROM storm.people s JOIN players p ON p.id=s.id LEFT JOIN guild_expedition_members m ON m.player_id=p.id
      LEFT JOIN due d ON d.id=m.expedition_id GROUP BY p.id
      HAVING p.expedition_tokens<>coalesce(sum(d.qty),0) OR bool_or(m.tokens_earned<>d.qty)
    """,
    "letters": """
    -- Acknowledged letters exist once. Abandoned ones may commit once or disappear, always with exact postage.
    WITH saved AS (SELECT f.subject,a.n sender,b.n recipient,f.gold_cost FROM friend_mails f
      JOIN storm.people a ON a.account_id=f.sender_id JOIN storm.people b ON b.account_id=f.recipient_id WHERE NOT f.is_system)
    SELECT coalesce(s.subject,f.subject) FROM storm.sent s FULL JOIN saved f USING(subject,sender,recipient)
      GROUP BY s.subject,f.subject,s.outcome HAVING s.subject IS NULL OR count(f.subject)>1
      OR bool_or(f.gold_cost<>25) OR (s.outcome='ok' AND count(f.subject)<>1) OR (s.outcome='refused' AND count(f.subject)<>0)
    UNION ALL SELECT a.detail FROM storm.changes a JOIN storm.people p ON p.account_id=a.who
      LEFT JOIN storm.changes g ON g.kind='gold' AND g.x=a.x AND g.who=p.id WHERE a.kind='mail'
      GROUP BY a.detail,a.amount,a.x HAVING sum(g.amount) IS DISTINCT FROM -a.amount
    UNION ALL SELECT who FROM storm.changes WHERE kind='gold' AND amount=-25 AND x NOT IN
      (SELECT x FROM storm.changes WHERE kind='mail')
    """,
    "crowns": """
    -- Ties share a rank. A player gets one title per category, and the job count must match.
    SELECT category FROM player_crowns GROUP BY week_start,realm_id,category,player_id HAVING count(*)>1
    UNION ALL SELECT j.category FROM rattle.week_jobs j WHERE j.earned IS DISTINCT FROM
      (SELECT count(*) FROM player_crowns c WHERE c.category=j.category AND c.realm_id=j.realm
         AND c.week_start=timestamp 'epoch'+j.monday*interval '1 ms'-interval '7 days')
    """,
    "receipts": """
    -- Count committed receipts by transaction, including saved refusals and writes without public changes.
    WITH counts AS (SELECT x,count(*) n FROM storm.paid GROUP BY x)
    SELECT x FROM (SELECT DISTINCT x FROM storm.changes) a FULL JOIN counts USING(x) WHERE n IS DISTINCT FROM 1
    UNION ALL SELECT p.x FROM storm.paid p FULL JOIN rattle.receipts r USING(action) WHERE p.x IS NULL OR r.action IS NULL
    """,
    "purchase": """
    -- The limited scroll bought during the lost COMMIT must be saved once per player.
    SELECT p.n FROM storm.people p LEFT JOIN player_shop_purchases s ON s.player_id=p.id
      GROUP BY p.n HAVING count(s.player_id)<>1
    """,
    "exclusive": """
    -- One active expedition or encounter site per actor, one signup per boss round, one active raid per guild.
    WITH busy AS (SELECT m.player_id FROM guild_expedition_members m JOIN guild_expeditions e ON e.id=m.expedition_id
      WHERE e.status IN ('recruiting','in_progress') UNION ALL SELECT id FROM players WHERE active_encounter_site_id IS NOT NULL)
    SELECT player_id FROM busy GROUP BY player_id HAVING count(*)>1
    UNION ALL SELECT player_id FROM boss_participants GROUP BY encounter_id,round_number,player_id HAVING count(*)>1
    UNION ALL SELECT guild_id FROM guild_expeditions WHERE status IN ('recruiting','in_progress') GROUP BY guild_id HAVING count(*)>1
    """,
    "levels": """
    -- Level one starts at zero. Subsequent thresholds use min(10*level,100)*level^2 up to level 100.
    WITH ranks AS (SELECT id,character_level AS lvl,character_xp AS xp FROM players
      UNION ALL SELECT player_id,level,xp FROM player_skills)
    SELECT p.n,lvl,xp FROM ranks JOIN storm.people p USING(id) WHERE lvl NOT BETWEEN 1 AND 100 OR xp<0
      OR (lvl>1 AND xp<least(100,10*lvl)*lvl*lvl) OR (lvl<100 AND xp>=least(100,10*(lvl+1))*(lvl+1)*(lvl+1))
    """,
    "private": """
    -- A private unlock may only reach a device of a player who actually earned it.
    SELECT e.who FROM storm.earned e LEFT JOIN player_achievements a ON a.player_id=e.who AND a.achievement_id=e.achievement
    WHERE a.player_id IS NULL
    """,
}

# Each simulated device has a real, continuously drained Socket.IO connection.
class Device:
    def __init__(self, run, actor, token):
        self.run, self.actor = run, actor
        self.lock = threading.Lock()
        self.closing = False
        self.revoked = threading.Event()
        self.echo = threading.Event()
        self.zone_echo = threading.Event()
        self.stream = socket.create_connection(("127.0.0.1", run.server.port), timeout=15)
        self.reader = self.stream.makefile("rb")
        nonce = base64.b64encode(os.urandom(16))
        self.stream.sendall(b"GET /socket.io/?EIO=4&transport=websocket HTTP/1.1\r\nHost: trial\r\nConnection: Upgrade\r\n"
                            b"X-Forwarded-For: " + actor.address.encode("ascii") + b"\r\n"
                            b"Upgrade: websocket\r\nSec-WebSocket-Version: 13\r\nSec-WebSocket-Key: " + nonce + b"\r\n\r\n")
        status = self.reader.readline().split()
        while self.reader.readline() not in (b"", b"\r\n"):
            pass
        if status[1:2] != [b"101"] or not self.read().startswith("0"):
            raise RuntimeError("websocket upgrade failed")
        self.send("40" + json.dumps({"token": token}))
        if not self.read().startswith("40"):
            raise RuntimeError(f"socket auth failed for {actor.n}")
        self.stream.settimeout(60)
        self.thread = threading.Thread(target=self.receive, daemon=True)
        self.thread.start()

    def send(self, packet):
        data = packet.encode()
        n = len(data)
        mask = os.urandom(4)
        length = bytes([128+n]) if n < 126 else b"\xfe" + n.to_bytes(2, "big")
        with self.lock:
            self.stream.sendall(b"\x81" + length + mask + bytes(b ^ mask[i % 4] for i, b in enumerate(data)))

    def read(self):
        header = self.reader.read(2)
        if len(header) != 2 or header[0] == 136:
            raise EOFError()
        n = header[1]
        if n >= 126:
            n = int.from_bytes(self.reader.read(2 if n == 126 else 8), "big")
        if n > 4194304 or header[0] != 129:
            raise ValueError("unexpected socket frame")
        return self.reader.read(n).decode()

    def receive(self):
        a = self.actor
        try:
            while True:
                packet = self.read()
                if packet == "2":
                    self.send("3")
                if packet in ("41", "1"):
                    raise EOFError()
                if not packet.startswith("42"):
                    continue
                event, data = json.loads(packet[2:])
                self.run.events.append(event)
                if event == "session:revoked":
                    if not a.logging_out:
                        self.run.fault(a, "unexpected revocation")
                    self.revoked.set()
                elif event == "achievement_unlocked":
                    self.run.earned.append((a.id, data["id"]))
                elif event == "chat:message":
                    room = data["channelId"]
                    if room.startswith("guild:") and room != "guild:" + a.guild:
                        self.run.fault(a, "wrong guild recipient")
                    if data.get("message", "").startswith("Zone post "):
                        if room != "zone:" + a.probe_zone:
                            self.run.fault(a, "wrong zone recipient")
                        if data.get("playerId") == a.id:
                            self.zone_echo.set()
                    if data.get("message") == self.run.marker(a):
                        self.echo.set()
        except (OSError, EOFError, ValueError, KeyError, TypeError) as error:
            if not self.closing and not self.revoked.is_set():
                self.run.fault(a, "live " + type(error).__name__)

    def close(self):
        self.closing = True
        try:
            self.stream.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
        self.thread.join(2)
        self.reader.close()
        self.stream.close()


class Actor:
    def __init__(self, n, seed):
        self.n, self.name = n, f"Storm{n:04}"
        self.rng = random.Random(f"{seed}/{n}")
        self.auth = {"email": self.name + "@example.invalid", "password": "Example-Storm-681!"}
        self.address = f"192.0.{n // 250}.{n % 250 + 1}"
        self.devices = []
        self.logging_out = False
        self.probe_zone = ""
        self.spent = self.treasury = 0
        self.members = None
        self.token = self.extra = self.guild = self.friend = ""
        self.lock = threading.Lock()

    def disconnect(self):
        for d in self.devices:
            d.close()
        self.devices.clear()


def cost(path, body, data):
    if path == "/guild":
        return 50000
    if path.endswith("/contribute/turns"):
        return body["amount"] if body["source"] == "player" else 0
    if path == "/zones/travel":
        return data["travelCost"] - data["refundedTurns"]
    if path.endswith("/spar"):
        return 200
    if path == "/pvp/scout":
        return 100
    if path.startswith("/expedition/") and path.endswith("/signup"):
        return 300
    if path == "/exploration/start" and data["refundedTurns"]:
        return body["turns"] - data["refundedTurns"]
    if path in ("/combat/start", "/exploration/start", "/gathering/mine", "/crafting/craft"):
        return data["turns"]["spent"]
    if path in ("/casino/exchange", "/pvp/challenge", "/hp/recover"):
        return data["turnsSpent"]
    if path == "/inventory/repair":
        return data.get("turnCost", 0)
    return 0


class Storm:
    def __init__(self, args, pool):
        self.args, self.pool = args, pool
        self.actors = [Actor(i, args.seed) for i in range(args.players)]
        self.leaders = self.actors[::GROUP]
        for a in self.actors:
            a.leader = self.leaders[a.n // GROUP]
            a.peer = self.actors[(a.n ^ 1) % len(self.actors)]
        self.mails, self.events, self.earned, self.errors, self.responses = [], [], [], [], []
        self.round = self.kills = self.cuts = 0
        self.cut_lock = threading.Lock()
        self.boss_entries = set()
        self.fault_types = Counter()
        self.refusals = []
        self.server = None

    def fault(self, actor, reason):
        entry = f"{actor.n if actor else '-'} wave={self.round} {reason}"
        self.errors.append(entry)
        kind = reason.split()[0]
        self.fault_types[kind] += 1
        if self.fault_types[kind] <= 8:
            print("FAULT", entry, flush=True)

    def start(self, proxy=None):
        self.server = check.Server(self.args.program, proxy.url if proxy else check.DATABASE, log=subprocess.DEVNULL,
                                   WORKERS=12, PASSWORD_THREADS=4, PER_ADDRESS=2048)
        self.server.ready()

    def stop(self):
        for a in self.actors:
            a.disconnect()
        if self.server and self.server.process.poll() is None and self.server.stop() != 0:
            self.fault(None, "unclean stop")

    def wave(self, fn, actors=None):
        return list(self.pool.map(fn, self.actors if actors is None else actors))

    def call(self, a, path, body=None, *, method=None, label=None, auth=None, required=False, cut=False, crash=False):
        method = method or ("GET" if body is None else "POST")
        label = label or path.strip("/").replace("/", ".")
        token = a.token if auth is None else auth
        headers = {"x-forwarded-for": a.address, "content-type": "application/json"}
        if token:
            headers["authorization"] = "Bearer " + token
        conn = http.client.HTTPConnection("127.0.0.1", self.server.port, timeout=15)
        start = monotonic()
        status, data = 0, {}
        try:
            conn.request(method, "/api/v1" + path, None if body is None else json.dumps(body), headers)
            if cut:
                with self.cut_lock:
                    self.cuts += 1
            else:
                reply = conn.getresponse()
                status = reply.status
                data = json.loads(reply.read() or b"{}") or {}
        except (OSError, http.client.HTTPException, ValueError) as error:
            if not crash or isinstance(error, TimeoutError):
                self.fault(a, f"{method} {path} {type(error).__name__}")
        finally:
            conn.close()
        elapsed = monotonic() - start
        self.responses.append((label, status, elapsed))
        ok = 200 <= status < 300
        error = data.get("error") if isinstance(data, dict) else None
        code = error.get("code") if isinstance(error, dict) else None
        if elapsed > 15 or status >= 500 or (required and not ok):
            self.fault(a, f"{method} {path} status={status} code={code} elapsed={elapsed:.3f}")
        if path == "/friends/mail":
            outcome = "ok" if ok else "refused" if 400 <= status < 500 else "unknown"
            self.mails.append((body["subject"], a.n, a.peer.n, outcome))
        if not ok:
            if status >= 400:
                self.refusals.append((label, status, code))
            if required:
                raise RuntimeError(f"required request failed: {method} {path}")
            return None
        if method == "POST":
            with a.lock:
                a.spent += cost(path, body, data)
                if path.startswith("/boss/") and path.endswith("/signup"):
                    key = (a.n, path, data["participant"]["roundNumber"])
                    if key not in self.boss_entries:
                        a.spent += 200
                        self.boss_entries.add(key)
                if path == "/expedition/launch":
                    a.treasury -= 50000
                if path.endswith("/contribute/turns") and body["source"] == "guild":
                    a.treasury -= body["amount"]
        return data

    def login(self, a, new=False):
        path = "/auth/register" if new else "/auth/login"
        body = dict(a.auth, username=a.name) if new else a.auth
        reply = self.call(a, path, body, auth="", required=True)
        a.token, a.refresh = reply["accessToken"], reply["refreshToken"]
        a.id = reply["player"]["id"]

    def marker(self, a):
        return f"Storm {self.kills} {a.n}"

    def connect(self, a):
        a.devices = [Device(self, a, a.token)]
        if a.extra:
            a.devices.append(Device(self, a, a.extra))
        a.devices[0].send(check.said("chat:send", channelType="guild", channelId="guild:" + a.guild, message=self.marker(a)))

    def connect_all(self):
        self.wave(self.connect)
        end = monotonic() + 10
        for a in self.actors:
            if not a.devices[0].echo.wait(max(0, end - monotonic())):
                self.fault(a, "missing guild chat echo")

    def relog(self, a):
        a.logging_out = True
        self.call(a, "/auth/logout", {"refreshToken": a.refresh}, required=True)
        if not a.devices[0].revoked.wait(8):
            self.fault(a, "missed logout")
        a.disconnect()
        a.logging_out = False
        self.login(a)
        a.devices.append(Device(self, a, a.token))

    def found(self, a):
        k = a.n // GROUP
        tag = "S" + chr(65 + k // 26) + chr(65 + k % 26)
        a.guild = self.call(a, "/guild", {"name": f"Storm {tag}", "tag": tag}, required=True)["id"]
        self.call(a, "/guild/" + a.guild, {"recruitmentMode": "open", "taxRate": 10}, method="PATCH", label="open", required=True)

    def join(self, a):
        a.guild = a.leader.guild
        if a is not a.leader:
            self.call(a, "/guild/" + a.guild + "/join", {}, label="join", required=True)
        if a.n % 2 == 0 and a.n+1 < len(self.actors):
            request = self.call(a, "/friends/request", {"targetId": a.peer.id}, required=True)
            self.call(a.peer, "/friends/requests/" + request["friendshipId"] + "/accept", {}, label="accept", required=True)

    def project(self, a):
        a.treasury = 100000
        base = "/guild/" + a.guild
        a.project = self.call(a, base + "/projects/start", {"projectKey": "war_room"}, label="project", required=True)["id"]
        self.call(a, base + "/contracts", label="contracts", required=True)

    def roster(self, a):
        page = self.call(a, "/guild", label="roster", required=True)
        a.members = page["guild"]["memberCount"]
        if len(page["members"]) != a.members:
            self.fault(a, "roster size mismatch")

    def setup(self):
        with ThreadPoolExecutor(8) as signup:
            list(signup.map(lambda a: self.login(a, True), self.actors))
        # Each new recording of the world gives this item another ID.
        [[self.scroll]] = database("SELECT id FROM shop_items WHERE key='attribute_reset_scroll';")
        kits = database(FIXTURE)
        if len(kits) != len(self.actors):
            raise RuntimeError("missing starter kits " + str(len(kits)))
        for n, sword, ore, leather, node, loot in kits:
            a = self.actors[int(n)]
            a.sword, a.ore, a.leather, a.node, a.loot = sword, ore, leather, node, loot
        with ThreadPoolExecutor(6) as login:
            list(login.map(self.login, [a for a in self.actors if a.n % GROUP < 2]))
        for a in self.actors[2::10] or self.actors[:1]:
            a.extra = a.token
            self.login(a)
        self.wave(self.found, self.leaders)
        self.wave(self.join)
        database("UPDATE guilds SET level=10,treasury_turns=100000;")
        self.wave(self.project, self.leaders)
        for n, friend in database("""SELECT p.n,f.id FROM friendships f JOIN storm.people p ON p.id=f.sender_id
                                      JOIN storm.people b ON b.id=f.receiver_id WHERE f.status='accepted'"""):
            a = self.actors[int(n)]
            a.friend = a.peer.friend = friend
        self.connect_all()
        self.wave(self.relog, self.actors[1::10])
        print("registered", len(self.actors), "guilds", len(self.leaders), flush=True)

    def mail(self, a, tag, **options):
        return self.call(a, "/friends/mail", {"recipientId": a.peer.id, "subject": f"Storm-{tag}-{a.n}",
                                             "body": "A present", "giftGold": 100}, **options)

    def contribute(self, a, source):
        path = "/guild/" + a.guild + "/projects/" + a.leader.project + "/contribute/turns"
        return self.call(a, path, {"amount": 100, "source": source}, label="contribute-" + source)

    def boss(self):
        # The server's own clock can hold the slot for a new event at this moment. Then the admin asks again.
        for attempt in range(10):
            spawn = self.call(self.actors[0], "/admin/boss/spawn", {"mobTemplateId": WOLF, "zoneId": FOREST}, required=attempt == 9)
            if spawn:
                break
            assert self.refusals[-1][1:] == (409, "SLOT_CONFLICT"), self.refusals[-1]
            sleep(0.2)
        path = "/boss/" + spawn["encounter"]["id"]
        database("UPDATE boss_encounters SET next_round_at=timestamp '2099-01-01',current_hp=1;")
        jobs = [a for a in self.actors for _ in range(1 + int(a.n % 4 == 0))]
        self.wave(lambda a: self.call(a, path + "/signup", {"autoSignUp": False}, label="boss.signup"), jobs)
        database("UPDATE boss_encounters SET next_round_at=timestamp '2001-01-01';")
        self.wave(lambda a: self.call(a, path, label="boss.round"), self.actors[:12])
        if database("SELECT count(*) FROM boss_encounters WHERE status='defeated'") != [["1"]]:
            self.fault(None, "no boss payment")

    def duplicate(self, fn):
        # Submit both copies together, without nesting any waits in the worker pool.
        jobs = [self.pool.submit(fn, a, token) for a in self.actors for token in (a.token, a.extra or a.token)]
        results = [job.result() for job in jobs]
        for a, one, two in zip(self.actors, results[::2], results[1::2]):
            if (one is None) == (two is None):
                self.fault(a, "duplicate " + fn.__name__ + " expected one success")

    def loot(self, a, token):
        return self.call(a, "/inventory/loot/claim", {"sessionId": a.loot, "selectedIndices": [0]}, auth=token)

    def shop(self, a, token):
        return self.call(a, "/shop/purchase/" + self.scroll, {}, label="buy", auth=token)

    def claim(self, a, token):
        return self.call(a, "/quests/" + a.quest + "/claim", {}, label="quest.claim", auth=token)

    def quests(self):
        self.wave(lambda a: self.call(a, "/quests", required=True))
        # Complete one daily per player before racing the two claims.
        completed = database("""WITH chosen AS (
            SELECT DISTINCT ON (p.n) p.n,q.id FROM storm.people p JOIN player_quests q ON q.player_id=p.id
            WHERE q.cadence='daily' ORDER BY p.n,q.quest_key,q.id)
            UPDATE player_quests q SET status='completed',current_value=q.target_value,completed_at=now()
            FROM chosen c WHERE q.id=c.id RETURNING c.n,q.id;""")
        if len(completed) != len(self.actors):
            raise RuntimeError("daily assignment incomplete")
        for n, quest in completed:
            self.actors[int(n)].quest = quest
        self.duplicate(self.claim)

    def raid_join(self, a, token):
        return self.call(a, a.leader.raid + "/signup", {}, label="raid.signup", auth=token)

    def raid_start(self, a):
        r = self.call(a, "/expedition/launch", {"tier": 1}, required=True)
        a.raid = "/expedition/" + r["expedition"]["id"]

    def raid(self):
        self.wave(lambda a: self.call(a, "/hp/recover", {}))
        self.wave(self.raid_start, self.leaders)
        # Shorten the first fight so even a small party exercises the real room payout.
        database("""UPDATE guild_expeditions SET room_definitions=jsonb_set(room_definitions,'{0,mobs}',
                    (SELECT jsonb_agg(jsonb_set(m,'{hp}','1') ORDER BY pos)
                     FROM jsonb_array_elements(room_definitions->0->'mobs') WITH ORDINALITY AS f(m,pos)));""")
        self.duplicate(self.raid_join)
        self.wave(lambda a: self.call(a, a.raid + "/force-start", {}, label="raid.start", required=True), self.leaders)
        for _ in range(3):
            database("UPDATE guild_expeditions SET next_round_at=timestamp '2001-01-01' WHERE status='in_progress';")
            self.wave(lambda a: self.call(a, a.leader.raid, label="raid.round"))
            if database("SELECT count(*) FROM guild_expedition_members WHERE tokens_earned>0") != [["0"]]:
                break
        if database("SELECT count(*) FROM guild_expedition_members WHERE tokens_earned>0") == [["0"]]:
            self.fault(None, "no expedition payment")

    def wild(self, a):
        choices = [("/combat/start", {"zoneId": FOREST, "mobTemplateId": MOUSE}),
                   ("/gathering/mine", {"playerNodeId": a.node, "turns": 60}),
                   ("/exploration/start", {"zoneId": FOREST, "turns": 100})]
        a.rng.shuffle(choices)
        for path, body in choices:
            self.call(a, path, body)

    def zones(self):
        # Half leave the forest without switching the socket subscription. Old listeners must be filtered.
        def travel(a):
            self.call(a, "/zones/travel", {"zoneId": TOWN})

        self.wave(travel, self.actors[::2])
        senders = {}
        for n, zone in database("""SELECT s.n,p.current_zone_id FROM storm.people s JOIN players p USING(id) ORDER BY s.n"""):
            a = self.actors[int(n)]
            a.probe_zone = zone
            senders.setdefault(zone, a)
        if len(senders) < 2:
            self.fault(None, "zone separation not exercised")
        for zone, a in senders.items():
            device = a.devices[0]
            device.send(check.said("chat:switch-zone", zoneId=zone))
            device.send(check.said("chat:send", channelType="zone", channelId="zone:" + zone, message=f"Zone post {a.n}"))
            if not device.zone_echo.wait(5):
                self.fault(a, "missing zone chat echo")
        self.wave(travel, self.actors[1::2])

    def town(self, a):
        self.call(a, "/crafting/craft", {"recipeId": RECIPE, "quantity": a.rng.randint(1, 3)})
        if a.n % GROUP in (2, 3) or len(self.actors) == 2:
            self.call(a, "/equipment/equip", {"itemId": a.sword, "slot": "main_hand"})
        self.call(a, "/inventory/repair", {"itemId": a.sword})
        self.call(a, "/inventory/stash/withdraw", {"itemId": a.leather})
        self.call(a, "/inventory/sell", {"itemId": a.leather, "quantity": 1})
        self.call(a, "/vex/exchanges/wayfarer_aegis/purchase", {})
        self.call(a, "/casino/exchange", {"turns": 100})
        self.call(a, "/casino/roulette/round")
        self.call(a, "/casino/roulette/bet", {"betType": "red", "betValue": "red", "amount": 100})
        self.call(a, "/quests")
        self.call(a, "/chat/activity/npc-reaction?npcKey=town-guard")
        self.call(a, "/player/settings", {"lowHpWarning": False}, method="PATCH")
        self.contribute(a, "player")
        if a is a.leader:
            self.contribute(a, "guild")
        self.mail(a, "gift")
        if a.friend:
            self.call(a, "/friends/" + a.friend + "/spar", {}, label="spar")
        self.call(a, "/pvp/scout", {"targetId": a.peer.id})
        self.call(a, "/pvp/challenge", {"targetId": a.peer.id}, label="arena.tin" if a.n % GROUP in (2, 3) else "arena")

    def random_action(self, a):
        path, body = a.rng.choice([
            ("/zones/travel", {"zoneId": a.rng.choice([FOREST, TOWN])}),
            ("/gathering/mine", {"playerNodeId": a.node, "turns": 60}),
            ("/exploration/start", {"zoneId": FOREST, "turns": 100}),
            ("/combat/start", {"zoneId": FOREST, "mobTemplateId": MOUSE}),
            ("/inventory/sell", {"itemId": a.ore, "quantity": 1}),
            ("/crafting/craft", {"recipeId": RECIPE}),
            ("/vex/exchanges", None), ("/inventory", None), ("/friends/mail/inbox", None),
            ("/quests", None), ("/friends", None), ("/pvp/challenge", {"targetId": a.peer.id}),
            ("/casino/exchange", {"turns": 100}), ("/casino/roulette/round", None),
            ("/guild/" + a.guild + "/contracts", None), ("/player/settings", {"lowHpWarning": bool(a.rng.randrange(2))}),
            ("mail", None), ("contribute", None)])
        if path == "mail":
            self.mail(a, self.round)
        elif path == "contribute":
            self.contribute(a, "player")
        else:
            self.call(a, path, body, method="PATCH" if path.endswith("/settings") else None,
                      label="contracts" if path.endswith("/contracts") else None,
                      auth=a.extra if a.extra and self.round % 2 else a.token)

    def crash(self):
        self.wave(lambda a: self.mail(a, f"drop{self.kills}", cut=True), self.actors[::4])
        # Hold one player until PostgreSQL confirms a live waiter, then kill with other mail in flight.
        lock = check.Session()
        try:
            lock.ask("BEGIN; SELECT 1 FROM players WHERE username='Storm0000' FOR UPDATE;")
            jobs = [self.pool.submit(self.mail, a, f"kill{self.kills}", crash=True) for a in self.actors]
            check.waits()
            for a in self.actors:
                for d in a.devices:
                    d.closing = True
            self.server.process.kill()
            if self.server.process.wait(10) != -9:
                self.fault(None, "expected SIGKILL")
            self.kills += 1
        finally:
            lock.close()
        for job in jobs:
            job.result()
        self.wave(Actor.disconnect)
        self.start()
        # The database retains the one-second guild chat cooldown across restarts.
        sleep(1.1)
        self.connect_all()

    def audit(self):
        self.wave(self.roster, self.leaders)
        ledger = [[a.n, a.spent, a.members, a.leader.n, a.treasury] for a in self.actors]
        script = ["BEGIN ISOLATION LEVEL REPEATABLE READ; TRUNCATE storm.expected,storm.sent,storm.earned;"]
        for table, records in [("expected", ledger), ("sent", self.mails), ("earned", self.earned[:])]:
            script.append("COPY storm." + table + " FROM STDIN;")
            for record in records:
                script.append("\t".join(str(v).replace("\\", "\\\\").replace("\t", "\\t").replace("\n", "\\n")
                                        if v is not None else r"\N" for v in record))
            script.append(r"\.")
        for name, query in CHECKS.items():
            script.append(f"SELECT '{name}',v::text FROM ({query}) v LIMIT 5;")
        script.append("COMMIT;")
        for name, witness in database("\n".join(script)):
            self.fault(None, f"{name} {witness}")
        print("audit", self.kills, "kills", self.round, "waves", len(self.responses), "requests", len(self.errors), "faults", flush=True)

    def run(self):
        rows.load(rows.tables())
        database(AUDIT)
        proxy = check.Proxy()
        self.start(proxy)
        self.setup()
        self.clock(MONDAY, 0)
        self.quests()
        self.duplicate(self.loot)
        proxy.plan = "after"
        self.duplicate(self.shop)
        print("lost COMMIT probes", proxy.probes, flush=True)
        if proxy.plan is not None or not proxy.probes:
            self.fault(None, "lost COMMIT was not probed")
        self.boss()
        self.wave(self.wild)
        self.zones()
        self.wave(self.town)
        self.audit()
        for i in range(3):
            if i:
                self.crash()
            if i == 2:
                self.raid()
            until = monotonic() + self.args.seconds / 3
            window, waves = monotonic(), 0
            while True:
                self.round += 1
                self.wave(self.random_action)
                waves += 1
                # Leave room below 120 API calls per address per minute for the fixed scenarios and audits.
                if waves == 60:
                    sleep(max(0, min(until, window + 60.1) - monotonic()))
                    window, waves = monotonic(), 0
                if monotonic() >= until:
                    break
            self.audit()
        self.clock(MONDAY + WEEK, 1)
        self.clock(MONDAY + WEEK, 0)
        self.wave(Actor.disconnect)
        self.audit()
        if self.args.mutations:
            self.mutations()

    def mutations(self):
        # Each copy-on-write fault runs on the same final state and is always rolled back.
        faults = {
            "turns": "UPDATE turn_banks SET current_turns=current_turns+100 WHERE player_id=(SELECT id FROM storm.people WHERE n=0)",
            "items": "UPDATE items SET in_stash=true WHERE id IN (SELECT item_id FROM player_equipment WHERE item_id IS NOT NULL)",
            "guild": "UPDATE guild_members SET role='member' WHERE role='leader'",
            "boss": "UPDATE boss_encounters SET rewards_by_player='{}' WHERE status='defeated'",
            "expedition": "UPDATE players SET expedition_tokens=expedition_tokens+5 WHERE expedition_tokens>0",
            "letters": "DELETE FROM friend_mails WHERE subject='Storm-gift-0'",
            "receipts": "DELETE FROM rattle.receipts WHERE action=(SELECT action FROM storm.paid LIMIT 1)",
            "crowns": "DELETE FROM player_crowns WHERE id=(SELECT id FROM player_crowns LIMIT 1)",
            "quests": "UPDATE player_quest_state SET quest_tokens=quest_tokens+10",
            "levels": "UPDATE players SET character_xp=0 WHERE username='Storm0000'",
        }
        for name, change in faults.items():
            query = CHECKS[name]
            test = f"SELECT count(*) FROM ({query}) v;"
            result = database(f"BEGIN; {test} {change}; {test} ROLLBACK;")
            if result[0] != ["0"] or int(result[1][0]) == 0:
                self.fault(None, "mutation unproved " + name)
            else:
                print("caught", name, result[1][0])

    def clock(self, when, count):
        subprocess.run(["bin/awards_trial", str(when), str(count)], timeout=90, check=True)

    def summary(self):
        counts = Counter(name for name, code, _ in self.responses if 200 <= code < 300)
        refused = Counter(self.refusals)
        print("successes", dict(sorted(counts.items())))
        print("refused", dict(refused))
        print("seed", self.args.seed, "players", len(self.actors), "requests", len(self.responses),
              "max", round(max((s for _, _, s in self.responses), default=0), 3), "events", dict(Counter(self.events)),
              "SIGKILL", self.kills, "abandoned", self.cuts, "faults", len(self.errors), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("program")
    parser.add_argument("--seed", default="1")
    parser.add_argument("--seconds", type=float, default=15)
    parser.add_argument("--players", type=int, default=40)
    parser.add_argument("--mutations", action="store_true")
    # The request service only admits arguments beginning with a word character.
    args = parser.parse_args([("--" + arg if arg.startswith(("players=", "seconds=", "seed=")) or arg == "mutations" else arg)
                              for arg in sys.argv[1:]])
    if args.players < 2 or not 0 <= args.seconds < float("inf"):
        parser.error("use at least two players and a finite non-negative duration")
    if database("SELECT current_database();") != [["pocketrealm_parity"]]:
        parser.error("requires the disposable lab")
    print("storm", args.seed, args.players, args.seconds, flush=True)
    with ThreadPoolExecutor(min(96, args.players * 2)) as pool:
        run = Storm(args, pool)
        try:
            run.run()
        finally:
            run.stop()
            run.summary()
        return int(bool(run.errors))


if __name__ == "__main__":
    sys.exit(main())
