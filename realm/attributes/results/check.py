"""Check offline Character evidence and print both HTTP timing distributions."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
REALM = HERE.parents[1]
sys.path.insert(0, str(REALM.parent))
sys.path.insert(0, str(REALM / "checks"))
import attribute_bench
from realm.results import recorded
from realm.field.results.check import read, require
from realm.rooms.results.check import REVISION
from realm.wilds.results.check import exact

MODES = {"allocate": "Allocate", "character": "Character"}
METRICS = {"ready_ns": "Ready", "first_character_ns": "First character response",
           "elapsed_ns": "Process elapsed", "peak_kib": "Server peak"}
PROBES = ("attributes_replay", "duels_replay", "formation_replay", "fortune_replay")
GAMES = ("build_compare", "build_restart")
SOURCE_COUNT = 490
SOURCES = (
    "realm/attributes/CONTRACT.md", "realm/assets.py", "realm/style.css",
    "inventory/pinned.mjs", "measure/combat.mjs", "prefixes/game.mjs", "threat/game.mjs",
    "damage/src/lib.rt", "progression/src/lib.rt", "regen/src/lib.rt",
    *(f"realm/{name}/src/data.rt" for name in ("roster", "relics", "vault")),
    *(f"realm/{name}/src/lib.rt" for name in ("attributes", "fortune", "arena", "frontier", "wilds",
                                             "dens", "rooms", "sitegate", "vault", "roster", "relics",
                                             "kit", "pack", "rest", "save", "trail", "field", "land")),
    *(f"realm/{name.removesuffix('_replay')}/probe/src/main.rt" for name in PROBES),
    *(f"realm/app/src/{name}.rt" for name in ("api", "art", "cargo", "gear", "goods", "hunt", "journal_store",
                                             "journey", "main", "page", "profile", "ruins", "site", "state",
                                             "world", "world_store")),
    *(f"realm/checks/{name}.mjs" for name in (*PROBES, "roster", "relics", "vault")),
    *(f"realm/checks/{name}-reference.mjs" for name in ("attributes", "frontier", "kit", "arena", "fortune", "build")),
    *(f"realm/checks/{name}.py" for name in (*GAMES, "attribute_bench", "bench", "compare", "build_inputs",
                                            "lifecycle", "upgrade", "gear_compare", "gear_restart", "pack_restart",
                                            "world_compare", "world_restart", "vault_bench", "vault_world")),
    *(f"realm/checks/{name}_{role}.py" for name in ("field", "work", "hunt", "journey", "site")
      for role in ("bench", "compare")),
    *(f"realm/checks/{name}_restart.py" for name in ("hunt", "journey", "site")),
)


def validate(run):
    return recorded.validate(run, attribute_bench, MODES, METRICS, "first_character_ns")


def table(first, repeat):
    return recorded.table(first, repeat, validate, MODES, METRICS)


def verify_build(build, verify_sources=False):
    recorded.verify_build(build, verify_sources, SOURCE_COUNT, SOURCES, PROBES, GAMES, separate=True)


# The starter and 26 local guards are outside the original service calls.
GRANTS, REFUSED_SPENDS = 25, 49
PROFILES, LEVELS, MASKS = 25, 100, 16
MAXIMA = PROFILES * MASKS
# HP inputs are 1, 125 and the maximum. The latter two coincide for
# eleven base-vitality profiles with four masks that grant no health.
COMBATANTS = (3 * MAXIMA - 11 * 4) * LEVELS
ORIGINAL = GRANTS + REFUSED_SPENDS + MAXIMA + COMBATANTS
TEMPLATES, PREFIXES = 107, 11
# Each template/prefix pair has three duel cases (hunt, trash, elite)
# and three formation anchors. Duels add 56 fixed cases and 26 invalid rows.
VARIANTS = TEMPLATES * PREFIXES * 3
SIZES = [17, 885, 954, 883, 882]
LUCK_VALUES = 105
ACCEPTED = dict(allocate=43, gather=5, recover=3, rest=19, travel=3)
REFUSALS = dict(FULLY_RESTED=4, INSUFFICIENT_ATTRIBUTE_POINTS=27, INSUFFICIENT_TURNS=3,
                INVALID_ATTRIBUTE=2, INVALID_FORM=4, INVALID_POINTS=1, IS_RECOVERING=2,
                NOT_RECOVERING=2, STALE_FORM=14)

# Pin the full comparisons independently of the build's hashes of the JSON files.
EXPECTED = {
    "attributes_replay": dict(
        revision=REVISION, smoke=False, compared=True, rows=ORIGINAL+27, originalRows=ORIGINAL, localRows=27,
        grants=GRANTS, refused=REFUSED_SPENDS, profiles=PROFILES, levels=LEVELS, masks=MASKS,
        maxima=MAXIMA, combatants=COMBATANTS,
        input_sha256="450c319755c0e41fdaf52c26349fedd7434d376e731d429660d76f18aeb825cf",
        output_sha256="89fcfb99284095499a4ac8c1cd3306e392ef8b8c4ecb002a8075e733fdc75862"),
    "duels_replay": dict(
        revision=REVISION, smoke=False, compared=True, rows=VARIANTS+56+26,
        templates=TEMPLATES, masks=MASKS, prefixes=PREFIXES,
        counts=dict(hunts=1189, trash=1178, elite=1220, victories=2872, defeats=659, draws=56,
                    rounds=59889, rngDraws=349628, physical=23433, magic=7124, criticals=3091,
                    defends=22, invalid=26),
        input_sha256="29716267344040c5c3b811ec84937f8a8644792145b80d27e9f75ff39b20b0c1",
        output_sha256="13a63e05e1c3ceac9bc791ef03ae8a701ea9b630e00e61e859df5bb9f0efa73d"),
    "formation_replay": dict(
        revision=REVISION, smoke=False, compared=True, rooms=sum(SIZES), rejected=21, variants=VARIANTS,
        masks=MASKS, sizes=SIZES, rounds=34469, draws=198477, actions=26,
        counts=dict(clears=769, lethalClears=2, partialLosses=1326, limit=4, exhausted=1416,
                    defended=5612, critical=1167, cascadeHits=4520, dodged=24349, venomTicks=5753),
        input_sha256="0a92c781e3741f9cc532827a7b0959c878ee8c6607755ff52461d8f418e487e6",
        output_sha256="6ee4bd45cdb63bd4e6b9a97be427f74f0632ec552e4b71ccb75b52c2df7d46fa"),
    "fortune_replay": dict(
        revision=REVISION, smoke=False, compared=True, rows=14*LUCK_VALUES+4, luckValues=LUCK_VALUES,
        boundaryPairs=4*LUCK_VALUES, cacheCalls=5*LUCK_VALUES,
        input_sha256="0f60a037e02bdc5329aad86fb036068c5e36492665380fa10c357834634a84d5",
        output_sha256="d13581ef1f28ff4e98d914a1f9e441f61d7f643ebd0272e705375444a56c95c8"),
    "build_compare": dict(
        revision=REVISION, replayed=True, games=23, restarts=23, accepted=ACCEPTED, refused=REFUSALS,
        submissions=sum(ACCEPTED.values())+sum(REFUSALS.values()), turns_spent=8455, points_earned=4,
        points_spent=dict(vitality=507, strength=123, dexterity=102, intelligence=104, luck=106, evasion=110),
        input_sha256="34a9ce4cd056b3f10459f3253cbb75855cbd133afb6153e068344d1ef22b37a5",
        output_sha256="52ac3faf1d4cb1f0c7eac7a4c45a6aedc83834258f87d2869c3b8bb942c01ffe"),
    "build_restart": dict(
        passed=["encounters", "forest", "world", "cache_grades", "last_point", "invalid"], rejected=25+7,
        # Strength, evasion, rounds, remaining HP at the same seed.
        fights=[[0, 0, 13, 112], [60, 0, 1, 123], [60, 9, 1, 125], [60, 10, 1, 125]]),
}


def evidence(name, data):
    require(name in EXPECTED and isinstance(data, dict), name)
    expected = EXPECTED[name]
    require(data.keys() == expected.keys(), f"{name} fields")
    for key, value in expected.items():
        exact(data[key], value, f"{name} {key}")


def observations(build):
    recorded.observations(build, HERE, evidence)


def main():
    recorded.report(HERE, __doc__, table, verify_build, observations)


if __name__ == "__main__":
    main()
