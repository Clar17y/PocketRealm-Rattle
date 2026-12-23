#!/usr/bin/env python3
"""Audit and generate the whole-game surface manifest for the pinned revision.

Reads the pinned Git trees and blobs without executing application code.
The static extractors cover the routing forms inspected in this revision.
"""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import re
import sys
from typing import Any

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from appmap import handlers
from evidence.sources import _git, _regular_files, _blobs, unique_keys

MANIFEST_PATH = HERE / "appmap.json"
README_PATH = HERE / "README.md"

REVISION = "49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31"
APPS_TREE = "ce866964e1a05f96ca050c90c545c6f72b0024c7"
PACKAGES_TREE = "689b438eff99d08f948d2b6f95b3d2f6cdf5e94a"

TEST_SUFFIXES = (".test.ts", ".test.tsx", ".spec.ts", ".spec.tsx")
TEST_SEGMENTS = ("/__tests__/", "/__mocks__/", "/__test__/", "/src/test/")
AMBIENT_SUFFIXES = (".d.ts", ".d.ts.map", ".js", ".js.map")
WEB_PAGE_FILES = ("page.tsx", "layout.tsx", "route.ts", "global-error.tsx", "sw.ts")

SURFACE_KEYS = (
    "api_services",
    "api_routes",
    "api_socket",
    "web_pages",
    "screen_modules",
    "shared",
    "database",
    "engine",
    "unassigned",
)


def classify_paths(paths: list[str]) -> tuple[dict[str, list[str]], dict[str, list[str]]]:
    surfaces: dict[str, list[str]] = {k: [] for k in SURFACE_KEYS}
    excluded: dict[str, list[str]] = {
        "tests": [],
        "ambient_generated": [],
        "non_ts_assets": [],
    }

    for path in sorted(paths):
        if path.endswith(AMBIENT_SUFFIXES):
            excluded["ambient_generated"].append(path)
            continue
        if not path.endswith((".ts", ".tsx")):
            excluded["non_ts_assets"].append(path)
            continue
        if path.endswith(TEST_SUFFIXES) or any(seg in path for seg in TEST_SEGMENTS):
            excluded["tests"].append(path)
            continue

        if path.startswith("apps/api/src/services/"):
            surfaces["api_services"].append(path)
        elif path.startswith("apps/api/src/routes/"):
            surfaces["api_routes"].append(path)
        elif path.startswith("apps/api/src/socket/"):
            surfaces["api_socket"].append(path)
        elif path.startswith("apps/web/src/app/game/screens/"):
            surfaces["screen_modules"].append(path)
        elif path.startswith("apps/web/src/components/screens/"):
            surfaces["screen_modules"].append(path)
        elif path.startswith("apps/web/src/app/") and path.rsplit("/", 1)[-1] in WEB_PAGE_FILES:
            surfaces["web_pages"].append(path)
        elif path.startswith("packages/shared/src/"):
            surfaces["shared"].append(path)
        elif path.startswith(("packages/database/src/", "packages/database/prisma/")):
            surfaces["database"].append(path)
        elif path.startswith("packages/game-engine/src/"):
            surfaces["engine"].append(path)
        else:
            surfaces["unassigned"].append(path)

    return surfaces, excluded


