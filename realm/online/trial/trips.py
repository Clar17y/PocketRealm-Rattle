"""Play random trips twice and compare everything that they leave behind.

    trips.py SERVER [fights | worlds]
    trips.py SERVER WORLDS FIRST [OTHER]

A world is made from its number: heroes of all levels with gear, potions, quests, guilds and events, and what they do
one after the other. Both times it begins with the same rows and gets the same draws. Every answer, every live message and
every row has to be the same. Only new ids differ, and they have to stand for the same things.

First the server plays it the slow way. It saves every fight and every cache of a trip before the next one begins, asks the
database again for each remembered answer, and refuses the action if it has become untrue. Or another program plays it first.
"""
from collections import Counter, defaultdict
import hashlib
import json
import random
import re
import socket
import sys
import threading
import time

from check import recording, run_tests, seeded, server, sql, standstill, token
from rows import insert, load, query, tables
import shared_numbers

NOW = "2026-06-17T12:00:00"
ID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}|\bc[a-z0-9]{24}\b")
SKILLS = ("melee", "ranged", "magic", "mining", "foraging", "woodcutting", "refining", "tanning", "weaving",
          "weaponsmithing", "armorsmithing", "leatherworking", "tailoring", "alchemy")
ATTRIBUTES = ("strength", "dexterity", "intelligence", "vitality", "luck", "evasion")
ACTIONS = ("light_attack", "normal_attack", "heavy_attack", "defend", "counter", "ward", "rending_slash", "venomous_strike",
           "power_strike", "taunt", "fortify", "rally", "regeneration", "fire_bolt", "aimed_shot", "execute", "whirlwind",
           "use_hp_potion", "use_stamina_potion", "use_mana_potion", "use_resist_potion", "use_elixir_of_power",
           "use_cleanse_potion")
NODES = ("magic_curse", "melee_cleave", "melee_execute", "ranged_volley", "magic_blizzard", "survival_rally", "survival_taunt",
         "magic_fire_bolt", "melee_whirlwind", "magic_life_drain", "magic_minor_heal", "melee_battle_cry", "survival_fortify",
         "ranged_aimed_shot", "magic_regeneration", "melee_power_strike", "melee_rending_slash", "melee_venomous_strike",
         "melee_iron_skin", "melee_unbreakable", "ranged_quick_draw", "magic_mana_flow", "survival_first_aid",
         "survival_toughness", "survival_undying", "survival_last_stand", "survival_second_wind", "survival_resourceful")
QUESTS = ("kill_mobs", "kill_prefix", "explore_turns", "open_chests", "travel_zones", "gather_resources", "weekly_kills",
          "weekly_gather", "weekly_explore")
PREFIXES = ("weak", "frail", "tough", "gigantic", "swift", "ferocious", "shaman", "venomous", "ancient", "spectral")
BUFFS = ("xp_boost", "durability_shield", "combat_damage", "combat_defence", "gathering_yield", "forge_luck")
RARITIES = ("common", "common", "uncommon", "rare", "epic", "legendary")
CONTRACTS = ("kill_count", "kill_family", "exploration_turns", "gather_actions")
PAGES = ("/inventory", "/quests", "/bestiary", "/combat/logs?pageSize=50", "/player/skills", "/player/buffs", "/player/equipment",
         "/achievements", "/zones", "/combat/sites?pageSize=50", "/gathering/nodes", "/events", "/player/attributes")

# What can happen on the way, as it stands in the answers.
MARKS = ('"leveledUp": true', '"isBroken": true', '"completed": true', '"aborted": true', '"respawnedTo"', '"pendingLootSessionIds"',
         '"explorationProgressPaused"', '"bossEncounterId"', '"percent": 100,', '"rarity": "epic"', '"rarity": "legendary"',
         '"actionId": "use_')

CONTENT = {table: list(records.values()) for table, records in recording("world").items()}
SETUP = recording("players")["setup"]
SAMPLE, ACCOUNT = (next(c["after"] for c in SETUP if c["table"] == table) for table in ("players", "accounts"))
TEMPLATES = {t["id"]: t for t in CONTENT["item_templates"]}
WILD = [zone for zone in CONTENT["zones"] if zone["zone_type"] == "wild"]
TOWNS = [zone for zone in CONTENT["zones"] if zone["zone_type"] == "town"]
MOBS = defaultdict(list)
for mob in CONTENT["mob_templates"]:
    if not mob["is_boss"] and not mob["is_expedition_mob"]:
        MOBS[mob["zone_id"]].append(mob)


def families(zone):
    return [f["mob_family_id"] for f in CONTENT["zone_mob_families"] if f["zone_id"] == zone]


def need(level):
    return 0 if level < 2 else min(100, 10 * level) * level * level


