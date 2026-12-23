"""Check offline world-room evidence and print both HTTP timing distributions."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
REALM = HERE.parents[1]
sys.path.insert(0, str(REALM.parent))
sys.path.insert(0, str(REALM / "checks"))
import vault_bench
from realm.results import recorded
from realm.field.results.check import positive, read, require
from realm.rooms.results.check import REVISION
from realm.wilds.results.check import exact

MODES = {"room": "Automatic room", "room-log": "Room log"}
METRICS = {"ready_ns": "Ready", "first_sites_ns": "First sites response",
           "elapsed_ns": "Process elapsed", "peak_kib": "Server peak"}
PROBES = ("arena_replay", "vault_replay", "advance_replay")
GAMES = ("vault_world", "vault_restart")
SOURCE_COUNT = 459
SOURCES = (
    "realm/vault/CONTRACT.md", "realm/assets.py", "realm/style.css", "inventory/pinned.mjs",
    *(f"realm/{name}/src/data.rt" for name in ("roster", "relics", "vault")),
    *(f"realm/{name}/src/lib.rt" for name in ("arena", "vault", "sitegate", "dens", "rooms", "roster",
                                             "places", "relics", "pack", "kit", "coffer", "wilds")),
    *(f"realm/{name}/probe/src/main.rt" for name in ("arena", "vault", "sitegate")),
    *(f"realm/app/src/{name}.rt" for name in ("api", "art", "cargo", "gear", "goods", "hunt", "journal_store",
                                             "journey", "main", "page", "ruins", "site", "state",
                                             "world", "world_store")),
    *(f"realm/checks/{name}.mjs" for name in (*PROBES, "arena-reference", "advance-reference",
                                             "vault-reference", "vault-world", "vault", "roster", "relics")),
    *(f"realm/checks/{name}.py" for name in (*GAMES, "vault_bench", "world_compare", "world_restart",
                                            "pack_restart", "gear_compare", "gear_restart", "hunt_restart",
                                            "journey_bench", "journey_compare", "hunt_bench", "hunt_compare",
                                            "bench", "compare", "lifecycle", "upgrade", "build_inputs")),
)


def validate(run):
    return recorded.validate(run, vault_bench, MODES, METRICS, "first_sites_ns")


def table(first, repeat):
    return recorded.table(first, repeat, validate, MODES, METRICS)


def verify_build(build, verify_sources=False):
    recorded.verify_build(build, verify_sources, SOURCE_COUNT, SOURCES, PROBES, GAMES, separate=True)


# Five checkpoints, four seeds at each size, then every mob/prefix/role
# alone and in a party of size 2 + variant % 4.
VARIANTS = 107 * 11 * 3
SIZES = [2 + 4 + VARIANTS, *(extra + 4 + len(range(i, VARIANTS, 4))
                             for i, extra in enumerate((2, 1, 0, 0)))]
PROMOTED = ("venom_strike", "maul", "backstab", "crushing_blow", "arcane_lance", "draining_strike")
ACTIONS = {
    "boss": ("physical_attack", "magic_attack", "root", "wither", "enrage", "frenzy", "weaken", "smoke_bomb"),
    "elite": PROMOTED,
    "mini_boss": (*PROMOTED, "execution_strike", "arcane_spike", "root", "wither", "weaken", "smoke_bomb"),
}


def arena_actions(actions):
    require(isinstance(actions, dict) and all(map(positive, actions.values()))
            and set(actions) == {f"{role}_{move}" for role, moves in ACTIONS.items() for move in moves},
            "combat actions")
    totals = {role: sum(actions[f"{role}_{move}"] for move in moves) for role, moves in ACTIONS.items()}
    exact(totals, dict(boss=89611, elite=9175, mini_boss=17121), "role totals")


# The roster admits 23 small, 27 medium and 22 large links (both
# three and four rooms). Large layouts also reject a combined role excess.
LINKS = 27
LAYOUTS = (23, LINKS, 22, 22)
BAD_LAYOUTS = 4*LINKS - sum(LAYOUTS)
REJECTED = BAD_LAYOUTS + 3*sum(LAYOUTS) + sum(LAYOUTS[2:]) + (4+3+3+2)
CUTOFFS = 2 * 2 * sum(range(2, 6))  # Both sides, recipe and gear, each automatic count.
# One all-known row, 74 distinct seeds and all legal elite/mini pairs
# per automatic count. The separate knowledge sweep has 251 link/mask
# pairs at 11 seeds. Four extra bags per layout and per link.
CHESTS = sum(n * (rooms+1) * (1 + 74 + pairs)
             for rooms, (n, pairs) in enumerate(zip(LAYOUTS, (5, 11, 31, 41)), 1))
CHESTS += 251*11 + 4*(sum(LAYOUTS) + LINKS) + CUTOFFS


# Every remote zone has a fresh fight and a weathered mini-boss fight.
# The lifecycle cases and the two XP windows, wide room and intact loss
# add 18, 6 and 2 attempts in zones 2, 3 and 4 respectively.
ZONES = dict.fromkeys(("2", "3", "4", "5", "6", "8", "9", "10"), 2)
for zone, extra in (("2", 18), ("3", 6), ("4", 2)):
    ZONES[zone] += extra
REMOTE = len(ZONES)
ATTEMPTS = sum(ZONES.values())
ACCEPTED = {"world-room": ATTEMPTS, "abandon-world": 4, "recover": 1}
REFUSED = dict(STALE_FORM=13+2*REMOTE, NOT_FOUND=10+REMOTE, SITE_DECAYED=2, INSUFFICIENT_TURNS=3,
               IS_RECOVERING=1, WRONG_ZONE=3, NO_HP=1)
LOSSES = dict(clean_escape=1, wounded_escape=3, knockout=3)


# Pin the service transcripts independently of the manifest's raw file
# hashes. Arena and advancement have no comparison flag in their output.
EXPECTED = {
    "arena_replay": dict(
        revision=REVISION, variants=VARIANTS, masks=16, sizes=SIZES, rooms=sum(SIZES), rejected=3+5+10,
        rounds=82111, draws=309218,
        counts=dict(cleared=493, defeated=sum(SIZES)-493, partialDefeats=1029, survivingAtLimit=1, zeroHpWins=1,
                    exhausted=1325, defences=6029, cascades=4299, cascadeHits=2634, effectTicks=5368,
                    playerHits=28900, mobHits=97313),
        input_sha256="1b3594c693fb5ad80001650b90a06ceb01389fb6f3475ecbc7bd8f969431fd63",
        output_sha256="4e6a521926f243be2dcefb99bf2293b01fe43d18b4eea14eadc0a910f139db53"),
    "vault_replay": dict(
        revision=REVISION, smoke=False, compared=True, rows=CHESTS+REJECTED, links=LINKS,
        layouts=sum(LAYOUTS), rejected=REJECTED, recipes=36, gear=36, items=48, cutoffs=CUTOFFS,
        paired=LINKS-2, merges=sum(LAYOUTS)+LINKS, gearOverflow=96, phaseRepeats=285,
        input_sha256="25515b2284307e282354c51888fe98f171fafebe8b66220fe25965f9384aab39",
        output_sha256="276be6fb82ed213a0a6fda9200b4860d8cd8b8313f6fd32cc5725e0d015581a9"),
    "advance_replay": dict(
        revision=REVISION, rows=1921,
        # A row counts once per defeated role present, even after a retry.
        coverage=dict(partial=475, retry=761, expired=164, completed=231, fourClears=32,
                      defeatedElite=971, defeatedMini=791, skipped=197),
        input_sha256="0f3846481eeb79b3822dec50f5a1c9236ceccc98a941a8d6d0d8de19dee9bea9",
        output_sha256="2fc8f2e56d935717859d0129c6b4efb14b23bbc2de394fbceef1ff9b51ffdfa3"),
    "vault_world": dict(
        revision=REVISION, sample=False, replayed=True, games=16+2*REMOTE+4, restarts=17,
        submissions=sum(ACCEPTED.values())+sum(REFUSED.values()), accepted=ACCEPTED, refused=REFUSED, zones=ZONES,
        rooms={"1": 11+REMOTE, "2": 4, "3": REMOTE, "4": 11},
        partial=sum(LOSSES.values())-2,
        outcomes=dict(**LOSSES, cleared=7, site_cleared=ATTEMPTS-sum(LOSSES.values())-7),
        # These are counts of final receipts, not item quantities or recipe bits.
        rewards=dict(gear=1, recipe=3, merged=26, skipped=13),
        input_sha256="858480365a514680a290a15319b5e6927a043e77aeab16fad0c0582590a081d6",
        output_sha256="3b80f3917198e5287e5165c629cbc11e1ea030c157296558e56268911c784033"),
    "vault_restart": dict(passed=["play_path", "claims", "last_tick", "retries", "invalid"],
                          rejected=5+44+7),
}


def evidence(name, data):
    require(name in EXPECTED and isinstance(data, dict), name)
    expected = EXPECTED[name]
    fields = set(expected)
    if name == "arena_replay":
        fields.add("actions")
    require(data.keys() == fields, f"{name} fields")
    for key, value in expected.items():
        exact(data[key], value, f"{name} {key}")
    if name == "arena_replay":
        arena_actions(data["actions"])


def observations(build):
    recorded.observations(build, HERE, evidence)


def main():
    recorded.report(HERE, __doc__, table, verify_build, observations)


if __name__ == "__main__":
    main()