def extract_mounts(app_ts: str, api_routes: list[str]) -> tuple[list[dict[str, str]], list[dict[str, str]]]:
    route_set = set(api_routes)
    imports: dict[str, str] = {}
    for line in app_ts.splitlines():
        m = re.match(r"^import\s+\{\s*(\w+)\s*\}\s+from\s+'(\./routes/[^']+)';", line)
        if m:
            ident, rel = m.groups()
            if ident in imports:
                raise ValueError(f"Duplicate router import {ident}")
            imports[ident] = rel

    mounts: list[dict[str, str]] = []
    ambiguities: list[dict[str, str]] = []
    seen_mounts: set[str] = set()
    resolved_sources: set[str] = set()

    for line in app_ts.splitlines():
        stripped = line.strip()
        m_prefixed = re.match(r"^app\.use\('([^']+)',\s*(\w+)\);$", stripped)
        m_bare = re.match(r"^app\.use\((\w+)\);$", stripped)
        if m_prefixed:
            prefix, ident = m_prefixed.groups()
        elif m_bare:
            ident = m_bare.group(1)
            if ident not in imports:
                continue
            prefix = ""
        else:
            continue

        if ident not in imports:
            raise ValueError(f"Mounted router {ident} has no matching ./routes/* import")
        if prefix in seen_mounts:
            raise ValueError(f"Duplicate mount prefix {prefix!r}")
        seen_mounts.add(prefix)

        rel = imports[ident][len("./routes/"):]
        direct = f"apps/api/src/routes/{rel}.ts"
        index = f"apps/api/src/routes/{rel}/index.ts"
        candidates = [p for p in (direct, index) if p in route_set]
        if not candidates:
            raise ValueError(f"Router {ident} import {imports[ident]} matches no tracked route file")
        if len(candidates) > 1:
            ambiguities.append({
                "kind": "dual_file_and_index",
                "mount": prefix or "/",
                "router": ident,
                "resolved": direct,
                "directory_index": index,
            })
        source = direct if direct in route_set else index
        resolved_sources.add(source)

        if not prefix:
            kind = "unprefixed"
        elif "webhook" in prefix:
            kind = "webhook"
        else:
            kind = "api_v1"

        mounts.append({
            "mount": prefix or "/",
            "kind": kind,
            "router": ident,
            "source": source,
        })

    unused = set(imports) - {m["router"] for m in mounts}
    if unused:
        raise ValueError(f"Unrecognized or missing mounts for {sorted(unused)}")

    # A direct file can still forward to a same-name index.
    for route_path in sorted(route_set):
        if route_path.endswith("/index.ts") and route_path not in resolved_sources:
            ambiguities.append({
                "kind": "index_not_directly_mounted",
                "source": route_path,
            })

    return mounts, ambiguities


def extract_schema(schema_prisma: str) -> tuple[list[str], list[str]]:
    models = re.findall(r"^model\s+(\w+)\s+\{", schema_prisma, re.MULTILINE)
    enums = re.findall(r"^enum\s+(\w+)\s+\{", schema_prisma, re.MULTILINE)
    if len(models) != len(set(models)):
        dups = [k for k, v in Counter(models).items() if v > 1]
        raise ValueError(f"Duplicate Prisma models: {dups}")
    if len(enums) != len(set(enums)):
        dups = [k for k, v in Counter(enums).items() if v > 1]
        raise ValueError(f"Duplicate Prisma enums: {dups}")
    return models, enums


def extract_screen_cases(renderer_tsx: str) -> list[str]:
    cases = re.findall(r"^\s*case\s+'([^']+)':", renderer_tsx, re.MULTILINE)
    if len(cases) != len(set(cases)):
        dups = [k for k, v in Counter(cases).items() if v > 1]
        raise ValueError(f"Duplicate GameScreenRenderer cases: {dups}")
    return cases


