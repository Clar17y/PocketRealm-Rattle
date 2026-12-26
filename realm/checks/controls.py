"""Require the exact campaign theorem failures in isolated packages."""
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "measure"))
from diagnostics import challenge_logs
from batch import reject_batch
from mutations import BAZEL, package

FAULTS = {
    "accept-old": ("advance", "actual != submitted", "actual < submitted"),
    "reuse": ("advance", "(0, actual + 1)", "(0, actual)"),
    "wrong-eligibility": ("advance", "allowed != 1", "allowed == 1"),
    "early-limit": ("advance", "actual == u32::MAX", "actual >= u32::MAX - 1"),
    "stale-overwrite": ("advance", "(1, actual)", "(1, submitted)"),
}
ALTERNATE = ("advance", "actual != submitted", "submitted != actual")


def goals(name):
    fields = {
        "accept-old": ["status", "revision", "authorized"],
        "reuse": ["revision", "authorized", "consumed"],
        "wrong-eligibility": ["status", "revision", "authorized"],
        "early-limit": ["status", "revision"],
        "stale-overwrite": ["revision", "unchanged"],
    }
    expected = ["returns-clause-" + field for field in fields[name]]
    witnessed = name in ("reuse", "stale-overwrite")
    return expected, expected if witnessed else []


FIELD_FAULTS = {
    "bill-return": ("route", "{ 0 } else { 50 }", "{ 50 } else { 50 }"),
    "extra-turn": ("route", "else { 50 }", "else { 51 }"),
    "old-location": ("route", "(fare, destination, current)", "(fare, current, current)"),
    "lost-return": ("route", "(fare, destination, current)", "(fare, destination, destination)"),
    "charge-decay-twice": ("capacity", "target.saturating_sub(node.decayed)", "target"),
    "no-decay": ("capacity", "node.remaining.saturating_sub(loss)", "node.remaining"),
}
FIELD_ALTERNATE = ("route", "destination == previous", "previous == destination")


def field_goals(name):
    names = {"bill-return": ["price", "free"], "extra-turn": ["price", "outward", "other"],
             "old-location": ["arrival"], "lost-return": ["return_point"]}
    expected = ["returns-clause-" + key for key in names.get(name, ["exact"])]
    return expected, expected


SHOP_FAULTS = {
    "use-oak-for-healing": ("material", "recipe <= HEALTH", "recipe < HEALTH"),
    "stamina-as-refining": ("skill", " || recipe == STAMINA", ""),
    "underpay-potions": ("price", "1 + skill(recipe)", "1"),
    "extra-xp": ("raw_xp", "recipe < 2", "recipe < 3"),
    "one-material": ("batch", "2 * quantity", "quantity"),
    "extra-charge": ("batch", "5 * quantity", "6 * quantity"),
    "one-reward": ("batch", "5 * quantity, xp * quantity", "5 * quantity, xp"),
    "free-drink": ("drink", "count - 1", "count"),
    "heal-less": ("drink", "if missing < 50 { missing } else { 50 }", "if missing < 49 { missing } else { 49 }"),
}
SHOP_ALTERNATE = ("batch", "2 * quantity, 5 * quantity", "quantity + quantity, quantity * 5")


def shop_goals(name):
    keys = {"use-oak-for-healing": "ingredient", "stamina-as-refining": "category",
            "underpay-potions": "sale", "extra-xp": "reward", "one-material": "ingredients",
            "extra-charge": "turns", "one-reward": "reward", "free-drink": "used",
            "heal-less": "clipped"}
    expected = ["returns-clause-" + keys[name]]
    return expected, [] if name in ("use-oak-for-healing", "one-reward") else expected


COMBAT_FAULTS = {
    "magic-armor": ("resistance", "{ armour } else { 0 }", "{ armour } else { armour }"),
    "elite-hp": ("promote", "promoted(foe.hp, 160, 1)", "promoted(foe.hp, 150, 1)"),
    "elite-xp": ("promote", "promoted(foe.xp, 140, 1)", "promoted(foe.xp, 130, 1)"),
    "wrong-stream": ("next", "1_013_904_223", "1_013_904_224"),
    "weaker-light": ("light", "fp(6)", "fp(5)"),
    "unguarded": ("guarded", "fp(35)", "fp(0)"),
    "skip-regeneration": ("ready", "turn == 1", "turn <= 2"),
    "early-defend": ("debit", "pool < fp(10)", "pool <= fp(10)"),
    "posthumous-hit": ("exchange", "one >= target", "one > target"),
}
COMBAT_ALTERNATE = ("exchange", "one >= target", "target <= one")


def combat_goals(name):
    names = {"magic-armor": ["magical"], "elite-hp": ["hp"], "elite-xp": ["xp"],
             "wrong-stream": ["step"], "early-defend": ["action", "stamina"],
             "posthumous-hit": ["lethal_player", "lethal_mob"]}
    expected = ["returns-clause-" + key for key in names.get(name, ["exact"])]
    return expected, expected if name in ("wrong-stream", "magic-armor") else []


LOOT_FAULTS = {
    "forget-injury": ("saved", "hp >= maximum", "hp >= maximum || hp == 1"),
    "record-healthy": ("saved", "hp >= maximum", "hp > maximum"),
    "half-chance": ("won", "fp(100)", "fp(200)"),
    "exclusive-quantity": ("quantity", "high - low + 1", "high - low"),
}
LOOT_ALTERNATE = ("saved", "hp >= maximum", "maximum <= hp")


def loot_goals(name):
    names = {"forget-injury": "injured", "record-healthy": "full"}
    expected = ["returns-clause-" + names.get(name, "exact")]
    return expected, expected if name in names else []


GEAR_FAULTS = {
    "weak-gloves": ("stats", "2 * gloves + 10", "gloves + 10"),
    "belt-health": ("stats", "3 * belt + 2", "2 * belt + 2"),
    "mace-early": ("eligible", "7 < melee", "7 <= melee"),
    "cheap-broken-mace": ("repair_cost", "{ 113 }", "{ 112 }"),
    "indestructible": ("repaired", "maximum.saturating_sub(decay(6 - rarity, word))", "maximum"),
    "light-wear": ("loss", "units(3)", "units(2)"),
    "late-warning": ("warning", "units(remaining) <= threshold", "units(remaining) < threshold"),
    "half-price-tie": ("sale", "if ratio <", "if ratio <="),
    "rare-price": ("mace", "else if rarity < 4 { 80 }", "else if rarity < 4 { 79 }"),
}
GEAR_ALTERNATE = ("eligible", "7 < melee", "melee >= 8")


def gear_goals(name):
    checks = {"weak-gloves": ["attack"], "belt-health": ["health"],
              "indestructible": ["smaller", "valid", "bound"]}
    goals = ["returns-clause-" + key for key in checks.get(name, ["exact"])]
    if name == "indestructible":
        return goals, ["returns-clause-smaller", "returns-clause-bound"]
    witnesses = {"weak-gloves", "belt-health", "mace-early"}
    return goals, goals if name in witnesses else []


PACK_FAULTS = {
    "pass-over-limit": ("admission", "return c.blocked;", "return 0;"),
    "reuse-expired": ("active", "now - created < 600_000", "now - created <= 600_000"),
    "early-expiry": ("active", "now - created < 600_000", "now - created < 599_999"),
    "lose-debit": ("moved", "source - quantity", "source"),
    "lose-credit": ("moved", "destination + quantity)", "destination)"),
    "double-charge-slot": ("grant", "(true, free)", "(true, free.saturating_sub(1))"),
    "grant-full": ("grant", "(false, 0)", "(true, 0)"),
    "free-new-stack": ("grant", "(true, free - 1)", "(true, free)"),
}
PACK_ALTERNATE = ("active", "now >= created", "created <= now")


def pack_goals(name):
    if name == "pass-over-limit":
        return ["returns-then-action-eq0-clause-exact"], ["returns-then-action-eq0-clause-exact"]
    clauses = {"lose-debit":["debit", "conserved"], "lose-credit":["credit", "conserved"],
               "double-charge-slot":["merge"], "grant-full":["pending"], "free-new-stack":["spend"]}
    goals = ["returns-clause-" + key for key in clauses.get(name, ["window"])]
    return goals, [] if name in ("grant-full", "free-new-stack") else goals


def check_hunts():
    verify("realm/wilds", "wilds", COMBAT_FAULTS, COMBAT_ALTERNATE, combat_goals)
    verify("realm/spoils", "spoils", LOOT_FAULTS, LOOT_ALTERNATE, loot_goals)


JOURNEY_CONTROLS = {
    "trail": (("advance", "tier == unlocked(progress)", "unlocked(progress) == tier"), {
        "early-tier": ("unlocked", "progress < 7_500", "progress < 7_499", "exact"),
        "paused-tier-credit": ("advance", "tier == unlocked(progress)", "tier <= unlocked(progress)", "exact"),
        "missed-refund": ("refund", "after_payment + ((offered - spent) as u64)", "after_payment", "balance"),
        "early-exit": ("finish_exits", "after >= FULL", "after >= FULL - 1", "exact"),
        "premature-exit-roll": ("exit", "progress < 12_000", "progress < 11_999", "early"),
    }),
    "dens": (("half", "word < 2_147_483_648", "word <= 2_147_483_647"), {
        "boars-too-soon": ("pick_family", "tier == 1", "tier == 0", "gated"),
        "upper-as-lower": ("half", "word < 2_147_483_648", "word <= 2_147_483_648", "upper"),
        "no-fallback": ("member", "else { 8 }", "else { 9 }", "fallback"),
        "repeat-cache": ("cache_family", "(pick_family(4, word), word)", "(pick_family(4, word), seed)", "one_draw"),
    }),
    "finds": (("recipe", "family == 2", "2 == family"), {
        "wrong-family": ("recipe", "family + 1", "1", "singleton"),
        "wrong-boar": ("recipe", "3 + index(1, word)", "3", "boars"),
        "half-soulbound": ("soulbound", "cast(100u32)", "cast(200u32)", "exact"),
        "no-legendary": ("rarity", "else { 5 }", "else { 4 }", "legendary"),
    }),
}


def check_journeys():
    for crate, (alternate, changes) in JOURNEY_CONTROLS.items():
        faults = {name: change[:3] for name, change in changes.items()}

        def expected(name):
            goals = ["returns-clause-" + changes[name][3]]
            if name in ("upper-as-lower", "no-legendary"):
                goals.append("returns-clause-exact")
            return goals, [] if name in ("early-tier", "boars-too-soon", "no-fallback",
                                          "wrong-boar", "half-soulbound", "no-legendary") else goals

        verify("realm/" + crate, crate, faults, alternate, expected)


SITE_CONTROLS = {
    "chamber": ("rooms", ("rotation", "role == 0", "0 == role"), {
        "ignore-venom-name": ("rotation", " || prefix == 8", "", "venom"),
        "skip-root": ("defend", "rooted != 0 || ", "", "exact"),
        "overcharge-attack": ("recover", "pool - fp(10)", "pool - fp(11)", "exact"),
        "kill-after-venom": ("tick", "hp.saturating_sub(venom)", "hp", "exact"),
        "xp-on-loss": ("outcome", "(0, 0)", "(0, total)", "xp defeat"),
    }),
    "sitegate": ("sitegate", ("charge", "n * 50", "50 * n"), {
        "miss-last-ten": ("world_due", ").min(20)", ").min(10)", "exact"),
        "ignore-clear": ("credit", "previous + cleared", "previous", "victory"),
        "count-defeat": ("credit", "previous + cleared", "previous + 1", "defeat"),
        "age-twice": ("age_due", ".saturating_sub(accounted)", "", "exact"),
        "early-weathering": ("age_due", "14_400_000", "14_399_999", "exact"),
        "undercharge-room": ("charge", "n * 50", "n * 49", "exact payable"),
        "decay-dead": ("expired", "dead || gone", "gone", "skip"),
    }),
    "coffer": ("coffer", ("ends", "rooms == 1", "1 == rooms"), {
        "forget-elite-bonus": ("ends", "signature + reported", "signature + base", "uncommon bonus"),
        "short-silk": ("quantity", "inclusive(4, 8, word)", "inclusive(4, 7, word)", "exact"),
        "miss-boar-tie": ("choice", "word >= 2_147_483_648", "word > 2_147_483_648", "exact"),
        "reuse-pick": ("material", "let word = next(selected)", "let word = selected", "draws"),
    }),
}


def check_rooms():
    for target, (source, alternate, changes) in SITE_CONTROLS.items():
        edits = {name: change[:3] for name, change in changes.items()}

        def expected(name):
            keys = ["returns-clause-" + goal for goal in changes[name][3].split()]
            without_example = {"ignore-venom-name", "skip-root", "overcharge-attack",
                               "short-silk", "miss-boar-tie", "reuse-pick"}
            return keys, [] if name in without_example else keys

        verify("realm/" + source, target, edits, alternate, expected)