class World:
    """The rows of one world, and what its heroes do."""

    def __init__(self, number, heroes=20, steps=120):
        self.number, self.r = number, random.Random(number)
        self.rows, self.count = defaultdict(list), 0
        r = self.r
        self.numbers = {
            "EXPLORATION_CONSTANTS.AMBUSH_CHANCE_PER_TURN": r.choice((0.005, 0.005, 0.02)),
            "EXPLORATION_CONSTANTS.ENCOUNTER_SITE_CHANCE_PER_TURN": r.choice((0.0015, 0.01)),
            "EXPLORATION_CONSTANTS.RESOURCE_NODE_CHANCE": r.choice((0.0005, 0.01)),
            "EXPLORATION_CONSTANTS.HIDDEN_CACHE_CHANCE": r.choice((0.0002, 0.005, 0.01)),
            "EXPLORATION_CONSTANTS.TRAVEL_AMBUSH_CHANCE_PER_TURN": r.choice((0.04, 0.15)),
            "EQUIPMENT_CONSTANTS.ARMOR_ATTRIBUTE_PER_LEVEL": r.choice((0, 0, 0.5)),
        }
        self.exits = r.choice((None, 0.002, 0.01))
        self.idle = r.random() < 0.5
        self.heroes = [self.id() for _ in range(heroes)]
        self.style = {}
        for n, who in enumerate(self.heroes):
            self.hero(n, who)
        self.guilds()
        self.events()
        kinds = ["explore"] * 14 + ["travel"] * 3 + ["fight"] * 2 + ["rest"] * 3 + ["mine", "camp", "use"]
        self.steps = [(r.choice(self.heroes), r.choice(kinds), r.getrandbits(32), r.random(), r.random(), r.random(), r.random(),
                       r.sample(PAGES, 2)) for _ in range(steps)]

    def id(self):
        self.count += 1
        return f"49b2bb4e-feed-4000-8000-{self.number:06x}{self.count:06x}"

    def add(self, table, **row):
        self.rows[table].append(row)

    def item(self, who, template, quantity=1, stash=False):
        r, id = self.r, self.id()
        most = None if template["stackable"] else max(1, int(template["max_durability"] * r.choice((1, 1, 1.2))))
        bonus = {name: r.randint(1, 4) for name in r.sample(ATTRIBUTES, 2)} if most and r.random() < 0.4 else None
        self.add("items", id=id, template_id=template["id"], owner_id=who, quantity=quantity, max_durability=most,
                 current_durability=most and r.choice((0, 1, 2, 3, 8, most, most, most)), created_at=NOW, bonus_stats=bonus,
                 rarity=r.choice(RARITIES) if most else "common", in_stash=stash, is_soulbound=False)
        return id

    def room(self, who):
        """The free places of a hero's bag without those of a Champion."""
        worn = {row["item_id"]: row["slot"] for row in self.rows["player_equipment"] if row["player_id"] == who}
        size, used = 24, set()
        for row in self.rows["items"]:
            template = TEMPLATES[row["template_id"]]
            if row["owner_id"] != who:
                continue
            if row["id"] not in worn:
                used.add(template["id"] if template["stackable"] else row["id"])
            elif worn[row["id"]] == "backpack":
                size += 8 * template["tier"] + 2 * RARITIES[1:].index(row["rarity"])
        return size - len(used)

    def hero(self, n, who):
        r = self.r
        zone = r.choice(WILD[:4] + WILD) if r.random() < 0.96 else r.choice(TOWNS)
        foe = max((mob["level"] for mob in MOBS[zone["id"]]), default=1)
        rank = min(100, max(1, r.choice((1, foe // 2, foe, foe, foe + 5, foe + 15, 2 * foe + 10, 100)) + r.randint(-1, 2)))
        guided = zone["name"] == "Forest Edge" and r.random() < 0.1
        account = self.id()
        name = f"Trip{self.number}x{n}"
        premium = r.choice((False, False, True))
        # Every level brings one point.
        attributes, points = dict.fromkeys(ATTRIBUTES, 0), rank - 1
        for part in r.sample(ATTRIBUTES, 3):
            attributes[part] = r.randint(0, points)
            points -= attributes[part]
        hurt = r.choice((1, 20, 60, 100, 100, 250, 400, 1000))
        past = r.choice((NOW, NOW, "2026-06-17T11:58:00", "2026-06-17T09:00:00"))
        self.add("accounts", **{**ACCOUNT, "id": account, "email": name + "@example.invalid", "active_player_id": None,
                                "is_premium": premium, "premium_expires_at": r.choice(("2099-01-01T00:00:00", "2026-06-16T00:00:00"))
                                if premium else None})
        own = need(rank + 1) - r.choice((1, 20)) if r.random() < 0.3 and rank < 100 else need(rank)
        self.add("players", **{**SAMPLE, "id": who, "username": name, "account_id": account, "current_zone_id": zone["id"],
                               "home_town_id": r.choice(TOWNS)["id"], "character_level": rank, "character_xp": own,
                               "attributes": attributes, "attribute_points": points,
                               "current_hp": 0 if r.random() < 0.02 else hurt, "last_hp_regen_at": past,
                               "current_stamina": r.choice((0, 15, 100)), "current_mana": r.choice((0, 10, 50)),
                               "last_mana_regen_at": past, "last_stamina_regen_at": past,
                               "is_recovering": r.random() < 0.02, "recovery_cost": None,
                               "tutorial_step": 6 if guided else -1, "auto_skip_known_combat": r.random() < 0.3,
                               "last_travelled_from_zone_id": None})
        self.add("turn_banks", player_id=who, current_turns=86400 if r.random() < 0.85 else r.choice((50, 700, 5000)),
                 last_regen_at=past, regen_progress=r.choice((0, 40)))
        style = r.choice(SKILLS[:3])
        self.style[who] = style
        for skill in SKILLS:
            level = max(1, min(100, rank + r.randint(-3, 3))) if skill == style else r.choice((1, 1, 5, 12, 30))
            close = r.random() < 0.3 and level < 100
            self.add("player_skills", id=self.id(), player_id=who, skill_type=skill, level=level,
                     xp=need(level + 1) - r.choice((1, 5, 30)) if close else need(level),
                     daily_xp_gained=r.choice((0, 0, 0, 500, 50000)), last_xp_reset_at=r.choice((NOW, "2026-06-16T00:00:00")))
        self.gear(who, style, rank)
        self.places(who, zone)
        self.progress(who, zone)
        if r.random() < 0.05:
            self.camp(self.rows["players"][-1], zone if r.random() < 0.3 and zone in WILD else r.choice(WILD))

    def camp(self, player, zone):
        """A fight in a camp, which has ended if the camp is not where the hero is."""
        family = families(zone["id"])[0]
        mob = next(m["mob_template_id"] for m in CONTENT["mob_family_members"] if m["mob_family_id"] == family)
        player["active_encounter_site_id"] = id = self.id()
        self.add("encounter_sites", id=id, player_id=player["id"], zone_id=zone["id"], mob_family_id=family, name="Trip Camp",
                 size="small", total_rooms=1, current_room=1, discovered_at=NOW, source_log_id=None, room_strategy=None,
                 room_carry_state=None, mobs={"mobs": [{"slot": n, "mobTemplateId": mob, "role": "trash", "prefix": None,
                                                        "status": "alive", "room": 1} for n in range(3)]})

    def gear(self, who, style, rank):
        r = self.r
        templates = CONTENT["item_templates"]
        by_slot = defaultdict(list)
        for t in templates:
            if t["slot"] and t["required_level"] <= rank + 3 and t["required_skill"] in (None, style):
                by_slot[t["slot"]].append(t)
        for slot in ("main_hand", "off_hand", "head", "chest", "gloves", "legs", "boots", "belt", "ring", "charm", "neck", "backpack"):
            worn = None
            if by_slot[slot] and r.random() < (0.9 if slot == "main_hand" else 0.6):
                best = sorted(by_slot[slot], key=lambda t: (t["required_level"], t["id"]))
                worn = self.item(who, r.choice(best[-4:]))
            self.add("player_equipment", player_id=who, slot=slot, item_id=worn)
        potions = [t for t in templates if t["item_type"] == "consumable"]
        stacks = [t for t in templates if t["item_type"] == "resource"]
        for t in r.sample(potions, r.choice((0, 2, 5, 9))) + r.sample(stacks, r.choice((0, 3, 10))):
            self.item(who, t, r.choice((1, 1, 2, 7, 30)))
        pieces = [t for t in templates if t["slot"]]
        for t in r.choices(pieces, k=r.choice((0, 0, 0, 2, 5, 9, 14, 30))):
            self.item(who, t)
        if r.random() < 0.25:
            # A bag that is full, or nearly.
            for t in r.choices(pieces, k=max(0, self.room(who) - r.choice((0, 0, 1, 2)))):
                self.item(who, t)
        for t in r.choices(stacks + pieces, k=r.choice((0, 2))):
            self.item(who, t, stash=True)
        if r.random() < 0.5:
            self.add("skill_point_allocations", id=self.id(), player_id=who, created_at=NOW, updated_at=NOW,
                     allocations={node: 1 for node in r.sample(NODES, r.choice((0, 3, 9)))})
        if r.random() < 0.5:
            template = self.id()
            self.add("combat_templates", id=template, player_id=who, name="Trip", is_active=True, created_at=NOW, updated_at=NOW)
            for place in range(r.randint(1, 5)):
                kind = r.choice((None, None, "resource_below", "resource_above", "has_buff", "no_buff", "any_debuff"))
                level, effect = str(kind).startswith("resource"), str(kind).endswith("_buff")
                self.add("combat_template_slots", id=self.id(), template_id=template, sort_order=place, action_id=r.choice(ACTIONS),
                         condition_type=kind, resource=r.choice(("hp", "stamina", "mana")) if level else None,
                         threshold=r.choice((20, 50, 80)) if level else None,
                         effect_name=r.choice(("Elixir of Power", "Resist Potion", "Battle Cry", "Rally")) if effect else None,
                         then_action_id=r.choice(ACTIONS + ("use_hp_potion",) * 9) if kind else None)

    def places(self, who, zone):
        r = self.r
        ways = [c["to_zone_id"] for c in CONTENT["zone_connections"] if c["from_zone_id"] == zone["id"]]
        known = {zone["id"], TOWNS[0]["id"], *(way for way in ways if r.random() < 0.5)}
        for place in sorted(known):
            self.add("player_zone_discoveries", id=self.id(), player_id=who, zone_id=place, discovered_at=NOW)
        whole = zone["turns_to_explore"] or 0
        seen = r.choice((None, 0, 0.2, 0.2499, 0.25, 0.4, 0.4995, 0.7499, 0.8, 0.9, 0.995, 0.9999, 1))
        if seen is not None and whole:
            self.add("player_zone_explorations", id=self.id(), player_id=who, zone_id=zone["id"], turns_explored=int(whole * seen))
        for mob in MOBS[zone["id"]]:
            if r.random() < 0.5:
                self.add("player_bestiary", player_id=who, mob_template_id=mob["id"], first_encountered_at=NOW,
                         kills=r.choice((0, 1, 4, 9, 24, 49, 99, 499, 2000)))
                for prefix in r.sample(PREFIXES, r.choice((0, 0, 3))):
                    self.add("player_bestiary_prefixes", player_id=who, mob_template_id=mob["id"], prefix=prefix, first_seen_at=NOW,
                             kills=r.choice((1, 24, 99)))
            if r.random() < 0.15:
                most = mob["hp"]
                self.add("persisted_mobs", id=self.id(), player_id=who, mob_template_id=mob["id"], zone_id=zone["id"],
                         current_hp=max(1, most // 2), max_hp=most, damaged_at=r.choice((NOW, "2026-06-17T10:30:00")))
        for node in CONTENT["resource_nodes"]:
            if node["zone_id"] == zone["id"] and r.random() < 0.3:
                self.add("player_resource_nodes", id=self.id(), player_id=who, resource_node_id=node["id"], discovered_at=NOW,
                         remaining_capacity=r.choice((1, 40)), decayed_capacity=0)

    def progress(self, who, zone):
        r = self.r
        for key in r.sample(QUESTS, r.choice((0, 2, 4, 9))):
            target = r.choice((1, 2, 5, 20, 1000, 3000))
            state = r.choice(("active", "active", "active", "completed", "claimed"))
            self.add("player_quests", id=self.id(), player_id=who, quest_key=key, cadence="weekly" if "weekly" in key else "daily",
                     target_value=target, current_value=target if state != "active" else r.choice((0, max(0, target - 1), target // 2, target)),
                     reward_amount=5, status=state, filter_value=r.choice(PREFIXES) if key == "kill_prefix" else None, assigned_at=NOW,
                     expires_at=r.choice(("2026-06-18T12:00:00", "2026-06-18T12:00:00", "2026-06-17T11:00:00")),
                     completed_at=None if state == "active" else NOW, claimed_at=NOW if state == "claimed" else None)
        shop = CONTENT["shop_items"]
        for kind in r.sample(BUFFS, r.choice((0, 1, 3))):
            self.add("player_buffs", id=self.id(), player_id=who, buff_type=kind, remaining_uses=r.choice((1, 2, 20)),
                     bonus_value=r.choice((0.1, 0.15, 0.5)), shop_item_id=r.choice(shop)["id"], created_at=NOW)
        if r.random() < 0.6:
            near = lambda *limits: max(0, r.choice(limits) - r.choice((0, 1, 200)))
            self.add("player_stats", player_id=who, total_turns_spent=near(10000, 100000, 1000000), total_deaths=near(1, 10, 100),
                     updated_at=NOW)

    def guilds(self):
        r, members = self.r, self.heroes[:]
        r.shuffle(members)
        for n in range(3):
            team = [members.pop() for _ in range(r.choice((1, 3, 6))) if members]
            if not team:
                break
            guild = self.id()
            level = r.choice((1, 4, 10, 25))
            self.add("guilds", id=guild, name=f"Trip {self.number} {n}", tag=f"T{n}", description=None, leader_id=team[0], level=level,
                     xp=0, recruitment_mode="request_to_join", min_level_requirement=0, tax_rate=r.choice((0, 1, 5, 20)),
                     specialization=r.choice((None, "warfare", "industry", "exploration")), renown=0, seasonal_renown=0,
                     treasury_turns=r.choice((0, 1000, 99999, 499990)), created_at=NOW, season_id=None)
            for who in team:
                self.add("guild_members", guild_id=guild, player_id=who, role="leader" if who == team[0] else "member", joined_at=NOW,
                         total_turns_contributed=0, weekly_turns_contributed=r.choice((0, 300)),
                         last_active_at=r.choice((NOW, NOW, "2026-06-13T12:00:00")))
            for key in r.sample(CONTRACTS, r.choice((0, 2, 4))):
                target = r.choice((1, 3, 1000))
                self.add("guild_contracts", id=self.id(), guild_id=guild, contract_key=key, target_value=target,
                         current_value=r.choice((0, target - 1)), status="active", week_started_at="2026-06-15T00:00:00",
                         expires_at="2026-06-22T00:00:00", reward_guild_xp=r.choice((500, 5000)), reward_treasury_turns=5000, reward_renown=3)
            for kind in r.sample(("xp_boost", "gathering_yield", "iron_skin", "warriors_might", "crafting_fortune"), r.choice((0, 2, 5))):
                self.add("guild_upgrades", id=self.id(), guild_id=guild, upgrade_type=kind, tier=r.randint(1, 3), activated_at=NOW,
                         expires_at=r.choice(("2026-06-17T14:00:00", "2026-06-17T11:00:00")), activated_by=team[0])
            for key in r.sample(("war_room", "guild_forge", "scout_network"), r.choice((0, 1, 3))):
                done = r.random() < 0.7
                self.add("guild_projects", id=self.id(), guild_id=guild, project_key=key, turns_contributed=0, materials_progress={},
                         status="completed" if done else "active", started_at=NOW, completed_at=NOW if done else None)

    def events(self):
        r = self.r
        busy = Counter(row["current_zone_id"] for row in self.rows["players"])
        for _ in range(r.choice((0, 3, 8))):
            zone = r.choice([z for z in WILD if busy[z["id"]]] or WILD)
            effect = r.choice(("damage", "hp", "spawn_rate", "drop_rate", "yield")) + r.choice(("_up", "_down"))
            aim = r.choice(("", "", "mob", "family"))
            local = families(zone["id"])
            names = {f["id"]: f["name"] for f in CONTENT["mob_families"]}
            self.add("world_events", id=self.id(), type="resource" if effect.startswith("yield") else "mob", zone_id=zone["id"],
                     title="Trip", description="Made for a trial.", effect_type=effect, effect_value=r.choice((0.1, 0.25, 0.5)),
                     target_mob_id=r.choice(MOBS[zone["id"]])["id"] if aim == "mob" else None,
                     target_family=names[r.choice(local)] if aim == "family" and local else None, target_resource=None,
                     started_at="2026-06-17T11:00:00", status="active", created_by="system",
                     expires_at=r.choice(("2026-06-17T14:00:00", "2026-06-17T14:00:00", "2026-06-17T11:59:00")))
        if r.random() < 0.5:
            boss = r.choice([m for m in CONTENT["mob_templates"] if m["is_boss"]])
            event = self.id()
            self.add("world_events", id=event, type="boss", zone_id=r.choice(WILD)["id"], title="Trip", description="A boss.",
                     effect_type="damage_up", effect_value=0, target_mob_id=None, target_family=None, target_resource=None,
                     started_at=NOW, expires_at=None, status="active", created_by="player_discovery")
            self.add("boss_encounters", id=self.id(), event_id=event, mob_template_id=boss["id"], current_hp=boss["hp"], max_hp=boss["hp"],
                     base_hp=boss["hp"], scaled_at=None, round_number=0, next_round_at="2026-06-17T13:00:00", status="waiting", killed_by=None)

    def prepare(self, names):
        """Put the database into the state in which this world begins."""
        load(names)
        text = ["BEGIN; SET LOCAL session_replication_role = replica; CREATE TEMP TABLE fixture(payload jsonb) ON COMMIT DROP;",
                "TRUNCATE rattle.receipts, rattle.attempts, rattle.cooldowns, rattle.room_fights, rattle.expedition_fights, "
                "rattle.merge_failures, rattle.pending_loot;"]
        for table, rows in self.rows.items():
            text += insert(table, rows[0], rows)
        text += [f"UPDATE game_numbers SET value={value} WHERE key='{key}';" for key, value in self.numbers.items()]
        if self.exits:
            text.append(f"UPDATE zones SET zone_exit_chance={self.exits} WHERE zone_type='wild';")
        if self.idle:
            text.append("INSERT INTO rattle.cooldowns(subject,until_ms) VALUES ('events:scheduler', 4102444800000);")
        sql("\n".join(text + ["COMMIT;"]))


class Listener:
    """One live connection. It keeps what the server says."""

    def __init__(self, port, who, address):
        self.said = []
        self.stream = socket.create_connection(("127.0.0.1", port), timeout=15)
        self.reader = self.stream.makefile("rb")
        self.stream.sendall(b"GET /socket.io/?EIO=4&transport=websocket HTTP/1.1\r\nHost: trial\r\nConnection: Upgrade\r\n"
                            b"X-Forwarded-For: " + address.encode() + b"\r\nUpgrade: websocket\r\nSec-WebSocket-Version: 13\r\n"
                            b"Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==\r\n\r\n")
        while self.reader.readline() not in (b"", b"\r\n"):
            pass
        assert self.read().startswith("0")
        self.send("40" + json.dumps({"token": token(who)}))
        assert self.read().startswith("40")
        # Nobody may speak for longer than it took to connect.
        self.stream.settimeout(None)
        self.ear = threading.Thread(target=self.listen, daemon=True)
        self.ear.start()

    def send(self, text):
        data = text.encode()
        size = bytes([128 + len(data)]) if len(data) < 126 else b"\xfe" + len(data).to_bytes(2, "big")
        self.stream.sendall(b"\x81" + size + bytes(4) + data)

    def read(self):
        head = self.reader.read(2)
        if len(head) < 2 or head[0] != 0x81:
            raise EOFError
        size = head[1] if head[1] < 126 else int.from_bytes(self.reader.read(2 if head[1] == 126 else 8), "big")
        return self.reader.read(size).decode()

    def listen(self):
        try:
            while True:
                text = self.read()
                if text == "2":
                    self.send("3")
                elif text.startswith("42"):
                    said = json.loads(text[2:])
                    # Who is online is told by the clock.
                    if said[0] != "chat:presence":
                        self.said.append(said)
        except (OSError, EOFError, ValueError):
            pass

    def close(self):
        assert self.ear.is_alive(), ("the live connection ended early", self.said[-1:])
        try:
            self.stream.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
        self.stream.close()


def stored(names):
    """Every row with its table, in the order in which the table keeps them, and the number of saved actions."""
    text = ["SET extra_float_digits=3;"]
    text += [f"SELECT '{name}', row_to_json(r)::text FROM {name} r ORDER BY r.ctid;"
             for name in [f'public."{name}"' for name in names] + [
                 "rattle.cooldowns", "rattle.room_fights", "rattle.expedition_fights", "rattle.pending_loot"]]
    text.append("SELECT 'rattle.receipts', count(*) FROM rattle.receipts;")
    return [tuple(line.decode().split("|", 1)) for line in query("\n".join(text))]


def play(world, names, program, settings):
    """Everything that the heroes of this world see, and the rows before and after it."""
    world.prepare(names)
    before = stored(names)
    seen = []
    # Lists without an order of their own come as the rows lie. One worker has one connection, where several would put new
    # rows into different pages.
    with server(program, TRUST_PROXY=1, WORKERS=1, **settings) as s:
        ears = {who: Listener(s.port, who, f"10.9.{n // 250}.{n % 250 + 1}") for n, who in enumerate(world.heroes)}
        place = [0]

        def ask(who, method, path, body=None, seed=None):
            place[0] += 1
            n = place[0]
            # Pages draw too, for instance new quests.
            seed = n * 2654435761 % 2**32 if seed is None else seed
            head = {"x-forwarded-for": f"10.{n >> 16 & 255}.{n >> 8 & 255}.{n & 255}", "x-request-id": seeded(seed)}
            status, answer, _ = s.ask(method, "/api/v1" + path, who, body, headers=head)
            seen.append((who, method, path, body, status, answer))
            return answer

        for who, kind, seed, a, b, c, d, pages in world.steps:
            # Whoever lies on the ground gets up first, but not always.
            if kind != "use" and d < 0.9 and ask(who, "GET", "/hp")["isRecovering"]:
                ask(who, "POST", "/hp/recover", {}, seed)
            zone = ask(who, "GET", "/zones")["currentZoneId"]
            path, body = request(world, who, zone, kind, a, b, c, d, lambda path: ask(who, "GET", path))
            if path:
                ask(who, "POST", path, body, seed)
            for page in pages:
                ask(who, "GET", page)
        for who in world.heroes:
            for page in ("/player", *PAGES):
                ask(who, "GET", page)
        time.sleep(0.3)
        for who in world.heroes:
            ears[who].close()
            seen.append((who, "LIVE", "LIVE", None, 0, ears[who].said))
    return before, seen, stored(names)


def pick(things, part, fields=()):
    """One of them, whatever order the page has."""
    if fields:
        things = sorted(things, key=lambda thing: json.dumps([thing[name] for name in fields]))
    return things[int(part * len(things))] if things else None


def request(world, who, zone, kind, a, b, c, d, page):
    if kind == "explore" and c < 0.95 and zone in [town["id"] for town in TOWNS]:
        kind = "travel"
    if kind == "travel":
        ways = [w["to_zone_id"] for w in CONTENT["zone_connections"] if w["from_zone_id"] == zone]
        return "/zones/travel", {"zoneId": pick(ways, a) or zone}
    if kind == "fight":
        foe = pick(MOBS[zone], b) if a < 0.5 else None
        return "/combat/start", {"zoneId": zone, **({"mobTemplateId": foe["id"]} if foe else {}),
                                 **({"attackSkill": world.style[who]} if c < 0.5 else {})}
    if kind == "rest":
        return "/hp/rest", {"turns": 20 + int(a * 400)}
    if kind == "mine":
        nodes = page("/gathering/nodes")["nodes"]
        node = pick([n for n in nodes if n["zoneId"] == zone] or nodes, a, ("resourceType", "remainingCapacity"))
        return ("/gathering/mine", {"playerNodeId": node["id"], "turns": 30 + int(b * 600)}) if node else (None, None)
    if kind == "camp":
        site = pick(page("/combat/sites?pageSize=50")["encounterSites"], a, ("siteName", "size", "totalMobs", "nextMobDisplayName", "currentRoomMobs"))
        return (f"/combat/sites/{site['encounterSiteId']}/auto-resolve", {}) if site else (None, None)
    if kind == "use":
        things = [i for i in page("/inventory")["items"] if i["template"]["itemType"] == "consumable"]
        thing = pick(things, a, ("templateId", "quantity"))
        return ("/inventory/use", {"itemId": thing["id"]}) if thing else (None, None)
    turns = 100 + int(a * a * 2400) if a < 0.97 else pick((99, 2501, 2500, 100.5), b)
    body = {"zoneId": zone if d < 0.98 else pick(WILD, a)["id"], "turns": turns}
    if 0.2 < b < 0.45:
        body["tier"] = 1 + int(c * 5)
    local = families(zone)
    if 0.4 < b < 0.6 and local:
        body["trackingFamilyId"] = pick(local, c)
    nodes = [n["id"] for n in CONTENT["resource_nodes"] if n["zone_id"] == zone]
    if 0.55 < b < 0.75 and nodes:
        body["prospectingResourceNodeId"] = pick(nodes, c) if d < 0.95 else pick(CONTENT["resource_nodes"], c)["id"]
    return "/exploration/start", body


class Ids:
    """The new ids of both programs stand for the same things, one for one."""

    def __init__(self, known):
        self.known, self.there, self.back, self.order = known, {}, {}, Counter()

    def shape(self, text):
        return ID.sub(lambda m: m[0] if m[0] in self.known else "", text)

    def answers(self, old, new, path):
        # Nearly all are the same but for new ids.
        one, two = json.dumps(old), json.dumps(new)
        if self.shape(one) == self.shape(two) and all(map(self.same, ID.findall(one), ID.findall(two))):
            return []
        return self.differ(old, new, path)

    def differ(self, old, new, path=""):
        if type(old) is not type(new) and {type(old), type(new)} != {int, float}:
            return [(path, old, new)]
        if isinstance(old, dict):
            # The order of the fields is a part of an answer.
            # Only the sums of the materials have none: the database groups them as it likes.
            fields = sorted if path.endswith("/materialTotals") else list
            if fields(old) != fields(new):
                return [(path + "/fields", list(old), list(new))]
            return [d for key in old for d in self.differ(old[key], new[key], f"{path}/{key}")]
        if isinstance(old, (list, tuple)):
            if len(old) != len(new):
                return [(path + "/length", len(old), len(new))]
            order = self.match(old, new)
            if order != sorted(order):
                self.order[re.sub(r"/\d+", "", path)] += 1
            return [d for n, place in enumerate(order) for d in self.differ(old[n], new[place], f"{path}/{n}")]
        if isinstance(old, str):
            if ID.sub("", old) == ID.sub("", new) and all(map(self.same, ID.findall(old), ID.findall(new))):
                return []
            return [(path, old, new)]
        return [] if old == new else [(path, old, new)]

    def match(self, old, new):
        """For each value of the one list its place in the other. Without the same content every value keeps its place."""
        texts = [[json.dumps(value) for value in side] for side in (old, new)]
        one, two = ([self.shape(text) for text in side] for side in texts)
        if sorted(one) != sorted(two):
            return list(range(len(old)))
        places = defaultdict(list)
        for n, shape in enumerate(two):
            places[shape].append(n)
        order = []
        for text, shape in zip(texts[0], one):
            # What looks alike goes by the ids that are known from earlier answers.
            mine = ID.findall(text)
            order.append(next((n for n in places[shape] if all(self.there.get(a, b) == b and self.back.get(b, a) == a
                                                               for a, b in zip(mine, ID.findall(texts[1][n])))), places[shape][0]))
            places[shape].remove(order[-1])
        return order

    def same(self, old, new):
        if old in self.known or new in self.known:
            return old == new
        return self.there.setdefault(old, new) == new and self.back.setdefault(new, old) == old


def named(rows, known, names):
    """Rows with every new id replaced by what it stands for: its own rows and all that name it."""
    where = defaultdict(list)
    for n, (table, text) in enumerate(rows):
        for id in set(ID.findall(text)):
            if id not in known:
                where[id].append(n)
    label = {id: names.get(id, "new") for id in where}
    for _ in range(4):
        fresh = {}
        for id, places in where.items():
            about = sorted(rows[n][0] + ID.sub(lambda m: "@" if m[0] == id else label.get(m[0], m[0]), rows[n][1]) for n in places)
            fresh[id] = hashlib.sha256((label[id] + "\0" + "\0".join(about)).encode()).hexdigest()[:16]
        label = fresh
    return [(table, ID.sub(lambda m: label.get(m[0], m[0]), text)) for table, text in rows]


def compare(world, first, second):
    """What the second program did otherwise."""
    before, seen, after = first
    again, other, end = second
    assert before == again, "the two runs began with different rows"
    known = {id for _, text in before for id in ID.findall(text)}
    ids, found = Ids(known), []
    for n, (one, two) in enumerate(zip(seen, other)):
        for path, old, new in ids.answers(one[4:], two[4:], re.sub(r"/[0-9a-f-]{36}", "", one[2]))[:6]:
            field = next((word for word in reversed(path.split("/")) if word and not word.isdigit() and word != "length"), "")
            found.append((f"answer {field}", f"{n} {one[1]} {one[2]} {json.dumps(one[3])} {one[0]}: {path} "
                          f"{json.dumps(old)[:300]} -> {json.dumps(new)[:300]}"))
    if len(seen) != len(other):
        found.append(("number of answers", f"{len(seen)} -> {len(other)}"))
    start = Counter(before)
    sides = []
    for rows, names in (after, {old: str(n) for n, old in enumerate(ids.there)}), (end, {new: str(n) for n, new in enumerate(ids.there.values())}):
        left = Counter(rows)
        gone = start - left
        new = named([row for row in rows if row not in start], known, names)
        sides.append((Counter(new), gone, new))
    for which, when in (0, "before"), (1, "after"):
        for (place, text), count in (sides[which][0] - sides[1 - which][0]).items():
            found.append((f"row {place}", f"{count} only {when} {text[:700]}"))
        for place, text in sides[which][1] - sides[1 - which][1]:
            found.append((f"row {place}", f"gone only {when} {text[:700]}"))
    # A list without an order of its own comes as the table keeps it, and PostgreSQL chooses the place of each new version.
    moved = Counter({"the page " + path: n for path, n in ids.order.items()})
    for place in {row[0] for row in sides[0][2]}:
        if [r for r in sides[0][2] if r[0] == place] != [r for r in sides[1][2] if r[0] == place]:
            moved[place] += 1
    return found, moved


def count(tally, before, seen, after):
    for place, text in (Counter(after) - Counter(before)).elements():
        tally[f"row {place}"] += 1
        if place == 'public."activity_logs"':
            for mark in MARKS:
                tally[f"log {mark}"] += text.count(mark)
    for who, method, path, body, status, answer in seen:
        kind = re.sub(r"/[0-9a-f-]{36}", "", path)
        if method == "POST":
            code = answer.get("error", {}).get("code", "") if isinstance(answer, dict) and status >= 400 else ""
            tally[f"{kind} {status} {code}".strip()] += 1
            if status == 200 and isinstance(answer, dict):
                for event in answer.get("events") or []:
                    if isinstance(event, dict):
                        outcome = (event.get("details") or {}).get("outcome", "") if isinstance(event.get("details"), dict) else ""
                        tally[f"  {event.get('type')} {outcome}".rstrip()] += 1
                text = json.dumps(answer)
                for mark in MARKS:
                    tally[f"  {mark}"] += text.count(mark)
        elif method == "LIVE":
            for name, *_ in answer:
                tally[f"  live {name}"] += 1
        elif status >= 500:
            tally[f"page {kind} {status}"] += 1


def play_all(program, numbers, rival=None, **size):
    """Play these worlds and print what happened there. Return what differs, and how often everything happened."""
    names, program = tables(), standstill(program)
    tally, moved, found, bad = Counter(), Counter(), [], 0
    with shared_numbers.table():
        # New statistics in the middle of a world could give a list without an order another one.
        query("ALTER SYSTEM SET autovacuum=off;\nSELECT pg_reload_conf();")
        try:
            for number in numbers:
                world = World(number, **size)
                one = play(world, names, rival or program, {} if rival else {"SAVE_SINGLY": "1", "ASK_AGAIN": "1"})
                two = play(world, names, program, {})
                differ, order = compare(world, one, two)
                for kind, text in differ[:12]:
                    print(f"world {number} {kind} {text}", flush=True)
                moved.update(order)
                found += differ
                bad += bool(differ)
                count(tally, *one)
        finally:
            query("ALTER SYSTEM RESET autovacuum;\nSELECT pg_reload_conf();")
    for name, n in sorted(tally.items()):
        print(f"{n:7} {name}")
    if moved:
        print("other order of rows in " + ", ".join(f"{name} ({n})" for name, n in sorted(moved.items())))
    total = sum(n for name, n in tally.items() if name.startswith("/"))
    print(f"{len(numbers)} worlds, {total} requests to act, {bad} worlds differ")
    return found, tally


def same(found, tally, **least):
    """Name the tables that differ, or if all rows are the same the fields of the answers. Then look whether enough happened."""
    rows = {re.sub(r'.*\.|"', "", kind) for kind, _ in found if kind.startswith("row ")}
    fields = {kind.split()[-1] for kind, _ in found}
    assert not rows, "other rows in " + ", ".join(sorted(rows))
    assert not fields, "other answers in " + ", ".join(sorted(fields))
    broken = [name for name in tally if re.match(r"(page )?/\S+ 5\d\d\b", name)]
    assert not broken, broken
    happened = Counter(trips=tally["/exploration/start 200"], journeys=tally["/zones/travel 200"])
    for name, n in tally.items():
        if name.startswith("  "):
            happened[name.split()[-1]] += n
    rare = {name: happened[name] for name, n in least.items() if happened[name] < n}
    assert not rare, ("too little happened", rare)


def fights(program):
    """A few heroes whose trips have many fights and caches."""
    # World 14 shows every mistake that faults.py makes in a trip, and world 11 most of them.
    same(*play_all(program, [11, 14], heroes=6, steps=40))


def worlds(program):
    """Everything that a trip can meet."""
    same(*play_all(program, range(1, 4)), trips=40, journeys=20, victory=100, defeat=10, hidden_cache=100, encounter_site=5,
         achievement_unlocked=50)


TESTS = [fights, worlds]


if __name__ == "__main__":
    if sys.argv[2:3] and sys.argv[2].isdigit():
        program, number, first, *rival = sys.argv[1:]
        found, _ = play_all(program, range(int(first), int(first) + int(number)), *rival)
        raise SystemExit(bool(found))
    run_tests(TESTS)