# Curated feature-group associations. Every path, mount, model, screen and
# research area link is verified against the automatic inventory and repo disk.
FEATURE_GROUPS: list[dict[str, Any]] = [
    {
        "id": "auth_account",
        "title": "Auth, Account & Session",
        "mounts": ["/api/v1/auth"],
        "screens": ["settings"],
        "web_pages": [
            "apps/web/src/app/login/page.tsx",
            "apps/web/src/app/register/page.tsx",
            "apps/web/src/app/forgot-password/page.tsx",
            "apps/web/src/app/reset-password/page.tsx",
            "apps/web/src/app/verify-email/page.tsx",
        ],
        "services": ["apps/api/src/services/authRouteService.ts", "apps/api/src/services/authService.ts"],
        "models": ["Account", "RefreshToken", "EmailVerificationToken", "PasswordResetToken"],
        "research": [],
    },
    {
        "id": "turns_player_resources",
        "title": "Turns, Player State & Resources",
        "mounts": ["/api/v1/game", "/api/v1/turns", "/api/v1/player", "/api/v1/hp", "/api/v1/resources"],
        "screens": ["home", "rest"],
        "web_pages": ["apps/web/src/app/game/page.tsx"],
        "services": [
            "apps/api/src/services/gameBootstrapService.ts",
            "apps/api/src/services/turnBankService.ts",
            "apps/api/src/services/attributesService.ts",
            "apps/api/src/services/buffService.ts",
            "apps/api/src/services/hpService.ts",
            "apps/api/src/services/resourceService.ts",
        ],
        "models": ["Player", "TurnBank", "PlayerBuff", "ActivityLog"],
        "research": ["../bank/README.md", "../accrual/README.md", "../regen/README.md", "../resources/README.md", "../escape/README.md"],
    },
    {
        "id": "exploration_zones",
        "title": "Exploration, Zones & Travel",
        "mounts": ["/api/v1/exploration", "/api/v1/zones", "/api/v1/events"],
        "screens": ["explore", "zones", "worldEvents"],
        "web_pages": [],
        "services": [
            "apps/api/src/services/activityWorkerClient.ts",
            "apps/api/src/services/zoneRoutesService.ts",
            "apps/api/src/services/zoneExplorationService.ts",
            "apps/api/src/services/worldEventService.ts",
            "apps/api/src/services/eventSchedulerService.ts",
        ],
        "models": ["Zone", "ZoneConnection", "PlayerZoneDiscovery", "PlayerZoneExploration", "WorldEvent", "EncounterSite"],
        "research": ["../exploration/README.md", "../traversal/README.md", "../roles/README.md", "../assignment/README.md", "../chests/README.md", "../roster/README.md", "../spawns/README.md", "../events/README.md"],
    },
    {
        "id": "combat_bestiary_templates",
        "title": "Combat, Bestiary & Templates",
        "mounts": ["/api/v1/combat", "/api/v1/bestiary", "/api/v1/templates"],
        "screens": ["combat", "bestiary", "templates"],
        "web_pages": [],
        "services": [
            "apps/api/src/services/combat/startRouteService.ts",
            "apps/api/src/services/combatLogMapper.ts",
            "apps/api/src/services/encounterSiteCombatService.ts",
            "apps/api/src/services/bestiaryService.ts",
            "apps/api/src/services/combatTemplateService.ts",
        ],
        "models": ["MobTemplate", "PersistedMob", "PlayerBestiary", "PlayerBestiaryPrefix", "CombatTemplate", "CombatTemplateSlot"],
        "research": ["../damage/README.md", "../accuracy/README.md", "../power/README.md", "../curves/README.md", "../actions/README.md", "../participants/README.md", "../healing/README.md", "../battle/README.md", "../bridge/README.md", "../support/README.md", "../prefixes/README.md", "../spellbook/README.md", "../rotation/README.md", "../templates/README.md"],
    },
    {
        "id": "boss_expeditions",
        "title": "Boss Encounters & Guild Expeditions",
        "mounts": ["/api/v1/boss", "/api/v1/expedition"],
        "screens": ["guild", "worldEvents"],
        "web_pages": [],
        "services": [
            "apps/api/src/services/bossEncounterService.ts",
            "apps/api/src/services/expeditionService.ts",
            "apps/api/src/services/expeditionShopService.ts",
            "apps/api/src/services/expeditionLockoutService.ts",
        ],
        "models": ["BossEncounter", "BossParticipant", "PlayerBossRotation", "GuildExpedition", "GuildExpeditionMember", "ExpeditionCooldown"],
        "research": ["../boss/README.md", "../bossround/README.md", "../raid/README.md", "../raidround/README.md", "../threat/README.md", "../rooms/README.md", "../expedition/README.md"],
    },
    {
        "id": "inventory_equipment_economy",
        "title": "Inventory, Equipment, Shop & Vex",
        "mounts": ["/api/v1/inventory", "/api/v1/equipment", "/api/v1/shop", "/api/v1/vex"],
        "screens": ["inventory", "equipment", "vex"],
        "web_pages": [],
        "services": [
            "apps/api/src/services/inventoryService.ts",
            "apps/api/src/services/equipmentService.ts",
            "apps/api/src/services/stashService.ts",
            "apps/api/src/services/sellService.ts",
            "apps/api/src/services/questShopService.ts",
            "apps/api/src/services/vexExchangeService.ts",
        ],
        "models": ["Item", "ItemTemplate", "ItemAugment", "PlayerEquipment", "ShopItem", "PlayerShopPurchase"],
        "research": ["../inventory/README.md", "../sales/README.md"],
    },
    {
        "id": "gathering_crafting_skills",
        "title": "Gathering, Crafting, Forge & Skills",
        "mounts": ["/api/v1/gathering", "/api/v1/crafting", "/api/v1/skillpoints", "/api/v1/training"],
        "screens": ["gathering", "crafting", "forge", "skills", "talentTree", "training"],
        "web_pages": [],
        "services": [
            "apps/api/src/services/gatheringRouteService.ts",
            "apps/api/src/services/crafting/craftRouteService.ts",
            "apps/api/src/services/skillPointService.ts",
            "apps/api/src/services/trainingService.ts",
        ],
        "models": ["ResourceNode", "PlayerResourceNode", "CraftingRecipe", "PlayerRecipe", "PlayerSkill", "SkillPointAllocation"],
        "research": ["../craft/README.md", "../bonuses/README.md", "../rolls/README.md", "../rarity/README.md", "../progression/README.md", "../windows/README.md"],
    },
    {
        "id": "pvp_arena_casino",
        "title": "PvP Arena & Casino",
        "mounts": ["/api/v1/pvp", "/api/v1/casino"],
        "screens": ["arena", "casino"],
        "web_pages": [],
        "services": [
            "apps/api/src/services/pvpService.ts",
            "apps/api/src/services/casinoService.ts",
            "apps/api/src/services/roundTimerRegistry.ts",
        ],
        "models": ["PvpRating", "PvpMatch", "PvpCooldown", "PvpScoutLog", "RouletteRound", "RouletteBet"],
        "research": ["../roulette/README.md", "../bets/README.md", "../duel/README.md"],
    },
    {
        "id": "social_guilds_progression",
        "title": "Guilds, Social, Quests & Rankings",
        "mounts": [
            "/api/v1/guild",
            "/api/v1/chat",
            "/api/v1/friends",
            "/api/v1/quests",
            "/api/v1/achievements",
            "/api/v1/leaderboard",
            "/api/v1/seasons",
            "/api/v1/notifications",
        ],
        "screens": ["guild", "friends", "mail", "quests", "achievements", "leaderboard"],
        "web_pages": ["apps/web/src/app/rankings/page.tsx"],
        "services": [
            "apps/api/src/services/guildService.ts",
            "apps/api/src/services/chatService.ts",
            "apps/api/src/services/friendService.ts",
            "apps/api/src/services/friendMailService.ts",
            "apps/api/src/services/questService.ts",
            "apps/api/src/services/achievementService.ts",
            "apps/api/src/services/leaderboardService.ts",
            "apps/api/src/services/seasonPublicService.ts",
            "apps/api/src/services/pushNotificationService.ts",
        ],
        "models": [
            "Guild", "GuildMember", "GuildUpgrade", "GuildProject", "GuildContract",
            "ChatMessage", "Friendship", "PlayerBlock", "FriendMail",
            "PlayerQuest", "PlayerQuestState", "PlayerAchievement", "PlayerCrown",
            "Season", "SeasonArchive", "HallOfFameEntry", "PushSubscription",
        ],
        "research": ["../resources/README.md"],
    },
    {
        "id": "premium_support_discord_admin",
        "title": "Premium, Support, Discord & Admin",
        "mounts": [
            "/",
            "/api/v1/premium/webhook",
            "/api/v1/premium",
            "/api/v1/support",
            "/api/v1/discord",
            "/api/v1/admin",
        ],
        "screens": ["admin", "settings"],
        "web_pages": ["apps/web/src/app/page.tsx", "apps/web/src/app/wiki/page.tsx"],
        "services": [
            "apps/api/src/services/premiumService.ts",
            "apps/api/src/services/stripeService.ts",
            "apps/api/src/services/supportTicketService.ts",
            "apps/api/src/services/discordAccountLinkService.ts",
            "apps/api/src/services/healthChecks.ts",
            "apps/api/src/services/admin/diagnosticsAdminService.ts",
        ],
        "models": [
            "PremiumPurchase", "SupportTicket", "SupportTicketEvent",
            "DiscordAccountLink", "DiscordLinkCode", "DiscordCommunityProfile",
            "DiscordXpEvent", "DiscordDuel", "ApiLatencySnapshot",
        ],
        "research": [],
    },
]