WORLD_CONTROLS = {
    "rewards": (("status", "points == 0", "0 == points"), {
        "zero-payout": ("status", "points == 0 { 1 }", "points == 0 { 0 }", "exact positive credited"),
        "refuse-last-point": ("status", "points as u64 > 56", "points as u64 >= 56", "exact"),
        "pay-past-limit": ("status", "points as u64 > 56", "points as u64 > 57", "exact credited"),
        "allow-inflation": ("status", "> 104 + earned as u64", "> 105 + earned as u64", "exact credited"),
        "skip-credit": ("add", "balance + points", "balance", "unspent difference"),
        "lose-entitlement": ("add", "earned + points", "earned", "paid bound difference"),
        "double-level": ("entitled", "4 + level + earned", "5 + level + earned", "exact maximum base"),
        "ignore-awards": ("entitled", "4 + level + earned", "4 + level", "exact"),
        "reject-level-cap": ("entitled", "level > 100", "level >= 100", "exact"),
        "permit-zero-level": ("entitled", "level == 0 || ", "", "invalid"),
    }),
    "badges": (("fresh", "value >= threshold as u64", "threshold as u64 <= value"), {
        "hide-progress": ("clamp", "{ threshold }", "{ 0 }", "exact reached"),
        "late-achievement": ("fresh", "value >= threshold as u64", "value > threshold as u64", "exact eligible"),
        "repeat-unlock": ("fresh", "at == 0 && ", "", "exact eligible once"),
        "all-events": ("fresh", "subscribed && ", "", "exact eligible"),
        "prioritize-collected": ("priority", "reward && !claimed", "reward && claimed", "exact pending"),
        "skip-first-pending": ("prefer", "next < best", "next <= best", "exact first_pending first_missing"),
        "keep-first-completed": ("prefer", "best == 2 || ", "", "exact last_settled"),
        "locked-title": ("title_status", "else if at == 0 { 2 }", "else if at == 0 { 0 }", "exact earned"),
        "cannot-clear": ("title_status", "id == NONE { 0 }", "id == NONE { 1 }", "exact clear"),
        "claim-locked": ("claim_status", "at == 0 { 1 }", "at == 0 { 0 }", "exact eligible locked"),
        "claim-again": ("claim_status", "claimed { 2 }", "claimed { 0 }", "exact eligible repeat"),
        "wrong-title": ("prestige_id", "16 { 153 }", "16 { 154 }", "master hoarder"),
        "unearned-discovery": ("local", "metric < 15", "metric <= 15", "exact before_bosses"),
        "lose-boss-wins": ("local", "metric >= 17", "metric > 17", "exact"),
        "lose-arena-streaks": ("local", "metric >= 17", "metric >= 17 && metric != 19", "exact"),
        "lose-guild-contracts": ("local", "metric >= 17", "metric >= 17 && metric != 20", "exact"),
        "accept-salvage": ("local", "metric >= 17", "metric >= 16", "exact before_bosses"),
        "lose-exchange-goals": ("local", "metric >= 17", "metric >= 17 && metric != 27", "exact"),
        "lose-graduate": ("local", "metric < 29", "metric < 28", "exact"),
        "accept-crown-goals": ("local", "metric < 29", "metric <= 29", "exact after_guide"),
        "omit-last-family": ("local", "metric < 55", "metric < 54", "exact"),
    }),
    "mail": (("clock", "updated <= now", "now >= updated"), {
        "accept-foreign-id": ("member", "id <= players", "id <= players.saturating_add(1)", "exact"),
        "send-to-self": ("admission", "actor == target { return 1; }", "actor == target { return 2; }", "returns-then-actor-target-clause-exact returns-then-actor-target-clause-self_mail"),
        "accept-nonfriend": ("admission", "!friends { return 3; }", "!friends { return 0; }", "returns-then-not-friends-clause-exact returns-then-not-friends-clause-eligible"),
        "send-through-block": ("admission", "blocked { return 4; }", "blocked { return 0; }", "returns-then-blocked-clause-exact returns-then-blocked-clause-eligible"),
        "reject-last-gold": ("admission", "gold < PRICE", "gold <= PRICE", "exact"),
        "post-for-free": ("debit", "gold - PRICE", "gold", "exact charged"),
        "reuse-mail-revision": ("advance", "revision + 1", "revision", "exact exhausted fresh"),
        "ignore-mail-rollback": ("clock", "updated <= now && ", "", "range"),
        "read-someone-elses": ("visible", "actor == recipient && inbox", "inbox", "exact participant"),
        "show-deleted-copy": ("visible", "{ sent }", "{ true }", "exact outbound"),
        "mark-sender-read": ("mark", "actor == recipient && ", "", "exact first_read"),
        "read-every-time": ("mark", " && !read", "", "exact first_read"),
        "delete-both-copies": ("after_delete", "present && actor != owner", "false", "exact preserved"),
        "prune-sent-early": ("keep", "newer < 50", "newer < 49", "exact outgoing"),
        "retain-101": ("keep", "newer < 100", "newer <= 100", "exact incoming"),
        "letter-page-21": ("page_number", "rank / 20", "rank / 21", "exact window"),
    }),
    "friends": (("capacity", "mine >= 50", "50 <= mine"), {
        "allow-zero-account": ("enrolled", "id > 0", "id != 1", "exact"),
        "exclude-final-account": ("enrolled", "id <= players", "id < players", "exact"),
        "wrong-self-block": ("address", "if blocking { 9 }", "if blocking { 1 }", "returns-then-actor-target-clause-exact"),
        "admit-friend-fifty-one": ("capacity", "mine >= 50", "mine > 50", "exact room first"),
        "skip-recipient-cap": ("capacity", "other >= 50", "other > 50", "exact room"),
        "skip-pending-cap": ("admission", "outgoing >= 20", "outgoing > 20", "exact free"),
        "wrong-block-priority": ("admission", "BLOCKED { return 3", "BLOCKED { return 5", "returns-then-kind-eq3-clause-exact returns-then-kind-eq3-clause-blocked"),
        "accept-own-request": ("authority", "PENDING && receiver", "PENDING && sender", "returns-then-op-eq2-clause-exact returns-then-op-eq2-clause-accept"),
        "cancel-other-request": ("authority", "PENDING && (sender || receiver)", "PENDING", "returns-then-op-eq3-clause-exact"),
        "unfriend-pending": ("authority", "ACCEPTED && (sender || receiver)", "PENDING && (sender || receiver)", "returns-then-op-eq4-clause-exact"),
        "unblock-by-target": ("authority", "BLOCKED && sender", "BLOCKED && receiver", "exact unblock"),
        "reverse-block": ("block_effect", "if forward { 1 }", "if !forward { 1 }", "preserve reuse"),
        "allow-opposite-request": ("vacant", "|| !reverse", "|| reverse", "mutual"),
        "wrong-recipient": ("accepted", "to: row.to", "to: row.from", "identity"),
        "reset-request-date": ("accepted", "created: row.created", "created: now", "times"),
        "change-request-id": ("fresh", "id: next", "id: actor", "identity"),
        "auto-approve": ("fresh", "else { PENDING }", "else { ACCEPTED }", "request"),
    }),
    "gifts": (("active", "issued_at <= at", "at >= issued_at"), {
        "reward-every-tier": ("kind", "offset % 3 == 0", "offset % 3 != 1", "exact inverse"),
        "omit-last-family": ("kind", "id > 108", "id >= 108", "returns-then-id-ge108-clause-exact"),
        "award-wrong-stride": ("award", "3 * (kind - 144)", "2 * (kind - 144)", "exact inverse"),
        "wrong-legendary-suffix": ("item", "5 * kind", "4 * kind", "exact bounds suffix"),
        "retire-early": ("issue", "serial > 3_000_000", "serial >= 3_000_000", "returns-then-serial-ge3000000-clause-delivery"),
        "grant-before-unlock": ("issue", "!unlocked || claimed", "claimed", "delivery"),
        "repeat-gift": ("issue", "!unlocked || claimed", "!unlocked", "delivery"),
        "wrong-family": ("issue", " || award(kind) != id", "", "delivery"),
        "late-delivery": ("active", "issued_at <= at", "issued_at < at", "exact"),
        "undated-delivery": ("active", "issued_at != 0 && ", "", "exact"),
    }),
    "raids": (("launch", "treasury < cost(tier) as u64", "cost(tier) as u64 > treasury"), {
        "launch-as-member": ("launch", "    if !officer { return 3; }\n", "",
                             "returns-then-active-clause-order returns-then-now-until-clause-order returns-then-saturating_sub-last-clause-order "
                             "returns-then-treasury-cost-clause-order order"),
        "launch-during-pause": ("launch", "now.saturating_sub(PAUSE) < last", "now.saturating_sub(PAUSE) <= last",
                                "returns-then-saturating_sub-last-clause-order"),
        "launch-on-credit": ("launch", "treasury < cost(tier) as u64", "treasury == 0", "order paid"),
        "ignore-level": ("signup", "level < least_level(tier)", "level < 10",
                         "returns-then-signed-clause-order returns-then-recovering-clause-order order"),
        "sign-up-twice": ("signup", "    if signed { return 13; }\n", "", "returns-then-recovering-clause-order order"),
        "refuse-exact-turns": ("signup", "turns < TURNS as u64", "turns <= TURNS as u64", "order"),
        "start-only-in-fives": ("start", "count == 0", "count < 5", "order"),
        "instant-mid-room": ("command", "what == 1 && round != 0", "what == 1 && round > 1", "returns-then-status-eq2-clause-order"),
        "keep-recruiting": ("command", "what == 2 && status == RECRUITING", "what == 3 && status == RECRUITING", "order"),
        "target-the-fallen": ("target", "none || living", "none || !living", "order"),
        "heal-the-fallen": ("patient", "{ 0 } else { 26 }", "{ 0 } else { 0 }", "order"),
        "lock-recruits": ("engaged", "status == RUNNING", "status <= RUNNING", "exact"),
        "wait-past-deadline": ("due", "at <= now", "at < now", "exact"),
        "hurry-mini-boss": ("interval", "kind == 2 || kind == 4", "kind == 4", "exact"),
        "start-with-four": ("window", "count < 5", "count < 4", "exact"),
        "pay-at-a-stopped-clock": ("cleared", "next: now + 300_000", "next: now", "exact once"),
        "fourth-attempt": ("wiped", "wipes + 1 < 3", "wipes + 1 < 4", "exact"),
        "rest-without-gain": ("rest", "portion(cap, percent) as u64", "0u64", "exact"),
        "double-second-tier": ("tokens", "tier == 2 { 2 }", "tier == 2 { 3 }", "exact"),
        "forget-first-room": ("completion", "tokens(*kind, tier) + completion(rest, tier)", "completion(rest, tier)", "exact"),
        "instant-half": ("bonus", "tokens / 4", "tokens / 2", "exact"),
        "cheap-chest": ("price", "{ 120 }", "{ 100 }", "exact"),
        "shop-anywhere": ("purchase", "    if !town { return 29; }\n", "", "returns-then-used-capacity-clause-order order"),
        "overfill-pack": ("purchase", "used >= capacity", "used > capacity", "order"),
        "lose-last-theme": ("theme", "index(3,", "index(2,", "exact"),
        "repeat-draws": ("fill", "fill(word, rest)", "fill(seed, rest)", "exact last"),
        "always-first-tier": ("generate", "rooms::generate(tier - 1,", "rooms::generate(0,", "exact"),
    }),
    "standings": (("ahead", "a.1 > b.1", "b.1 < a.1"), {
        "ignore-skill-level": ("total", "(*level as u64) + total(rest)", "total(rest)", "exact"),
        "rank-xp-as-level": ("score", "return xp as u64", "return level as u64", "returns-then-metric-eq1-clause-experience"),
        "zero-skill-boards": ("score", "return skill_score(metric, skills)", "return 0",
                              "returns-then-metric-le16-clause-all returns-then-metric-le16-clause-individual"),
        "count-every-kill-twice": ("score", "{ kills }", "{ kills.saturating_add(kills) }", "bestiary"),
        "exclude-roster-64": ("roster", "players <= 64", "players < 64", "exact"),
        "unlisted-viewer": ("roster", "actor > 0 && ", "", "exact"),
        "admit-missing-id": ("admissible", "row.id > 0 && ", "", "member"),
        "show-hidden-score": ("visible", " && !row.blocked", "", "exact private_row"),
        "rank-no-bestiary": ("visible", "row.recorded && ", "", "exact private_row"),
        "include-strangers": ("visible", "|| row.friend)", "|| !row.friend)", "exact narrow"),
        "reverse-member-tie": ("ahead", "a.0 > b.0", "a.0 < b.0", "exact ties"),
        "rank-lowest-first": ("ahead", "a.1 > b.1", "a.1 < b.1", "exact"),
        "shared-first": ("position", "place + 1", "place", "exact"),
        "hide-twenty-fifth": ("window", "return (0, 25)", "return (0, 24)", "returns-then-mine-le13-clause-width"),
        "shift-window-back": ("window", "mine - 13", "mine - 14", "start"),
        "off-by-one-viewer": ("window", "mine <= 13", "mine <= 14", "returns-then-mine-le14-clause-start"),
    }),
    "digest": (("pbkdf2", "while more > 0", "while 0 < more"), {
        "wrong-rotation": ("big_sigma0", "rotr(x, 13)", "rotr(x, 12)", "exact"),
        "rotate-for-shift": ("small_sigma0", "(x >> 3)", "rotr(x, 3)", "exact"),
        "wrong-choice": ("round", "(!e & g)", "(e & g)", "exact"),
        "forget-oldest-word": ("next", ".wrapping_add(w16)", "", "exact"),
        "repeat-schedule-word": ("slide", "next(w[15], w[10], w[2], w[1])", "next(w[14], w[10], w[2], w[1])", "exact"),
        "wrong-round-constant": ("compress", "0x428a2f98", "0x428a2f99", "exact"),
        "forget-earlier-blocks": ("compress", "add(state, v)", "v", "exact"),
        "low-byte-first": ("bytes", "a.to_be_bytes()", "a.to_le_bytes()", "exact"),
        "skip-outer-hash": ("mac", "resume_digest(key.outer, resume(key.inner, 64, message))",
                            "resume(key.inner, 64, message)", "exact"),
        "sum-for-xor": ("mix", "a ^ i", "a.wrapping_add(i)", "exact"),
    }),
    "accounts": (("asks", "rarity >= threshold", "threshold <= rarity"), {
        "nine-units": ("judge", "length < 10", "length < 9", "exact accepted"),
        "refuse-one-hundred": ("judge", "length > 100", "length >= 100", "exact accepted"),
        "skip-common-list": ("judge", "{ COMMON }", "{ 0 }", "exact accepted"),
        "astral-counts-once": ("weight", "else { 2 }", "else { 1 }", "exact"),
        "every-try-restarts": ("attempt", "if before > 0 { window.since } else { now }", "now", "start"),
        "forget-earlier-tries": ("attempt", "before.saturating_add(1)", "1", "count"),
        "one-try-less": ("admit", "next.count <= limit.most", "next.count < limit.most", "verdict"),
        "window-too-long": ("recent", "< span", "<= span", "exact over"),
        "lock-at-six": ("locked", ">= 5", ">= 6", "exact"),
        "right-guess-opens-lock": ("entry", "else if locked { LOCKED }", "else if locked && !matching { LOCKED }", "exact opened"),
        "free-wrong-password": ("entry", "{ COUNTED }", "{ REFUSED }", "exact"),
        "one-byte-is-enough": ("same", "rest & (", "rest | (", "exact"),
        "reuse-code": ("redeem", "ticket.unused && !accepted", "ticket.unused", "spent"),
        "wrong-try-spends-code": ("redeem", "ticket.unused && !accepted", "false", "kept"),
        "late-code": ("redeem", "<= 3_600_000", "<= 3_600_001", "exact"),
        "ignore-idle-time": ("active", "now - used < 86_400_000 && ", "", "exact"),
        "session-without-end": ("active", " && now - issued < 2_592_000_000", "", "exact"),
        "any-step": ("within", " && value % step == 0", "", "exact"),
        "explore-past-limit": ("allowed", "100, 2500, 10", "100, 2510, 10", "exact"),
        "wrong-forge-default": ("initial", "10 => 3", "10 => 2", "exact"),
        "off-still-asks": ("asks", "threshold > 0 && ", "", "exact"),
        "quarter-is-hurt": ("hurt", "< maximum", "<= maximum", "exact"),
        "rest-rounds-down": ("needed", "turns.ceil()", "turns.floor()", "exact"),
        "rest-past-the-bank": ("offer", ".min(available)", "", "exact affordable"),
        "share-of-mana": ("quick_rest", "needed(mana.missing, 100,", "needed(mana.missing, percent,", "exact"),
    }),
    "casino": (("waits", "held != number", "number != held"), {
        "refuse-last-turn": ("price", "turns < amount as u64", "turns <= amount as u64", "exact"),
        "pass-gold-limit": ("price", "> LIMIT as u64", "> LIMIT as u64 + 1", "exact fits"),
        "keep-bought-gold": ("exchange", "gold + amount", "gold", "bought"),
        "forget-bought-peak": ("exchange", "peak: peak.max(gold)", "peak", "highest"),
        "bet-while-spinning": ("phase", "elapsed < 50_000", "elapsed <= 50_000", "exact"),
        "stake-above-limit": ("reason", "1001", "1000", "exact accepted"),
        "reuse-round-number": ("opens", " && number < u32::MAX", "", "exact numbered"),
        "skip-result-display": ("opens", "65_000", "60_000", "exact"),
        "bet-before-payment": ("waits", "60_000", "65_000", "exact"),
        "free-bet": ("admit", "gold: gate.balance", "gold", "debit"),
        "thirteenth-bet": ("admit", "if held == 0 { 0 } else { count }", "0", "reason"),
        "keep-old-clock": ("admit", "if fresh { 0 } else { elapsed }", "elapsed", "returns-then-reason-ne0-clause-reason"),
        "join-finished-round": ("admit", "if fresh { number + 1 } else { number }", "number", "next"),
        "early-result": ("reveal", "60_000", "50_000", "silent"),
        "skip-one-payment": ("winnings", "pays(*first, n) + winnings(rest, n)", "winnings(rest, n)", "exact"),
        "early-payment": ("settle", "60_000", "50_000",
                          "returns-then-gold-clause-silent returns-then-gold-clause-state silent state"),
        "ignore-twelfth-bet": ("settle", "min(BETS)", "min(BETS - 1)", "returns-then-gold-clause-payout payout"),
        "cut-payment": ("settle", "payout, gold, peak };\n    }\n", "payout, gold: LIMIT, peak };\n    }\n", "returns-then-gold-clause-waiting"),
        "lose-payment": ("settle", "gold + payout;", "gold;", "paid"),
        "peak-after-loss": ("settle", "if payout == 0 { peak } else { peak.max(gold) }", "peak.max(gold)", "unchanged"),
        "keep-201-numbers": ("remember", "RESULTS - 1", "RESULTS", "loop-r-init"),
        "oldest-bet-first": ("newest", "            newest(round, n, rest, out);\n            out.push((round, n, first.0, first.1));", "            out.push((round, n, first.0, first.1));\n            newest(round, n, rest, out);", "exact"),
        "keep-62-bets": ("archive", "PAST - mine.len()", "PAST", "loop-p-init"),
        "accept-short-history": ("history", "results.len() == ", "results.len() <= ", "exact"),
        "accept-foreign-word": ("agrees", " && word == current", "", "returns-then-held-number-2-clause-exact"),
        "check-wrong-round": ("agrees", "back - 1", "back", "exact"),
        "larger-number-first": ("before", "a.0 < b.0", "a.0 > b.0", "exact ties"),
        "list-zero": ("ahead", "m != 0 && ", "", "exact"),
        "half-bar": ("bar", "925", "462", "exact"),
        "reopen-seen-round": ("reached", "elapsed.max(last.min(seen))", "elapsed", "exact kept"),
        "reopen-paid-round": ("reached", "if paid { 60_000 } else { 0 }", "0", "exact stopped"),
        "next-round-too-soon": ("reached", "64_999", "65_000", "exact later"),
        "goal-after-loss": ("checks", "payout != 0 && ", "", "exact lost"),
        "gold-goal-after-bet": ("checks", "metric == 25 || metric == 26", "metric == 24 || metric == 25 || metric == 26", "exact bet"),
        "forget-exchanged-turns": ("checks", "metric == 24 || metric == 27", "metric == 24", "exact exchange"),
        "rank-open-bets": ("standing", "wagered.saturating_sub(staked)", "wagered", "exact"),
        "rank-without-result": ("standing", "placed <= playing", "placed < playing", "unranked"),
        "win-for-loss": ("signed", "(true, EVEN - score)", "(false, EVEN - score)", "loss"),
    }),
    "vex": (("suits", "kind == WAYFARER", "WAYFARER == kind"), {
        "overcharge-fangstone": ("gold", "4 => 1500", "4 => 3500", "price"),
        "discount-upgrade": ("trophies", "1 => 6", "1 => 5", "count"),
        "wrong-trophy": ("trophy", "offer % 2", "offer % 3", "alternate"),
        "temper-tier-three-twice": ("suits", "tier >= 4", "tier >= 3", "rule"),
        "temper-backpack": ("suits", "2 => durability > 0 && ", "2 => ", "rule durable"),
        "fangstone-on-robes": ("suits", "kind <= 34", "kind <= 36", "rule"),
        "temper-again": ("taken", "2 | 3 => tempered", "2 | 3 => false", "rule"),
        "replace-spent-stone": ("taken", "stone > 0", "stone == 1", "rule"),
        "offer-done-piece": ("blocked", "else if fresh == 0 { 4 }", "else if fresh == 0 { 0 }", "order open"),
        "refuse-exact-gold": ("blocked", "purse < gold(offer)", "purse <= gold(offer)", "order"),
        "use-stashed-piece": ("target", "choice == STOWED { 5 }", "choice == STOWED { 0 }", "order usable"),
        "accept-any-piece": ("target", "!suitable { 6 }", "!suitable { 0 }", "order usable"),
        "ignore-full-backpack": ("refusal", "offer == 0 && free == 0", "offer == 1 && free == 0",
                                 "returns-then-free-eq0-clause-order order room"),
        "trophies-on-credit": ("refusal", "held < trophies(offer)", "held < trophies(offer) - 1", "order payable"),
        "free-trade": ("debit", "purse - price", "purse", "exact"),
        "keep-the-gold": ("buy", "Ok((debit(purse, gold(offer)), left))", "Ok((purse, left))", "price"),
        "keep-the-trophies": ("buy", "Ok((debit(purse, gold(offer)), left))",
                              "Ok((debit(purse, gold(offer)), stock))", "goods"),
        "weaker-temper": ("reinforced", "fp(1) / fp(5)", "fp(1) / fp(6)", "exact"),
        "temper-lowers": ("tempered", "maximum.max(reinforced(durability))", "reinforced(durability)", "exact kept"),
        "sell-upgraded-shield": ("soulbound", " || kind == SPIRITBOUND", "", "shields"),
        "demand-upgrade-level": ("worn_as", "{ WAYFARER }", "{ kind }", "upgraded"),
        "stronger-spiritstone": ("stone", "health: 4 }", "health: 5 }", "stats bound"),
        "mark-next-template": ("set", "kind <= 36", "kind <= 37", "untouched"),
        "stone-hides-template": ("split", "(code - MARK, true)", "(code, true)", "code template"),
        "keep-rerolled-stone": ("reworked", "{ 2 }", "{ 1 }", "rule"),
        "free-stone-slot": ("reworked", "{ 2 }", "{ 0 }", "rule counted"),
        "undercount-gold": ("prices", "2500 * b", "2400 * b", "gold"),
        "undercount-fangs": ("fangs", "2 * c", "1 * c", "exact"),
        "undercount-essences": ("essences", "6 * b", "5 * b", "exact"),
        "five-trophies-each": ("earned", "4 * wins", "5 * wins", "rule"),
        "early-boss-stats": ("page", "stats: wins >= 3", "stats: wins >= 2", "stats"),
        "late-rotation": ("page", "rotation: wins >= 5", "rotation: wins > 5", "rotation"),
        "show-next-round": ("shown", "round <= survived", "round <= survived.saturating_add(1)", "rule"),
    }),
    "encounters": (("renew", "turns >= 200", "200 <= turns"), {
        "first-round-too-soon": ("deadline", "now + 900_000", "now + 300_000", "exact"),
        "shorter-gap": ("deadline", "now + 300_000", "now + 299_999", "exact"),
        "late-boss-round": ("due", "now >= at", "now > at", "exact"),
        "advance-finished-fight": ("due", "active && ", "", "exact"),
        "second-boss": ("scheduled", "!occupied && ", "", "exact"),
        "late-spawn-attempt": ("scheduled", "attempt_age >= 43_200_000", "attempt_age > 43_200_000", "exact"),
        "early-spawn": ("scheduled", "start_age > 43_200_000", "start_age >= 43_200_000", "exact"),
        "join-from-anywhere": ("registration", "    if !same_zone { return 2; }\n", "", "returns-then-recovering-clause-exact returns-then-ended-clause-exact returns-then-existing-clause-exact exact"),
        "join-while-recovering": ("registration", "    if recovering { return 3; }\n", "", "returns-then-ended-clause-exact returns-then-existing-clause-exact exact"),
        "join-finished-fight": ("registration", "    if ended { return 4; }\n", "", "returns-then-existing-clause-exact exact"),
        "charge-preference-change": ("registration", "existing { return 1; }", "existing { return 0; }", "returns-then-existing-clause-exact returns-then-existing-clause-payable"),
        "refuse-last-turns": ("registration", "turns < 200", "turns <= 200", "exact"),
        "free-signup": ("remaining", "turns.saturating_sub(200)", "turns", "exact charged"),
        "renew-the-fallen": ("renew", "alive && ", "", "exact"),
        "renew-without-consent": ("renew", "opted && ", "", "exact"),
        "renew-on-credit": ("renew", "turns >= 200", "turns >= 199", "exact payable"),
        "win-over-wipe": ("outcome", "    if wiped { return 2; }\n    if defeated { 3 } else { 1 }", "    if defeated { return 3; }\n    if wiped { 2 } else { 1 }", "returns-then-defeated-clause-exact"),
        "advance-empty-fight": ("outcome", "count == 0 { return 0; }", "count == 0 { return 1; }", "returns-then-count-eq0-clause-exact"),
        "weak-first-boss": ("health", "150 * count", "149 * count", "returns-then-tier-lt2-clause-exact returns-then-tier-lt2-clause-bound"),
        "cut-boss-health": ("rescaled", ".round()", "", "exact"),
        "multiply-boss-health-first": ("rescaled", "fp(scaled) * (fp(hp) / fp(cap))", "(fp(scaled) * fp(hp)) / fp(cap)", "exact"),
        "single-trophy": ("trophies", "2 + draw", "1 + draw", "exact"),
        "trophy-without-win": ("trophies", "won && ", "", "exact"),
    }),
    "siteplay": (("locked", "fighting && site == here", "site == here && fighting"), {
        "fight-without-health": ("gate", "health == 0 { 3 }", "health == 1 { 3 }", "exact"),
        "zone-before-load": ("gate", "else if heavy { 2 } else if health == 0 { 3 }\n        else if !here { 4 }", "else if !here { 4 } else if heavy { 2 } else if health == 0 { 3 }", "exact"),
        "forget-knockout": ("verdict", "if by_hand && health == 0 { 3 } else { 1 }", "1", "returns-then-living-eq0-clause-manual"),
        "play-while-recovering": ("onward", "recovering { 2 }", "recovering { 0 }", "exact"),
        "round-too-many": ("verdict", "rounds >= limit", "rounds > limit", "manual automatic"),
        "charge-one-enemy": ("price", "50 * living", "50 * living.min(1)", "exact"),
        "lose-fight-on-time": ("expired", "> KEEP", ">= KEEP", "exact"),
        "lock-everywhere": ("locked", " && site == here", "", "exact"),
        "keep-manual-kills": ("kept", "outcome == 2 && by_hand", "outcome == 9 && by_hand", "exact"),
        "bonus-by-hand": ("bonus", "cleared.saturating_sub(by_hand)", "cleared", "exact"),
        "pay-decayed": ("earned", "*flag == 0", "*flag == 7", "exact"),
        "share-the-stream": ("reserve", "1_338_245_121", "1_338_245_120", "exact"),
        "skip-first-slot": ("turn", "round.saturating_sub(1)", "round", "exact"),
        "bonus-under-floor": ("aim", "effective(accuracy, gained, lost).saturating_add(bonus)", "effective(accuracy, gained.saturating_add(bonus), lost)", "exact"),
        "strike-the-fallen": ("target", "if health[chosen - 1] > 0 { chosen } else { weakest }", "chosen", "exact"),
        "reuse-room-word": ("lands", "(draw(word) < chance, word)", "(draw(seed) < chance, word)", "exact"),
        "wrong-room-curve": ("lands", "chance(1,", "chance(2,", "exact"),
        "poison-the-fallen": ("settles", "health != 0 && ", "", "exact"),
        "late-finisher": ("phase", "0 => 3, 2 => 2", "1 => 3, 2 => 2", "exact"),
        "announce-this-round": ("announced", "round + 1", "round", "exact"),
        "pinned-enemy-acts": ("stance", "else if pinned { 1 }", "else if pinned { 3 }", "exact"),
        "ward-stops-blows": ("blocked", "action == 5", "action == 4", "exact"),
        "highest-under-lowest": ("range", "bottom.max(high)", "high", "exact"),
        "useless-room-defend": ("hurt", "if guard { wilds::guarded(full) } else { full }", "full", "exact"),
        "safe-channeling": ("hurt", "if exposed { hit.saturating_add(hit / 2) } else { hit }", "hit", "exact"),
        "greedy-leech": ("leech", "damage / 4", "damage / 2", "exact"),
        "exhausted-pays": ("due", "exhausted || paid", "paid", "exact"),
        "overfull-room-pool": ("refill", ".min(fp(cap))", "", "exact"),
        "overfull-drink": ("drunk", "fp(amount).min(fp(cap) - left)", "fp(amount)", "exact"),
        "wear-jump-once": ("wear", "jumped { 2 }", "jumped { 1 }", "exact"),
        "weak-finisher": ("force", "(210, 190)", "(210, 150)", "exact"),
        "strong-venom": ("force", "(150, share)", "(500, share)", "exact"),
        "alpha-as-wolf": ("moves", "family == 3 && id != 62", "family == 3", "returns-then-family-eq3-clause-exact"),
    }),
    "bossfight": (("strike", "face == 20", "20 == face"), {
        "late-enrage": ("pattern", "if step == 2 { (2, 0, 0, 0) } else if step == 3 { (0, 100, 0, 1) }", "if step == 3 { (2, 0, 0, 0) } else if step == 2 { (0, 100, 0, 1) }", "exact"),
        "storm-one-target": ("pattern", "(4, 200, 1, 1)", "(4, 200, 1, 0)", "exact"),
        "unknown-move": ("pattern", "(5, 0, 0, 0)", "(6, 0, 0, 0)", "exact kinds"),
        "reuse-blow-word": ("land", "next(blow)", "blow", "exact"),
        "ignore-boss-armour": ("land", "(raw, a.5", "(raw, 0", "exact"),
        "one-can-land": ("strike", "    if face == 1 { return (0, 0, die); }\n", "", "exact"),
        "twenty-can-miss": ("strike", "    if face == 20 { return land(a, die); }\n", "", "exact"),
        "wrong-hit-curve": ("strike", "chance(3,", "chance(2,", "exact"),
        "reuse-check-word": ("strike", "land(a, check)", "land(a, die)", "exact"),
        "useless-defend": ("blow", "if 0 < defending { wilds::guarded(hit) } else { hit }", "hit", "exact"),
        "ignore-worn-armour": ("blow", "armour, fp(1)", "0, fp(1)", "exact"),
        "free-actions": ("refill", "(pool - fp(cost))", "pool", "exact"),
        "overfull-pool": ("refill", ".min(fp(cap))", "", "exact"),
        "target-the-fallen": ("rank", "flag(alive)", "1", "exact dead"),
        "ignore-taunts": ("rank", "flag(taunting)", "0", "exact"),
    }),
    "guilds": (("within", "low <= n && n <= high", "n >= low && high >= n"), {
        "eleventh-seat": ("room", "10 + level / 2", "11 + level / 2", "exact"),
        "longer-name": ("founding", "within(3, 32, name)", "within(3, 33, name)", "returns-then-not-within-2-clause-order returns-then-text-gt200-clause-order returns-then-level-lt20-clause-order returns-then-seated-clause-order returns-then-taken-clause-order order allowed"),
        "tag-before-name": ("founding", "    if !within(3, 32, name) { return 1; }\n    if !within(2, 4, tag) { return 2; }\n", "    if !within(2, 4, tag) { return 2; }\n    if !within(3, 32, name) { return 1; }\n", "returns-then-not-within-clause-order"),
        "young-founder": ("founding", "level < 20", "level < 19", "returns-then-seated-clause-order returns-then-taken-clause-order order allowed"),
        "second-guild": ("founding", "    if seated { return 5; }\n", "", "returns-then-taken-clause-order order allowed"),
        "duplicate-name": ("founding", "    if taken { return 6; }\n", "", "order allowed"),
        "cheaper-guild": ("founding", "turns < PRICE", "turns < 49_999", "order allowed"),
        "level-before-guild": ("joining", "    if !found { return 8; }\n    if level < 10 { return 4; }\n", "    if level < 10 { return 4; }\n    if !found { return 8; }\n", "returns-then-level-lt10-clause-order"),
        "enter-by-request": ("joining", "mode != OPEN", "mode == CLOSED", "returns-then-level-minimum-clause-order order allowed"),
        "ignore-minimum": ("joining", "    if level < minimum { return 10; }\n", "", "order allowed"),
        "overfull-guild": ("joining", "members < capacity", "members <= capacity", "order allowed"),
        "ask-open-guild": ("requesting", "mode != REQUEST", "mode == CLOSED", "returns-then-members-capacity-clause-order returns-then-level-minimum-clause-order order allowed"),
        "ask-twice": ("requesting", "if pending { 13 } else { 0 }", "0", "order allowed"),
        "officer-promotes": ("leader", "role == LEADER", "role >= OFFICER", "exact allowed"),
        "members-decide": ("officer", "role < OFFICER", "role < MEMBER", "exact allowed"),
        "answer-twice": ("answering", "    if !pending { return 17; }\n", "", "returns-then-not-accept-clause-order returns-then-not-accept-clause-declined returns-then-members-capacity-clause-order order accepted"),
        "decline-needs-room": ("answering", "    if !accept { return 0; }\n    if members >= capacity { return 11; }\n", "    if members >= capacity { return 11; }\n    if !accept { return 0; }\n", "returns-then-members-capacity-clause-order returns-then-members-capacity-clause-declined"),
        "accept-overfull": ("answering", "members >= capacity", "members > capacity", "order accepted"),
        "poach-member": ("answering", "if seated { 18 } else { 0 }", "0", "order accepted"),
        "leader-walks-out": ("leaving", "if recorded { 19 } else { 0 }", "{ 0 }", "order allowed"),
        "remove-oneself": ("removing", "    if oneself { return 20; }\n", "", "returns-then-right-ne0-clause-order returns-then-not-together-clause-order returns-then-target-eq3-clause-order order others"),
        "remove-stranger": ("removing", "    if !together { return 21; }\n", "", "returns-then-target-eq3-clause-order order others"),
        "remove-leader": ("removing", "    if target == LEADER { return 22; }\n", "", "order others"),
        "officers-feud": ("removing", "if role == OFFICER && target == OFFICER { 23 } else { 0 }", "0", "order equals"),
        "promote-officer": ("promoting", "target == MEMBER", "target != LEADER", "order allowed"),
        "demote-member": ("demoting", "target == OFFICER", "target != LEADER", "order allowed"),
        "hand-to-stranger": ("handing", "if together { 0 } else { 21 }", "{ 0 }", "order allowed"),
        "settings-elsewhere": ("settling", "    if !own { return 26; }\n", "", "returns-then-tax-gt20-clause-order order allowed"),
        "higher-tax": ("settling", "tax > 20", "tax > 21", "order allowed"),
        "disband-elsewhere": ("closing", "if own { 0 } else { 26 }", "{ 0 }", "order allowed"),
        "two-leaders": ("handover", "(OFFICER, LEADER)", "(LEADER, LEADER)", "former"),
    }),
    "guildworks": (("active", "now.saturating_sub(last) < 172_800_000", "172_800_000 > now.saturating_sub(last)"), {
        "smaller-vault": ("vault", "15_000", "14_000", "exact"),
        "tax-on-top": ("tax", "turns.min(share)", "share", "exact bound"),
        "round-tax-up": ("tax", "fp(turns) * percent(rate)", "(fp(turns) * percent(rate)).ceil()", "exact"),
        "floor-raised-cost": ("raised", ".ceil()", "", "exact"),
        "raise-by-tax": ("raised", "fp(cost) / kept(rate)", "fp(cost) + fp(cost) * percent(rate)", "exact"),
        "overfill-treasury": ("received", "(amount as u64).min(free) as u32", "amount", "exact full fits"),
        "threshold-above": ("halved", "goal < fifth(middle)", "goal <= fifth(middle)", "halved-requires-clause-between exact"),
        "forget-experience": ("gain", "xp.saturating_add(amount as u64)", "amount as u64", "level left unspent"),
        "long-activity": ("active", "< 172_800_000", "<= 172_800_000", "exact window"),
        "flat-tiers": ("strength", "5 * step(tier)", "5", "exact"),
        "cheap-fortune": ("price", "2 <= kind", "3 <= kind", "exact"),
        "member-buys": ("buying", "    if rank != 0 { return rank; }\n", "", "returns-then-not-own-clause-order returns-then-level-tier-clause-order returns-then-treasury-price-clause-order order allowed"),
        "early-upgrade": ("buying", "    if level < tier { return 34; }\n", "", "returns-then-treasury-price-clause-order order allowed"),
        "upgrade-on-credit": ("buying", "    if treasury < price(kind, tier) as u64 { return 35; }\n", "", "order paid"),
        "stack-upgrade": ("buying", "if running { 36 } else { 0 }", "0", "order allowed"),
        "unlimited-scale": ("scale", ".min(fp(1))", "", "exact"),
        "path-before-project": ("bonus", "percent(project) + percent(path)", "percent(path) + percent(project)", "exact"),
        "unlimited-training": ("trained", ".min(percent(50))", "", "exact"),
        "floor-damage": ("boosted", ".round()", "", "exact"),
        "free-travel": ("reduced", "less.max(1)", "less", "exact least"),
        "half-luck": ("luck", "fp(2) / fp(1000)", "fp(4) / fp(1000)", "exact"),
        "scroll-first": ("harvest", "fp(1) + (guild + percent(scroll))", "(fp(1) + guild) + percent(scroll)", "exact"),
        "wide-middle": ("band", "level <= 25", "level <= 26", "exact"),
        "small-hunt": ("goal", "0 => (2000, 5000, 15_000)", "0 => (2000, 5000, 1500)", "exact"),
        "renown-before-treasury": ("offer", "    let (treasury, seed) = draw(seed, 5000, 15_000);\n    let (renown, seed) = draw(seed, 50, 200);\n", "    let (renown, seed) = draw(seed, 50, 200);\n    let (treasury, seed) = draw(seed, 5000, 15_000);\n", "treasury renown"),
        "shuffle-from-front": ("shuffle", "draw(seed, 0, last)", "draw(seed, 0, last - 1)", "exact"),
        "same-category": ("second", "category(*kind) == category(first)", "*kind == first", "exact"),
        "repeat-kind": ("third", "*kind == a || *kind == b", "*kind == a", "exact fresh"),
        "swap-kinds": ("choose", "(a, b, c, word)", "(a, c, b, word)", "two three"),
        "kind-twice": ("weekly", "offer(seed, three, level)", "offer(seed, two, level)", "kinds"),
        "renown-after-reroll": ("reroll", "renown: 0", "renown: 50", "renown"),
        "member-rerolls": ("rerolling", "role < 2", "role < 1", "order"),
        "reroll-to-open-kind": ("free", "    if has(used, kind) { return free(fuel - 1, used, place); }\n", "", "exact unused"),
        "early-completion": ("advance", "target <= sum", "target <= count", "completed"),
        "cheap-project": ("effort", "150_000", "100_000", "exact"),
        "free-cloth": ("need", "(6, 6) => 750,", "", "exact"),
        "sum-perks": ("best", "perk(*project, effect).max(best(rest, effect))", "perk(*project, effect).saturating_add(best(rest, effect))", "exact bound"),
        "skip-apothecary": ("unlocked", "has(built, project - 4) && has(built, 6)", "has(built, project - 4)", "exact"),
        "apothecary-needs-forge": ("unlocked", "has(built, 0) || has(built, 1) || has(built, 2)", "has(built, 0)", "returns-then-project-eq6-clause-exact"),
        "two-projects": ("starting", "    if running { return 42; }\n", "", "returns-then-completed-clause-order order allowed"),
        "build-twice": ("starting", "    if completed { return 43; }\n", "", "order allowed"),
        "give-too-much": ("clipped", "needed.saturating_sub(given)", "needed", "exact fits"),
        "ignore-turn-limit": ("funding", "> 50_000 { 49 }", "> 50_001 { 49 }", "order limit"),
        "endow-any-project": ("endowing", "    if project != 1 { return 46; }\n", "", "returns-then-given-needed-clause-order order"),
        "endow-on-credit": ("endowing", "if treasury < clipped(amount, given, needed) as u64 { 48 } else { 0 }", "0", "order paid"),
        "ignore-piece-limit": ("supplying", "> 200 { 49 }", "> 201 { 49 }", "order limit"),
        "late-tier": ("rung", "level < 25", "level <= 25", "exact"),
        "add-lower-tiers": ("gift", "if tier == 3 { 50 } else { 15 * tier }", "15 * tier", "exact"),
        "officer-chooses": ("choosing", "    if right != 0 { return right; }\n", "", "returns-then-not-own-clause-order returns-then-level-lt10-clause-order order allowed"),
        "early-choice": ("choosing", "level < 10", "level < 9", "order allowed"),
        "change-to-same": ("changing", "    if current == path { return 65; }\n", "", "order other"),
        "cheap-change": ("changing", "    if treasury < RESPEC as u64 { 66 } else { 0 }", "    { 0 }", "order allowed"),
    }),
    "raidfight": (("vigour", "copies == 0", "0 == copies"), {
        "wrong-raid-curve": ("chance", "chance(2,", "chance(3,", "exact"),
        "reuse-hit-word": ("land", "next(word)", "word", "exact"),
        "reuse-damage-word": ("land", "next(blow)", "blow", "exact"),
        "ignore-enemy-armour": ("land", "fp(1)), a.5,", "fp(1)), 0,", "exact"),
        "drop-critical-bonus": ("land", "a.6, a.7)", "a.6, fp(0))", "exact"),
        "land-from-the-seed": ("strike", "land(a, word)", "land(a, seed)", "exact"),
        "critical-wound": ("soften", "armour, fp(1)", "armour, fp(0)", "exact"),
        "double-curse": ("blow", "saturating_mul(3)", "saturating_mul(2)", "exact"),
        "safe-channel": ("blow", "scale(hit, 150, fp(1))", "hit", "exact"),
        "useless-stance": ("blow", "if b.6 { wilds::guarded(bare) } else { bare }", "bare", "exact"),
        "weak-enfeeble": ("vigour", "fp(35)", "fp(30)", "exact"),
        "harmless-enemy": ("reach", "first.max(1)", "first", "exact order"),
        "crossed-range": ("reach", "last.max(first)", "last", "exact order"),
        "loss-before-gain": ("shifted", "base.saturating_add(gain).saturating_sub(loss)", "base.saturating_sub(loss).saturating_add(gain)", "exact"),
        "multiply-share-first": ("share", "fp(percent) / fp(100) * fp(whole)", "fp(percent) * fp(whole) / fp(100)", "exact"),
        "flat-wounds-only": ("lasting", "flat.saturating_add(share(percent, damage))", "flat", "exact"),
        "unpaid-action": ("refill", "(pool - fp(cost))", "pool", "exact"),
        "spill-over": ("refill", ".min(fp(cap))", "", "exact"),
        "overfill-flask": ("drunk", ".min(fp(cap) - pool)", "", "exact"),
        "pool-in-debt": ("settled", "fp(0).max(pool)", "pool", "exact"),
        "round-stored-pool": ("stored", "cast(pool)", "cast(pool.round())", "exact"),
        "third-arrival": ("arrivals", ".min(2)", ".min(3)", "exact bound"),
        "ninth-summon": ("arrivals", "8u32", "9u32", "exact"),
        "round-bonus-down": ("boosted", ".round()", "", "exact"),
        "refuse-small-bonus": ("boosted", "fp(0) < by", "fp(1) < by", "exact"),
        "late-pattern": ("position", "round.saturating_sub(1)", "round", "exact"),
        "rank-the-fallen": ("rank", "flag(alive)", "1", "exact dead"),
        "ignore-taunts": ("rank", "flag(taunting)", "0", "exact"),
    }),
    "bossloot": (("base", "tier == 3", "3 == tier"), {
        "reward-lost-health": ("score", "- fp(lost)", "+ fp(lost)", "exact"),
        "full-absorb-credit": ("score", "fp(9) / fp(10)", "fp(10) / fp(10)", "exact"),
        "cheap-survival": ("score", "fp(rounds) * fp(10)", "fp(rounds) * fp(9)", "exact"),
        "divide-by-negative": ("portion", "fp(0) < total", "total < fp(0)", "exact"),
        "whole-share-each": ("portion", "fp(1) / fp(count)", "fp(1)", "exact"),
        "lower-floor": ("multiplier", "fp(1) / fp(4)", "fp(1) / fp(5)", "exact"),
        "higher-ceiling": ("multiplier", "fp(2).min", "fp(3).min", "exact"),
        "champion-fifth": ("multiplier", "fp(11) / fp(10)", "fp(12) / fp(10)", "exact"),
        "underpay-tier-three": ("base", "return 500", "return 250", "returns-then-tier-eq3-clause-exact"),
        "cut-experience": ("experience", ".round()", "", "exact"),
        "teach-more": ("lesson", "fp(15)", "fp(16)", "exact"),
    }),
    "pvp": (("scouting", "turns < SCOUT", "SCOUT > turns"), {
        "narrow-low-bracket": ("lower", "own * 3 / 4", "own * 4 / 5", "exact"),
        "bracket-without-minimum": ("lower", ".min(own.saturating_sub(100))", "", "exact width"),
        "cut-high-bracket": ("upper", "own * 5 + 3", "own * 5", "exact"),
        "exclude-high-end": ("close", "upper(own) + span < rating", "upper(own) + span <= rating", "returns-then-upper-rating-clause-exact"),
        "widen-one-end": ("close", "upper(own) + span < rating", "upper(own) < rating", "returns-then-upper-rating-clause-exact"),
        "nine-opponents": ("reach", "< 10", "< 9", "exact"),
        "late-cooldown-end": ("waiting", "now < last", "now <= last", "exact over"),
        "cooldown-before-attack": ("waiting", "last != 0 && ", "", "exact never"),
        "short-revenge": ("owed", "now <= last", "now < last", "exact"),
        "revenge-without-attack": ("owed", "last != 0 && ", "", "exact never"),
        "dear-revenge": ("price", "250", "500", "exact"),
        "scout-on-credit": ("scouting", "if turns < SCOUT { 6 } else { 0 }", "0", "exact paid"),
        "scout-while-recovering": ("scouting", "    if down { return 3; }\n", "", "returns-then-not-town-clause-exact returns-then-not-known-clause-exact exact"),
        "challenge-while-recovering": ("challenger", "    if down { return 4; }\n", "", "returns-then-hp-eq0-clause-exact returns-then-not-town-clause-exact exact"),
        "challenge-without-health": ("challenger", "    if hp == 0 { return 5; }\n", "", "returns-then-not-town-clause-exact exact"),
        "attack-during-cooldown": ("opponent", "    if waits { return 8; }\n", "", "returns-then-not-known-clause-exact returns-then-level-lt10-clause-exact exact"),
        "attack-beginners": ("opponent", "    if level < LEVEL { return 10; }\n", "", "exact"),
        "attack-widened-ladder": ("opponent", "close(own, 0, rating)", "close(own, 10, rating)", "exact"),
        "challenge-on-credit": ("admission", "if turns < cost { 12 } else { 0 }", "0", "exact paid"),
        "spar-with-blocker": ("sparring", "    if blocked { return 3; }\n", "", "exact"),
        "draw-as-defeat": ("score", "frac(1, 2)", "fp(0)", "exact"),
        "steep-odds": ("expected", "fp(400)", "fp(200)", "exact"),
        "round-loss-up": ("points", "(chance - score) - frac(1, 2)).ceil()", "(chance - score)).ceil()", "down"),
        "double-factor": ("points", "fp(32) * (score - chance)", "fp(64) * (score - chance)", "up"),
        "spare-the-defender": ("ratings", "other.saturating_sub(up)", "other", "defender"),
        "draw-ends-streak": ("enter", "{ s.streak }", "{ 0 }", "exact"),
        "forget-best-rating": ("enter", "s.best_rating.max(rating)", "rating", "exact"),
        "credit-lost-request": ("credited", "outcome != WIN", "true", "exact defect"),
        "knock-out-attacker": ("escape", "(false, 1)", "(false, 0)", "returns-then-not-clean-clause-hp returns-then-not-clean-clause-alive"),
        "late-clean-escape": ("escape", "<= draw", "< draw", "returns-then-not-clean-clause-manner"),
        "tenth-of-health": ("escape", "frac(3, 20)", "frac(1, 10)", "hp"),
        "swap-saved-pools": ("remains", "FloatCast::cast(stamina), FloatCast::cast(mana)", "FloatCast::cast(mana), FloatCast::cast(stamina)", "exact"),
        "wear-by-the-other-hits": ("remains", "(theirs, mine)", "(mine, theirs)", "exact"),
        "keep-one-fight-more": ("kept", "newer < FIGHTS", "newer <= FIGHTS", "exact"),
        "no-first-page": ("pages", ".max(1)", "", "exact some"),
        "defender-leads-ties": ("leads", "<= own", "< own", "exact"),
        "same-initiative-word": ("leads", "next(mine)", "next(seed)", "exact"),
        "overdraw-any-pool": ("pay", "fp(0).max(left)", "left", "exact"),
        "drink-cleanse": ("potion", "action < 12", "action < 9", "exact"),
        "ignore-other-branch": ("usable", "potion(action)", "false", "exact"),
        "useless-arena-defend": ("land", "if a.7 { wilds::guarded(hit) } else { hit }", "hit", "exact"),
        "monster-hit-curve": ("chance", "curves::chance(0,", "curves::chance(1,", "exact"),
        "lucky-one": ("strike", "    if face == 1 { return Blow { face, sample: fp(1), raw: 0, damage: 0, critical: 0, last: die }; }\n", "", "exact"),
        "unlucky-twenty": ("strike", "    if face == 20 { return land(a, face, fp(0), die); }\n", "", "exact"),
        "ticks-pierce-armour": ("tick", "armour", "0", "exact"),
        "forget-lost-health": ("wound", "h.1 + hit.saturating_sub(h.0)", "h.1", "exact"),
        "heal-from-zero": ("mend", "amount.saturating_sub(h.1))", "amount)", "exact"),
        "heal-over-maximum": ("mend", "cap.min(h.0 + amount.saturating_sub(h.1))", "h.0 + amount.saturating_sub(h.1)", "exact bound"),
        "last-side-wins-double-knockout": ("verdict", "if theirs == 0 { DRAW } else { LOSS }", "LOSS", "exact"),
    }),
    "connections": (("missing", "end.saturating_sub(have).min(CHUNK)", "CHUNK.min(end.saturating_sub(have))"), {
        "one-millisecond-more": ("over", ">= PATIENCE", "> PATIENCE", "exact"),
        "hurry-the-game": ("over", "seat.turn == 0 && ", "", "exact"),
        "sleep-beside-a-request": ("left", "else { 0 }", "else { PATIENCE }", "exact"),
        "sleep-past-a-client": ("pause", "left(*seat, now).min(pause(rest, now, until) as u64) as u32",
                                "pause(rest, now, until)", "exact timely late busy"),
        "sleep-past-the-look": ("pause", "until.saturating_sub(now).min(LONGEST) as u32", "LONGEST as u32", "exact look"),
        "look-every-millisecond": ("pause", "until.saturating_sub(now).min(LONGEST)", "until.saturating_sub(now).min(1)", "exact"),
        "drop-a-complete-request": ("key", "if seat.turn == 0 { Some(seat.since) } else { None }", "Some(seat.since)", "exact"),
        "drop-the-newest": ("least", "k < mine", "k > mine", "least"),
        "look-at-the-first-only": ("least", "Some((i, k)) => Some((i + 1, k)),", "Some(_) => None,", "none"),
        "one-place-off": ("least", "Some((i, k)) => Some((i + 1, k)),", "Some((i, k)) => Some((i, k)),", "own"),
        "confuse-the-lists": ("longest", "least(seats, true)", "least(seats, false)", "waiting first none"),
        "last-come-first": ("next", "least(seats, false)", "least(seats, true)", "complete none"),
        "one-place-more": ("crowded", "seats.len() > PLACES", "seats.len() > PLACES + 1", "exact"),
        "forget-the-bytes": ("crowded", " || total(seats) > HELD", "", "exact"),
        "largest-for-all": ("total", "seat.held.saturating_add(total(rest))", "seat.held.max(total(rest))", "exact"),
        "read-the-next-request": ("missing", "end.saturating_sub(have).min(CHUNK)", "CHUNK", "inside complete"),
        "read-all-at-once": ("missing", ".min(CHUNK)", "", "chunk"),
        "end-without-a-blank-line": ("head_end", " && bytes[i + 3] == b'\\n'", "", "returns-then-bytes-eq13-clause-found"),
        "cut-the-blank-line": ("head_end", "Ok(i + 4)", "Ok(i + 3)", "returns-then-bytes-eq10-clause-found"),
        "skip-a-byte": ("head_end", "let mut i = from;", "let mut i = from.saturating_add(1);", "loop-i-init"),
        "look-at-every-second-byte": ("head_end", "i += 1;", "i = i.saturating_add(2);", "loop-i-preserved"),
        "shut-too-late": ("shut", ">= QUEUE", "> QUEUE", "exact"),
        "shut-out-the-newcomer": ("complete", "if seat.turn == 0 { complete(rest) } else { complete(rest).saturating_add(1) }",
                                  "complete(rest).saturating_add(1)", "exact"),
        "one-entry-too-many": ("poll_set", "(set, count)", "(set, count + 1)", "size"),
    }),
    "worldevents": (("resting", "now.saturating_sub(last) <= 1_800_000", "1_800_000 >= now.saturating_sub(last)"), {
        "short-zone-event": ("lifetime", "21_600_000", "14_400_000", "exact"),
        "end-a-moment-late": ("left", "now.saturating_sub(e.start)", "now.saturating_sub(e.start).saturating_sub(1)",
                              "exact"),
        "keep-last-event": ("over", "left(e, now) == 0", "false", "exact"),
        "sixty-first-minute": ("clock", "milliseconds % 3_600_000 / MINUTE", "milliseconds / MINUTE", "minutes bound"),
        "forget-latest-boss": ("latest", "[] => seen", "[] => 0", "exact"),
        "skip-thirtieth-minute": ("resting", "<= 1_800_000", "< 1_800_000", "exact"),
        "third-in-zone": ("admission", ">= 2", ">= 3", "exact"),
        "boss-takes-no-place": ("admission", " + (guest as u32)", "", "exact"),
        "boss-without-damage": ("admission", "(guest && kind == 1) || ", "", "exact"),
        "same-effect-twice": ("admission", " || repeated(zone, kind, events)", "", "exact"),
        "fifth-event": ("admission", "crowd(NOWHERE, events) == 0", "crowd(NOWHERE, events) > 4", "exact"),
        "event-beside-boss": ("vacant", "zone != boss && ", "", "exact"),
        "second-everywhere": ("attempt", "crowd(0, events) > 0", "crowd(0, events) > 4",
                              "returns-then-everywhere-clause-alone"),
        "local-event-everywhere": ("begin", "choose(WIDE, COUNT, zones, word)", "choose(0, COUNT, zones, word)",
                                   "returns-in-Some-clause-wide returns-then-aim-eq0-clause-wide wide"),
        "rare-everywhere": ("everywhere", "2_147_483_648", "214_748_365", "exact"),
        "wrong-find": ("found", "code + 2", "code + 1", "exact"),
        "draw-while-resting": ("check", "if resting(", "if !resting(", "returns-then-crowd-eq0-clause-held held"),
        "skip-full-minute": ("settle", ">= MINUTE", "> MINUTE", "late"),
        "find-moves-clock": ("joined", "checked: w.checked", "checked: e.start", "minutes"),
        "find-rerolls-clock": ("joined", "seed: w.seed", "seed: next(w.seed)", "stream"),
        "find-without-limits": ("discover", " || admission(zone, numbers(template).0, boss, &w.events) > 0", "", "limited"),
        "find-before-the-last": ("discover", " || !reached(&w, now)", "", "ordered"),
        "forget-late-find": ("reached", "latest(w.checked, &w.events)", "w.checked", "exact"),
        "boss-in-full-zone": ("hosts", "crowd(zone, &w.events) < 2 && ", "", "exact"),
        "event-off-the-minute": ("placed", " && checked.saturating_sub(e.start) % MINUTE == 0", "", "exact"),
        "event-without-rest": ("placed", " && !resting(last, e.start)", "", "exact"),
        "record-from-tomorrow": ("valid", " || w.checked > now", "", "time"),
        "every-family": ("concerns", "aim == kind && m.1 == id", "aim == kind", "exact"),
        "ores-beside-wolves": ("shown", " && kind == about", "", "exact"),
        "swap-health-and-damage": ("strength", "product(1, marks, ENEMY, family), product(0, marks, ENEMY, family)",
                                   "product(0, marks, ENEMY, family), product(1, marks, ENEMY, family)", "health damage"),
        "keep-ordinary-health": ("changed", "hp: e.hp", "hp: m.hp", "health"),
        "count-family-twice": ("swarm", "product(2, marks, 0, 0)", "product(2, marks, ENEMY, family)", "general"),
        "drops-as-yield": ("harvest", "product(4", "product(3", "exact"),
        "rate-upside-down": ("mean", "scaled / plain", "plain / scaled", "exact"),
    }),
    "tokens": (("gate", "balance < cost", "cost > balance"), {
        "sell-unavailable-scroll": ("available", "id == TALENT", "id <= TALENT", "subset"),
        "reject-exact-debit": ("gate", "balance < cost", "balance <= cost", "priority"),
        "miss-weekly-cap": ("gate", "weekly >= cap", "weekly > cap", "priority period"),
        "miss-lifetime-cap": ("gate", "lifetime >= limit", "lifetime > limit", "priority total_limit"),
        "sell-duplicate-buff": ("gate", "else if stacked", "else if !stacked", "priority payable"),
        "erase-prior-purchases": ("payment", "let total = spent + price", "let total = price", "debit balance"),
        "incorrect-week": ("previous", "604_800_000", "604_800_001", "exact"),
        "deny-first-week": ("history", "(all - current) as u64 <= prior", "((all - current) as u64) < prior", "possible"),
        "invent-charge": ("entitled", "all > 0", "all != 1", "owned"),
        "wrong-luck-cost": ("debits", "35 * luck", "34 * luck", "prices"),
        "forget-reroll": ("debits", " + 20 * reroll as u64", "", "prices empty"),
        "sell-after-reroll": ("sold", "id == REROLL", "id >= REROLL", "subset index"),
        "drop-weekly-order": ("increment", "current + 1", "current", "counts earlier"),
        "debit-wrong-charge": ("charges", "let first = mask % 2", "let first = mask / 2", "returns-then-second-protection-clause-allowed allowed luck_cost"),
        "discard-protection": ("charges", "protection - second", "0", "protection_cost"),
    }),
    "quests": (("band", "level <= 10", "level < 11"), {
        "shift-midnight": ("day", "now % DAY", "now % (DAY - 1)", "exact"),
        "sunday-reset": ("week", "now / DAY + 3", "now / DAY + 4", "exact"),
        "drop-final-ms": ("clock", "now < END", "now < END - 1", "range"),
        "early-middle": ("band", "level <= 10", "level < 10", "exact low middle"),
        "late-high": ("band", "level <= 25", "level <= 26", "exact middle high"),
        "allow-unseen": ("eligible", "{ a.prefixed }", "{ true }", "prefix"),
        "require-extra-zone": ("eligible", "a.zones >= 2", "a.zones > 2", "travel"),
        "early-arena": ("eligible", "level >= 10", "level >= 9", "arena"),
        "prefix-first": ("prize", "roll(1, 10, after)", "roll(1, 10, word)", "prefix"),
        "repeat-reward": ("prize", "(reward, 0, word)", "(reward, 0, seed)", "returns-then-not-filtered-clause-plain"),
        "pay-expired": ("paid", "if row.claimed == 0", "if row.completed == 0", "unpaid collected"),
        "wrong-weekly": ("event", "12 => 5", "12 => 6", "exact"),
        "miss-last-step": ("advance", "{ target }", "{ current }", "exact complete"),
        "any-prefix": ("credit", "&& row.prefix == prefix", "", "only_matching"),
        "claim-twice": ("claimable", "&& row.claimed == 0", "", "exact once"),
        "omit-level-bonus": ("daily_value", "5 + level / 2", "5", "amount"),
        "award-incomplete": ("bonus_status", "!complete", "complete", "priority payable"),
        "reuse-replacement": ("reroll_status", "else if used", "else if !used", "priority permitted"),
    }),
    "forge": (("eligible", "kind <= 143", "143 >= kind"), {
        "omit-largest-pack": ("eligible", "kind <= 143", "kind < 143", "catalogue"),
        "forge-awards": ("eligible", "kind <= 143", "kind <= 144", "catalogue byte"),
        "different-grade": ("matches", "|| rarity != other_rarity", "", "equal_rank"),
        "upgrade-armor-only": ("same", "(position == 1)", "(position != 1)", "rule"),
        "reroll-any-copy": ("same", "{ kind == other }", "{ true }", "rule identical"),
        "accept-marker-below": ("forged", "marker >= 208", "marker >= 207", "reserved"),
        "miss-crit-point": ("limits", "(3, 5)", "(3, 4)", "returns-then-key-eq10-clause-last"),
        "lose-final-pick": ("length", "if d != 0 { 4 }", "if d != 0 { 3 }", "layout full"),
        "duplicate-third": ("payload", "15625 * d", "15625 * c", "exact fourth"),
        "erase-rank": ("payload", "390625 * (rarity - 2)", "0", "exact tier"),
        "replace-kind": ("pack", "kind + 256", "1 + 256", "encoded template"),
        "free-reroll": ("terms", "cost: q.reroll", "cost: 0", "cost"),
        "skip-fourth-amount": ("tape", "3 => f, _ => h", "3 => f, _ => g", "cursor"),
        "destroy-protected": ("failed", "== 2 { code }", "== 2 { 0 }", "preserved"),
        "keep-destroyed": ("failed", "{ code } else { 0 }", "{ code } else { code }", "destroyed"),
        "extra-failure-draw": ("failed", "draws: 1", "draws: 2", "decision_only"),
        "wrong-buff-use": ("failed", "consumed, reported,", "consumed: reported, reported,", "buffs"),
    }),
    "smith": (("craftable", "id <= 40", "40 >= id"), {
        "miss-backpack": ("craftable", "id <= 143", "id < 143", "catalogue"),
        "allow-training": ("craftable", "id >= 44", "id >= 41", "catalogue"),
        "belt-pool": ("category", "8 => 9", "8 => 8", "pool_slot"),
        "swap-weapon-bases": ("bases", "p.magic_power, p.ranged_power", "p.ranged_power, p.magic_power", "offense"),
        "extra-crit-point": ("legal", "points <= 5", "points <= 6", "returns-then-key-eq10-clause-range"),
        "allow-high-tie": ("legal", "3 * base + 4", "3 * base + 5", "range"),
        "short-crit-damage": ("unpack", "digit + 9", "digit + 8", "exact"),
        "repeat-second-bonus": ("pack", "16777216 * c", "16777216 * b", "encoded third"),
        "drop-epic-bonus": ("layout", "c != 0 { 4 }", "c != 0 { 3 }", "rarity"),
        "early-durability": ("maximum", "/ 10) * 5", "/ 9) * 5", "original"),
        "roll-same-stat": ("initial", "draw(two), draw(three)", "draw(two), draw(two)", "order"),
        "keep-discarded": ("continuation", "next(next(next(seed)))", "next(seed)", "order cursor"),
        "skip-last-draw": ("continuation", "{ d } else { f }", "{ d } else { e }", "cursor"),
        "no-champion-boost": ("factor", "0x3ff1_9999_9999_999a", "0x3ff0_0000_0000_0000", "exact"),
    }),
    "artisan": (("access", "level < required", "required > level"), {
        "millbrook-one-late": ("station", "{ 20 }", "{ 21 }", "exact"),
        "deny-last-batch": ("preflight", "quantity > MAX_QUANTITY", "quantity >= MAX_QUANTITY", "priority"),
        "resume-while-hurt": ("preflight", "if recovering", "if recovering && overfull", "priority"),
        "require-extra-level": ("access", "level < required", "level <= required", "priority"),
        "ignore-station-limit": ("access", "forge < required", "forge == 0", "priority"),
        "unlocked-by-mistake": ("access", "advanced && !learned", "advanced && learned", "priority"),
        "keep-consumed-stock": ("consume", "Ok(fifo(row, quantity))", "Ok(row)", "paid"),
        "forget-stash-debit": ("fifo", "stored: row.stored - rest", "stored: row.stored",
                              "returns-then-rest-stored-clause-second returns-then-rest-stored-clause-conserved"),
        "skip-oldest": ("fifo", "older: row.older - quantity", "older: 0",
                        "returns-then-quantity-older-clause-first returns-then-quantity-older-clause-second"),
        "single-ingredient": ("demand", "    units * quantity", "    units", "exact"),
        "charge-once": ("totals", "(turns * quantity, xp * quantity)", "(turns, xp * quantity)", "cost"),
        "award-once": ("totals", "(turns * quantity, xp * quantity)", "(turns * quantity, xp)", "reward"),
        "reserve-one-gear-slot": ("slots", "gear { quantity }", "gear { 1 }", "exact"),
        "deny-last-free-slot": ("payment", "free < needed", "free <= needed", "priority admitted"),
        "deny-last-turn": ("payment", "turns < cost as u64", "turns <= cost as u64", "priority admitted"),
        "reject-last-stack-unit": ("payment", "quantity > MAX_STOCK", "quantity >= MAX_STOCK", "priority admitted"),
    }),
    "shares": (("winner", "m >= r", "r <= m"), {
        "half-the-damage": ("weight", "2 * (damage as u64)", "damage as u64", "exact"),
        "ignore-cost": ("weight", "+ (cost as u64)", "", "exact"),
        "fallback-to-melee": ("winner", "{ return fallback; }", "{ return 0; }", "returns-then-g-eq0-clause-empty"),
        "ranged-wins-tie": ("winner", "m >= r", "m > r", "melee"),
        "magic-wins-tie": ("winner", "if r >= g", "if r > g", "ranged"),
        "drop-leftover": ("award", "(m + left, r, g)", "(m, r, g)", "conservation melee"),
        "skip-ratio": ("portion", "amount * numerator / denominator", "amount", "exact"),
    }),
    "tactics": (("fallback", "other < COUNT", "COUNT > other"), {
        "reject-full-pool": ("valid_pool", "pool <= fp(cap)", "pool < fp(cap)", "exact"),
        "reject-empty-pool": ("valid_pool", "fp(0) <= pool", "fp(0) < pool", "exact"),
        "empty-fresh-enemy": ("starting_hp", "{ maximum }", "{ 0 }", "fresh"),
        "restore-injured-enemy": ("starting_hp", "else { enemy }", "else { maximum }", "returning"),
        "allow-equal-threshold": ("threshold", "pct < fp(value)", "pct <= fp(value)", "exact"),
        "reverse-mana-check": ("threshold", "fp(value) < pct", "pct < fp(value)", "exact"),
        "unavailable-to-light": ("fallback", "{ DEFEND }", "{ 0 }", "exact absent"),
        "keep-unavailable": ("fallback", "other < COUNT", "other <= COUNT", "exact absent"),
        "drop-immunity": ("age", "data::IMMUNITY", "0", "exact immune"),
        "extra-effect-round": ("age", "left.saturating_sub(1)", "left", "exact expiry"),
        "early-regen": ("ready", "turn == 1", "turn == 0", "exact"),
        "miss-channel": ("scale", " * interaction", "", "exact"),
        "no-armour-piercing": ("pierce", "fp(1) - fp(percent) / fp(100)", "fp(1)", "exact"),
        "award-mutual-knockout": ("outcome", "hp > 0 && enemy == 0", "enemy == 0", "victory simultaneous"),
    }),
    "rotations": (("shape", "kind > 8", "8 < kind"), {
        "missing-then": ("shape", "(kind != 0) != present", "kind == 0 && present",
                         "returns-then-kind-eq2-clause-exact returns-then-kind-eq2-clause-paired exact paired"),
        "fourth-resource": ("shape", "pool < 3", "pool < 4",
                            "returns-then-kind-eq2-clause-exact returns-then-kind-eq2-clause-bounds"),
        "hundred-excluded": ("shape", "threshold <= 100", "threshold < 100", "returns-then-kind-eq2-clause-exact"),
        "empty-buff-name": ("shape", "kind >= 3", "kind >= 4", "exact"),
        "allow-locked-action": ("admission", "else if !allowed { 2 }", "else if !allowed { 0 }", "priority known"),
        "accept-action-fifty": ("admission", "id >= COUNT", "id > COUNT", "priority known unknown"),
        "free-limit-six": ("limit", "else { 5 }", "else { 6 }", "exact free"),
        "champion-limit-five": ("limit", "champion { 20 }", "champion { 5 }", "exact premium"),
        "remove-active": ("deletion", "if active { 2 }", "if active { 0 }", "priority allowed"),
        "start-at-second": ("position", "(round - 1) % count", "round % count", "exact"),
        "exhausted-potion": ("kind", "id == STAMINA_POTION", "id == 6", "exact"),
        "fallback-to-light": ("picked", "{ DEFEND }", "{ 0 }", "exact fallback"),
        "wrong-alternate": ("alternate", "if branch == 1 { normal }", "if branch == 1 { other }", "exact"),
    }),
    "talents": (("refusal", "level < gate", "gate > level"), {
        "credit-start": ("credit", "level - 1", "level", "exact baseline bound"),
        "unknown-allowed": ("refusal", "index >= COUNT", "index > COUNT", "priority allowed"),
        "duplicate-cost": ("refusal", "else if owned", "else if owned && available >= cost", "priority"),
        "deny-exact-purchase": ("refusal", "available < cost", "available <= cost", "priority allowed"),
        "one-parent": ("refusal", "!first || !second", "!first && !second", "priority allowed"),
        "level-before-parent": ("refusal", "!first || !second", "(!first || !second) && level >= gate", "priority"),
        "gate-one-late": ("refusal", "level < gate", "level <= gate", "priority allowed"),
        "free-empty-reset": ("respec", "if empty", "if empty && turns < RESET_COST", "priority allowed"),
        "reset-one-early": ("respec", "turns < RESET_COST", "turns < RESET_COST - 1", "priority allowed short"),
        "reset-one-late": ("respec", "turns < RESET_COST", "turns <= RESET_COST", "priority allowed exact"),
    }),
    "arrival": (("budget", "level > 100", "100 < level"), {
        "store-only-cap": ("first_day", "stored_turns:86_400", "stored_turns:64_800", "bank"),
        "preheal-buckler": ("first_day", "hp:100", "hp:104", "vitality"),
        "fill-first-mana": ("first_day", "mana:50", "mana:53", "pools"),
        "auto-spend-points": ("first_day", "attributes:5", "attributes:0", "points"),
        "start-in-town": ("first_day", "current:1", "current:0", "zone"),
        "grant-weapon-wear": ("first_day", "durability:40", "durability:70", "buckler"),
        "empty-deposit": ("first_day", "allocation:6", "allocation:0", "capacity"),
        "extra-attribute": ("budget", "level + 4", "level + 5", "valid bound"),
        "repeat-tutorial-step": ("tutorial", "current + 1", "current", "exact"),
        "unskip-tutorial": ("tutorial", "current >= FINISHED", "current > FINISHED", "exact terminal"),
        "allow-third-deposit": ("starter_node", "index >= 2", "index > 2", "absent"),
        "ignore-items-gathered": ("starter_node", "lost <= 6 - remaining", "lost <= 6", "ore"),
    }),
    "tutorial": (("stored", "flag > 2", "2 < flag"), {
        "end-before-last-dialog": ("active", "step < arrival::FINISHED", "step < DONE", "exact"),
        "form-claims-deed": ("proven", "requested > DONE", "requested > EXPLORE", "exact"),
        "keep-attribute-points": ("proven", "{ spent }", "{ true }", "exact"),
        "accept-without-proof": ("request", "!proven(requested, talent, template, spent)", "requested == 4 && !talent", "exact deeds"),
        "unproven-is-complete": ("request", "{ 1 } else { route }", "{ 2 } else { route }", "exact"),
        "travel-before-gathering": ("deed", "8 => GATHERED", "8 => ARRIVED", "exact"),
        "any-deed-counts": ("after", "done == deed(step)", "deed(step) != 0", "exact"),
        "idle-action-counts": ("after", "done != 0 && ", "", "exact range early late"),
        "craft-moves-two": ("after", "{ step + 1 }", "{ step + 2 }", "exact single"),
        "guide-every-walk": ("guided", "step == EXPLORE", "step >= EXPLORE", "exact"),
        "charge-offer": ("cost", "{ 100 }", "{ offer }", "exact"),
        "keep-lost-turns": ("used", "{ AMBUSH }", "{ 100 }", "exact"),
        "free-defeat": ("used", "{ AMBUSH }", "{ 0 }", "exact refundable"),
        "mouse-everywhere": ("foe", "{ first }", "{ 1 }", "exact"),
        "young-record": ("least", "step + 4", "step + 3", "exact"),
        "ignore-first-day": ("stored", "first != 5 || ", "", "exact origin"),
        "record-one-step-early": ("stored", "step < EXPLORE", "step < 5", "exact position age"),
        "one-age-for-all": ("stored", "version < least(step)", "version < 10", "exact"),
        "third-lane": ("stored", "flag > 2", "flag > 3", "exact mark"),
        "mark-before-walk": ("stored", "{ step > EXPLORE }", "{ true }", "exact mark"),
    }),
    "styles": (("starter", "kind >= 41", "41 <= kind"), {
        "claim-over-owned": ("claim", "style > 2 || owned", "style > 2", "exact absent"),
        "omit-staff": ("claim", "style > 2", "style >= 2", "exact grant"),
        "bow-as-sword": ("claim", "41 + style", "41 + (style / 2) * 2", "exact grant"),
        "staff-not-starter": ("starter", "kind <= 43", "kind < 43", "exact"),
        "empty-room-highest": ("scaling", "room && weapon >= 3", "room && weapon > 3", "fallback"),
        "empty-hunt-melee": ("scaling", "room && weapon >= 3", "weapon >= 3", "direct"),
        "swap-ranged-magic": ("scaling", "melee, ranged, magic", "melee, magic, ranged", "direct"),
    }),
    "outfit": (("gate", "current < required", "required > current"), {
        "deny-equal-level": ("gate", "current < required", "current <= required", "priority allowed"),
        "permit-unowned": ("gate", "if !owned", "if !owned && fits", "priority"),
        "drop-magic-level": ("level", "_ => levels.magic", "_ => levels.melee", "magic"),
        "broken-base": ("sum", "else { total }", "else { total.saturating_add(base) }", "broken"),
        "exclude-instance": ("sum", ".saturating_add(bonus)", "", "applied"),
        "percent-as-tenths": ("critical", "fp(bonus) / fp(100)", "fp(bonus) / fp(10)", "exact"),
        "drop-crafted-hp": ("expanded_health", " + bonus", "", "exact"),
        "shield-in-old-fight": ("later", "vex::soulbound(code % 256) || ", "", "shields"),
        "stone-in-old-fight": ("later", " || vex::split(code).1", "", "stones"),
        "stone-without-health": ("with_stone", "b.health.saturating_add(s.health)", "b.health", "protection"),
        "stone-doubles-accuracy": ("with_stone", "b.accuracy.saturating_add(s.accuracy)",
                                   "b.accuracy.saturating_add(s.accuracy).saturating_add(s.accuracy)", "weapon"),
        "forget-gear-hp": ("health", " + bonus", "", "exact"),
    }),
    "upkeep": (("turns", "tier == 0", "0 == tier"), {
        "broken-floor": ("turns", "3 * base + 1", "3 * base", "exact"),
        "discard-top-durability": ("repair", "maximum > 200", "maximum >= 200", "returns-then-rarity-gt5-clause-valid"),
        "light-prefixed": ("wear", "hits, enhanced", "hits, false", "applied"),
        "old-craft-ceiling": ("crafted_repair", "maximum > 290", "maximum > 200", "returns-then-rarity-gt5-clause-valid"),
        "block-fully-trained": ("admits", " * 145", " * 144", "boosted"),
        "underprice-epic": ("quote", "4 => base * 8", "4 => base * 7", "intact adjusted"),
    }),
    "attributes": (("valid", "allocated(s) <= 104", "104 >= allocated(s)"), {
        "fund-without-credit": ("funded", "104 + (earned as u64)", "160", "budget"),
        "forget-preset-floor": ("funded", "(named || s.vitality >= 5)", "(named || s.vitality >= 4)", "budget"),
        "extra-claim": ("funded", "earned <= 56", "earned <= 57", "budget"),
        "reject-104": ("valid", "allocated(s) <= 104", "allocated(s) < 104", "profile"),
        "forget-luck": ("allocated", "(s.luck as u64)", "0u64", "exact"),
        "miss-debit": ("spend", "balance - quantity", "balance", "debit budget_bound"),
        "misdirect-evasion": ("spend", "next.evasion += quantity", "next.luck += quantity", "luck evasion"),
        "no-gear-health": ("cap", " + health", "", "exact"),
        "missing-evasion": ("melee", "gear.dodge, s.evasion", "gear.dodge, 0", "evasion speed"),
    }),
    "fortune": (("rarity", "luck > 104", "104 < luck"), {
        "cap-rewarded-luck": ("rewarded", "luck > 160", "luck > 104", "returns-then-luck-gt104-clause-exact returns-then-luck-gt104-clause-bounds"),
        "missing-common-floor": ("weights", "fp(5).max(", "fp(4).max(", "common_floor"),
        "include-cutoff": ("tier", "roll < a", "roll <= a", "exact"),
        "wrong-total": ("rewarded", "d + fp(1)", "d + fp(2)", "exact"),
    }),
    "arena": (("outcome", "alive == 0", "0 == alive"), {
        "charge-mana-on-light": ("recover_pools", "recover(1, mana", "recover(guard, mana", "magic"),
        "mini-reward": ("promote", "promoted(base.xp, 200, 1)", "promoted(base.xp, 140, 1)", "mini_xp"),
        "mini-health": ("promote", "promoted(base.hp, 240, 1)", "promoted(base.hp, 160, 1)", "mini_hp"),
        "wither-magic": ("withered", "magic: armour.magic", "magic: armour.magic.saturating_sub(loss)", "magic"),
        "unmitigated-venom": ("venom", "incoming(raw, magic).min(raw)", "raw", "exact"),
        "venom-physical": ("resistance", "kind == MAUL ||", "kind == VENOM || kind == MAUL ||", "venom"),
        "skip-poison": ("tick", ".saturating_sub(older)", "", "exact"),
        "paid-defeat": ("outcome", "(0, 0)", "(0, total)", "xp defeat"),
        "wrong-scale": ("spike", "fp(scale) / fp(100)", "fp(scale) / fp(90)", "exact"),
    }),
    "vault": (("valid_roles", "rooms == 1", "1 == rooms"), {
        "early-mini": ("valid_roles", "rooms < 3", "rooms < 2", "early"),
        "too-many-elites": ("valid_roles", "{ 4 } else { 5 * rooms }", "{ 5 } else { 5 * rooms }", "small"),
        "lost-quantity-word": ("material", ".index, next(word)", ".index, word", "pair"),
        "wrong-weight": ("weight", "cast(100u32)", "cast(99u32)", "exact"),
    }),
    "atlas": (("fare", "if returning", "if returning == true"), {
        "charge-breadcrumb": ("fare", "returning { 0 }", "returning { target }", "exact free"),
        "charge-destination": ("fare", "else { origin }", "else { target }", "exact wilderness"),
        "lose-origin": ("arrive", "previous:p.zone", "previous:target", "breadcrumb"),
        "keep-unplayed-turns": ("refund", "price - turn", "0", "exact"),
    }),
    "land": (("credit", "spent.min(full - start)", "(full - start).min(spent)"), {
        "explore-without-progress": ("credit", "start + spent.min(full - start)", "start",
                                     "exact earned finished"),
        "grant-lower-tier": ("credit", "else { start }", "else { full }", "exact paused"),
    }),
    "harvest": (("batch_xp", "5 + required / 4", "required / 4 + 5"), {
        "forget-level": ("batch_xp", "5 + required / 4", "5u32", "exact"),
        "lose-old-node": ("capacity", "target.saturating_sub(node.decayed)", "target", "exact"),
    }),
    "places": (("boss_roll", "word < 214_748_365", "word <= 214_748_364"), {
        "occupied-boss-slot": ("boss_roll", "available && word", "word", "exact occupied"),
        "rounded-boss-cutoff": ("boss_roll", "214_748_365", "214_748_364", "exact hit"),
        "wrong-last-room": ("room", "else { 4 }", "else { 3 }", "fourth"),
    }),
    "frontier": (("heal", "amount == 0", "0 == amount"), {
        "short-elite-hp": ("stats", "base.hp, 160", "base.hp, 159", "elite_hp"),
        "extra-elite-grant": ("stats", "base.xp, 140", "base.xp, 141", "elite_xp"),
        "spell-uses-armour": ("outgoing", "{ f.foe_magic_defence }", "{ player.armour }", "magic"),
        "uncapped-heal": ("heal", "hp.saturating_add(amount).min(cap)", "hp.saturating_add(amount)", "capped"),
        "wrong-channel": ("channel", "fp(6) / fp(10)", "fp(5) / fp(10)", "exact"),
        "ignore-curse": ("incoming", "mob.armour.saturating_sub(active.curse)", "mob.armour", "physical"),
    }),
    "relics": (("rarity", "bucket < 50", "bucket <= 49"), {
        "skip-champion-gem": ("count", "base + 1", "base", "bonus"),
        "underpay-cache": ("soulbound", "fp(15)", "fp(14)", "exact"),
        "exclude-top-grade": ("rarity", "bucket < 100", "bucket <= 100", "exact legendary"),
    }),
}