def build_manifest(game: Path) -> dict[str, Any]:
    for name, expected in (("apps", APPS_TREE), ("packages", PACKAGES_TREE)):
        if _git(game, "rev-parse", f"{REVISION}:{name}").decode().strip() != expected:
            raise ValueError(f"Unexpected {name} tree hash for pinned revision")

    regular = _regular_files(game, REVISION)
    tracked = [p.decode() for p in regular if p.startswith((b"apps/", b"packages/"))]
    surfaces, excluded = classify_paths(tracked)
    names = ["apps/api/src/app.ts", "packages/database/prisma/schema.prisma",
             "apps/web/src/app/game/GameScreenRenderer.tsx", *surfaces["api_routes"]]
    specs = [f"{REVISION}:{path}" for path in names]
    app_ts, schema_prisma, renderer_tsx, *routes = (
        content.decode() for content in _blobs(game, specs, {REVISION: regular}))

    mounts, ambiguities = extract_mounts(app_ts, surfaces["api_routes"])
    models, enums = extract_schema(schema_prisma)
    screen_cases = extract_screen_cases(renderer_tsx)

    route_files = dict(zip(surfaces["api_routes"], routes, strict=True))
    methods = handlers.handlers(route_files, mounts)
    counts = {
        "handlers_total": len(methods),
        "surfaces": {k: len(v) for k, v in surfaces.items()},
        "non_test_ts_total": sum(len(v) for v in surfaces.values()),
        "excluded": {k: len(v) for k, v in excluded.items()},
        "tracked_total": len(tracked),
        "mounts_total": len(mounts),
        "mounts_by_kind": dict(sorted(Counter(m["kind"] for m in mounts).items())),
        "route_ambiguities": len(ambiguities),
        "models_total": len(models),
        "enums_total": len(enums),
        "screen_cases_total": len(screen_cases),
        "wiki_pages_total": sum(1 for p in surfaces["web_pages"] if p.startswith("apps/web/src/app/wiki/")),
    }

    return {
        "revision": REVISION,
        "trees": {"apps": APPS_TREE, "packages": PACKAGES_TREE},
        "counts": counts,
        "mounts": mounts,
        "handlers": methods,
        "route_ambiguities": ambiguities,
        "models": models,
        "enums": enums,
        "screen_cases": screen_cases,
        "surfaces": surfaces,
        "excluded": excluded,
        "feature_groups": FEATURE_GROUPS,
    }


def validate_manifest(data: dict[str, Any]) -> None:
    if data["revision"] != REVISION or data["trees"] != {"apps": APPS_TREE, "packages": PACKAGES_TREE}:
        raise ValueError("Unexpected source revision or trees")
    surfaces = data["surfaces"]
    excluded = data["excluded"]
    counts = data["counts"]

    # 1. Disjointness and duplicate checks across all tracked buckets
    seen: set[str] = set()
    for bucket_name, paths in {**surfaces, **excluded}.items():
        if len(paths) != len(set(paths)):
            raise ValueError(f"Duplicate paths in {bucket_name}")
        for p in paths:
            if p in seen:
                raise ValueError(f"Path {p} appears in multiple buckets")
            seen.add(p)

    # 2. Count integrity
    for k in SURFACE_KEYS:
        if counts["surfaces"][k] != len(surfaces[k]):
            raise ValueError(f"Count mismatch for surfaces.{k}")
    if counts["non_test_ts_total"] != sum(len(v) for v in surfaces.values()):
        raise ValueError("Count mismatch for non_test_ts_total")
    for k in ("tests", "ambient_generated", "non_ts_assets"):
        if counts["excluded"][k] != len(excluded[k]):
            raise ValueError(f"Count mismatch for excluded.{k}")
    if counts["tracked_total"] != len(seen):
        raise ValueError("Count mismatch for tracked_total")
    if counts["mounts_total"] != len(data["mounts"]):
        raise ValueError("Count mismatch for mounts_total")
    if counts["models_total"] != len(data["models"]):
        raise ValueError("Count mismatch for models_total")
    if counts["enums_total"] != len(data["enums"]):
        raise ValueError("Count mismatch for enums_total")
    if counts["screen_cases_total"] != len(data["screen_cases"]):
        raise ValueError("Count mismatch for screen_cases_total")

    if classify_paths(list(seen)) != (surfaces, excluded):
        raise ValueError("File classified in the wrong group")
    for key in ("models", "enums", "screen_cases"):
        if len(set(data[key])) != len(data[key]):
            raise ValueError(f"Repeated {key}")
    if (counts["mounts_by_kind"] != Counter(m["kind"] for m in data["mounts"])
            or counts["route_ambiguities"] != len(data["route_ambiguities"])
            or counts["handlers_total"] != len(data["handlers"])
            or counts["wiki_pages_total"] != sum("/wiki/" in p for p in surfaces["web_pages"])):
        raise ValueError("Inconsistent breakdown")

    # 3. Mounts and models integrity
    mount_prefixes = [m["mount"] for m in data["mounts"]]
    if len(mount_prefixes) != len(set(mount_prefixes)):
        raise ValueError("Duplicate mount prefixes in manifest")
    route_set = set(surfaces["api_routes"])
    for m in data["mounts"]:
        if m["source"] not in route_set:
            raise ValueError(f"Mount {m['mount']} references missing route file {m['source']}")

    # 4. Curated feature-group integrity
    mount_set = set(mount_prefixes)
    screen_set = set(data["screen_cases"])
    page_set = set(surfaces["web_pages"])
    svc_set = set(surfaces["api_services"])
    model_set = set(data["models"])

    covered_mounts: set[str] = set()
    covered_screens: set[str] = set()
    for group in data["feature_groups"]:
        for m in group["mounts"]:
            if m not in mount_set:
                raise ValueError(f"Feature group {group['id']} references unknown mount {m}")
            covered_mounts.add(m)
        for s in group["screens"]:
            if s not in screen_set:
                raise ValueError(f"Feature group {group['id']} references unknown screen {s}")
            covered_screens.add(s)
        for wp in group["web_pages"]:
            if wp not in page_set:
                raise ValueError(f"Feature group {group['id']} references unknown web page {wp}")
        for svc in group["services"]:
            if svc not in svc_set:
                raise ValueError(f"Feature group {group['id']} references unknown service {svc}")
        for mod in group["models"]:
            if mod not in model_set:
                raise ValueError(f"Feature group {group['id']} references unknown model {mod}")
        for rel in group["research"]:
            target = (HERE / rel).resolve()
            if not target.is_file():
                raise ValueError(f"Feature group {group['id']} references missing research {rel}")

    if covered_mounts != mount_set:
        raise ValueError(f"Uncovered mounts in feature_groups: {sorted(mount_set - covered_mounts)}")
    if covered_screens != screen_set:
        raise ValueError(f"Uncovered screens in feature_groups: {sorted(screen_set - covered_screens)}")


    if data["feature_groups"] != FEATURE_GROUPS:
        raise ValueError("Curated feature groups have drifted")