def check_world():
    for target, (alternate, changes) in WORLD_CONTROLS.items():
        faults = {name: rule[:3] for name, rule in changes.items()}

        def expected(name):
            goals = [field if field.startswith(("returns-", "loop-")) or "-requires-" in field else "returns-clause-" + field
                     for field in changes[name][3].split()]
            if name == "prioritize-collected":
                return goals, ["returns-clause-pending"]
            if name == "admit-friend-fifty-one":
                return goals, ["returns-clause-room"]
            if name == "reverse-block":
                return goals, ["returns-clause-preserve"]
            if name in ("cap-rewarded-luck", "miss-lifetime-cap", "miss-weekly-cap", "sell-duplicate-buff"):
                return goals, goals[1:]
            if name == "zero-skill-boards":
                return goals, goals[:1]
            if name == "award-incomplete":
                return goals, ["returns-clause-payable"]
            if name == "reuse-replacement":
                return goals, ["returns-clause-permitted"]
            if name == "accept-action-fifty":
                return goals, ["returns-clause-known"]
            if name in ("one-parent", "unknown-allowed"):
                return goals, ["returns-clause-allowed"]
            if name == "underprice-epic":
                return goals, ["returns-clause-intact"]
            if name == "nine-units":
                return goals, ["returns-clause-accepted"]
            if name == "local-event-everywhere":
                return goals, goals[:2]
            no_example = {"form-claims-deed", "keep-attribute-points", "boss-takes-no-place", "event-beside-boss", "third-in-zone", "boss-in-full-zone", "find-without-limits",
                          "rate-upside-down", "draw-while-resting", "second-everywhere", "event-off-the-minute",
                          "boss-without-damage", "drops-as-yield", "event-without-rest", "count-family-twice", "fifth-event",
                          "wrong-find", "swap-health-and-damage", "same-effect-twice", "forget-latest-boss",
                          "keep-ordinary-health", "find-before-the-last", "forget-late-find",
                          "nine-opponents", "draw-as-defeat", "steep-odds", "round-loss-up", "double-factor", "knock-out-attacker",
                          "late-clean-escape", "tenth-of-health", "defender-leads-ties", "same-initiative-word", "overdraw-any-pool", "swap-saved-pools",
                          "wear-by-the-other-hits",
                          "useless-arena-defend", "monster-hit-curve", "lucky-one", "unlucky-twenty", "ticks-pierce-armour",
                          "late-enrage", "storm-one-target", "unknown-move", "reuse-blow-word", "ignore-boss-armour",
                          "one-can-land", "twenty-can-miss", "wrong-hit-curve", "reuse-check-word", "useless-defend",
                          "ignore-worn-armour", "free-actions", "overfull-pool", "reward-lost-health",
                          "full-absorb-credit", "cheap-survival", "divide-by-negative", "whole-share-each", "lower-floor",
                          "higher-ceiling", "champion-fifth", "cut-experience", "teach-more", "cut-boss-health",
                          "multiply-boss-health-first",
                          "fight-without-health", "zone-before-load", "skip-first-slot", "strike-the-fallen",
                          "reuse-room-word", "wrong-room-curve", "late-finisher", "pinned-enemy-acts",
                          "highest-under-lowest", "useless-room-defend", "safe-channeling", "pay-decayed",
                          "overfull-room-pool", "overfull-drink",
                          "count-every-kill-twice", "exclude-roster-64", "ignore-skill-level", "rank-xp-as-level",
                          "shared-first", "unlisted-viewer", "refuse-last-point", "reject-exact-debit", "early-arena", "early-middle", "late-high", "prefix-first", "repeat-reward",
                          "free-reroll", "skip-fourth-amount", "reject-full-pool", "reject-empty-pool",
                          "short-elite-hp", "extra-elite-grant",
                          "drop-epic-bonus", "early-durability", "keep-discarded", "roll-same-stat",
                          "skip-last-draw", "old-craft-ceiling", "deny-last-turn", "ignore-station-limit", "reject-last-stack-unit",
                          "resume-while-hurt", "unlocked-by-mistake", "magic-wins-tie", "skip-ratio", "allow-equal-threshold", "reverse-mana-check",
                          "early-regen", "keep-unavailable", "miss-channel", "no-armour-piercing",
                          "exhausted-potion", "deny-exact-purchase", "duplicate-cost", "gate-one-late",
                          "level-before-parent", "reset-one-late", "charge-mana-on-light", "spell-uses-armour", "deny-equal-level", "permit-unowned",
                          "percent-as-tenths", "light-prefixed", "unmitigated-venom", "venom-physical",
                          "discard-top-durability", "missing-evasion", "missing-common-floor", "include-cutoff", "wrong-total",
                          "mini-reward", "mini-health", "wrong-scale", "wrong-weight", "lost-quantity-word",
                          "shield-in-old-fight", "weaker-temper", "keep-the-gold", "keep-the-trophies", "keep-consumed-stock",
                          "forget-level", "wrong-channel", "ignore-curse", "underpay-cache", "exclude-top-grade",
                          "one-byte-is-enough", "astral-counts-once", "refuse-one-hundred", "free-wrong-password",
                          "share-of-mana", "rest-rounds-down",
                          "rotate-for-shift", "wrong-choice", "forget-oldest-word", "repeat-schedule-word",
                          "wrong-round-constant", "forget-earlier-blocks", "low-byte-first", "skip-outer-hash",
                          "sum-for-xor",
                          "refuse-last-turn", "skip-one-payment", "early-payment", "ignore-twelfth-bet",
                          "cut-payment", "lose-payment", "peak-after-loss", "keep-201-numbers", "oldest-bet-first",
                          "keep-62-bets", "accept-short-history", "accept-foreign-word", "check-wrong-round", "list-zero",
                          "forget-first-room", "repeat-draws", "double-second-tier", "rest-without-gain", "cheap-chest",
                          "always-first-tier", "lose-last-theme",
                          "wrong-raid-curve", "reuse-hit-word", "reuse-damage-word", "ignore-enemy-armour",
                          "drop-critical-bonus", "land-from-the-seed", "critical-wound", "double-curse",
                          "safe-channel", "useless-stance", "weak-enfeeble", "harmless-enemy", "crossed-range",
                          "multiply-share-first", "flat-wounds-only", "unpaid-action", "spill-over",
                          "overfill-flask", "pool-in-debt", "round-stored-pool", "round-bonus-down",
                          "refuse-small-bonus",
                          "add-lower-tiers", "apothecary-needs-forge", "cheap-fortune", "floor-damage", "floor-raised-cost",
                          "forget-experience", "free-travel", "half-luck", "kind-twice", "late-tier", "member-rerolls", "path-before-project", "raise-by-tax",
                          "renown-after-reroll", "renown-before-treasury", "repeat-kind", "reroll-to-open-kind", "round-tax-up", "same-category",
                          "scroll-first", "shuffle-from-front", "skip-apothecary", "sum-perks", "swap-kinds", "tax-on-top",
                          "threshold-above", "unlimited-scale", "unlimited-training", "wide-middle",
                          "sleep-past-a-client", "sleep-past-the-look", "look-every-millisecond", "drop-the-newest",
                          "look-at-the-first-only", "one-place-off", "confuse-the-lists", "last-come-first",
                          "one-place-more", "forget-the-bytes", "largest-for-all", "read-the-next-request",
                          "read-all-at-once", "end-without-a-blank-line", "cut-the-blank-line", "skip-a-byte",
                          "look-at-every-second-byte", "shut-too-late", "shut-out-the-newcomer", "one-entry-too-many"}
            return goals, [] if name in no_example else goals

        verify("realm/" + target, target, faults, alternate, expected)


def verify(source, target, faults, alternate, expected):
    with TemporaryDirectory(prefix="proof_controls_", dir=ROOT) as tmp:
        parent = Path(tmp)
        alt = package(parent, source, "alternate", [alternate])
        subprocess.run([*BAZEL, "test", "--test_output=errors", f"//{alt}:{target}_test"],
                       cwd=ROOT, check=True)
        reject_batch(parent, target, faults, expected, source=source)
        challenge_logs(ROOT / "ordered" / target / "controls", faults, expected)


if __name__ == "__main__":
    verify("realm/gate", "revision", FAULTS, ALTERNATE, goals)
    verify("realm/field", "field", FIELD_FAULTS, FIELD_ALTERNATE, field_goals)
    verify("realm/workshop", "workshop", SHOP_FAULTS, SHOP_ALTERNATE, shop_goals)
    check_hunts()
    check_journeys()
    check_rooms()
    verify("realm/kit", "kit", GEAR_FAULTS, GEAR_ALTERNATE, gear_goals)
    verify("realm/pack", "pack", PACK_FAULTS, PACK_ALTERNATE, pack_goals)
    check_world()