def validate_readme(data: dict[str, Any], readme_path: Path = README_PATH) -> None:
    if not readme_path.is_file():
        raise ValueError("Missing appmap/README.md")
    text = readme_path.read_text(encoding="utf-8")
    if data["revision"] not in text:
        raise ValueError("README.md does not reference the pinned revision")
    for link in re.findall(r"\]\((?!https://)([^)#]+)", text):
        if not (HERE / link).resolve().exists():
            raise ValueError(f"Broken relative link in README.md: {link}")
    # Match the exact summary label. Digits alone also occur in commit IDs.
    counts = data["counts"]
    for label, num in (
        ("non-test TypeScript/TSX files", counts["non_test_ts_total"]),
        ("mounted route families", counts["mounts_total"]),
        ("Prisma models", counts["models_total"]),
        ("screen dispatch cases", counts["screen_cases_total"]),
        ("method and path pairs", counts["handlers_total"]),
    ):
        if f"**{num}** {label}" not in text:
            raise ValueError(f"README.md missing count {num} ({label})")
    for group in data["feature_groups"]:
        rows = [row for row in text.splitlines() if row.startswith(f"| {group['title']} |")]
        if len(rows) != 1 or set(re.findall(r"\]\((\.\./[^)]+)\)", rows[0])) != set(group["research"]):
            raise ValueError(f"Stale feature links for {group['title']}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game", type=Path, help="Path to separate PocketRealm git checkout")
    parser.add_argument("--write", action="store_true", help="Regenerate appmap/appmap.json from --game")
    args = parser.parse_args(argv)

    if args.write and not args.game:
        parser.error("--write requires --game PATH")

    if args.game:
        live = build_manifest(args.game)
        content = (json.dumps(live, indent=2) + "\n").encode("utf-8")
        if args.write:
            MANIFEST_PATH.write_bytes(content)
        elif not MANIFEST_PATH.is_file() or MANIFEST_PATH.read_bytes() != content:
            raise SystemExit("Recorded appmap/appmap.json differs from the pinned game tree")

    if not MANIFEST_PATH.is_file():
        raise SystemExit("Missing appmap/appmap.json")

    data = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"), object_pairs_hook=unique_keys)
    validate_manifest(data)
    index = HERE / "HANDLERS.md"
    expected = handlers.render(data).encode()
    if args.write:
        index.write_bytes(expected)
    elif index.read_bytes() != expected:
        raise ValueError("Stale handler index")
    validate_readme(data)

    c = data["counts"]
    print(
        f"appmap OK: {c['tracked_total']} tracked ({c['non_test_ts_total']} non-test TS/TSX), "
        f"{c['mounts_total']} mounts, {c['handlers_total']} handlers, "
        f"{c['models_total']} models, {c['screen_cases_total']} screens"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
