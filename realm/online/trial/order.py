"""Run with try order.py ./online against the disposable database."""
import sys
from pathlib import Path

from bootstrap import recording, until
from check import player, server, sql, token
from rows import load, tables
from goods import seed_workshop
from hero import NOW, read


def order(value, keys):
    assert list(value) == keys.split(), (list(value), keys)


def verify(s, who):
    original = (
        "id username accountId seasonId createdAt lastActiveAt characterXp characterLevel attributePoints attributes tutorialStep "
        "combatLogSpeedMs explorationSpeedMs autoSkipKnownCombat defaultExploreTurns quickRestHealPercent defaultRefiningMax "
        "lowHpWarning confirmRarity lootRevealRarity forgeConfirmRarity showNpcDialogue showItemFlavourText showBestiaryLore "
        "activeTitle gold homeTownId activeEncounterSiteId notifyPvpAttack notifyPvpScout notifyBossAppeared notifyBossKilled "
        "notifyTurnBankFull notifyExpeditionStarted notifyExpeditionFinished account email role emailVerified isPremium "
        "premiumExpiresAt activeTitleStyle"
    )
    page = read(s, who, "player")["player"]
    order(page, original)
    preview = read(s, who, "hp/rest/estimate?turns=10")
    order(preview, "isRecovering currentHp maxHp healPerTurn turnsRequested effectiveTurns turnsNeeded healAmount resultingHp taxRate")
    resources = read(s, who, "resources")
    for key in ("mana", "stamina"):
        order(resources[key], "current max regenPerRound regenPerSecond restHealPerTurn")
    order(read(s, who, "player/skills")["skills"][0], "id skillType level xp dailyXpGained lastXpResetAt")
    bootstrap = read(s, who, "game/bootstrap")
    order(bootstrap["player"]["player"], original)
    order(bootstrap["player"]["player"]["attributes"], "vitality strength dexterity intelligence luck evasion")
    for points in (read(s, who, "skillpoints"), bootstrap["skillPoints"]):
        nodes = [node for tree in points["trees"].values() for node in tree]
        for node in nodes:
            keys = "id tree tier name description pointCost skillLevelGate prerequisites unlocksAction passiveBonus"
            order(node, " ".join(k for k in keys.split() if k in node))
        bonuses = [node["passiveBonus"] for node in nodes if "passiveBonus" in node]
        assert any("isPercent" in bonus for bonus in bonuses)
        for bonus in bonuses:
            order(bonus, "stat value isPercent description" if "isPercent" in bonus else "stat value description")
    crafting = bootstrap["crafting"]
    order(crafting, "recipes zoneCraftingLevel zoneName")
    recipe = crafting["recipes"][0]
    order(recipe, "id skillType requiredLevel resultTemplate isAdvanced isDiscovered discoveryHint soulbound mobFamilyId "
          "turnCost materials materialTemplates xpReward")
    order(recipe["materials"][0], "templateId quantity")
    template = next(t for t in bootstrap["templates"]["templates"] if t["id"] == "order-plan")
    order(template, "id playerId name isActive slots createdAt updatedAt")
    order(template["slots"][0], "id sortOrder actionId")
    print("ok website profile, skill, recovery and bootstrap key order")


def aligned_accounts(players):
    # fixtures.mjs uses matching account and player IDs for the older spar route.
    changes = []
    for key in ("a", "b"):
        actor = players["users"][key]
        for entry in players["setup"]:
            table = entry["table"]
            if table not in ("accounts", "players"):
                continue
            field = "id" if table == "accounts" else "account_id"
            row = entry["after"]
            if row[field] == actor["accountId"]:
                changes.append({"table": table, "before": row, "after": {**row, field: actor["id"]}})
        actor["accountId"] = actor["id"]
    return changes


def objects(value, path):
    values = [value]
    for key in path.split(".") if path else ():
        values = [item for obj in values for item in (obj[key] if isinstance(obj[key], list) else [obj[key]])]
    return [list(obj) for obj in values]


def recorded(program):
    """Restore a step, keeping the original request seed and the original JSON member order."""
    names = tables()
    cases = [
        ("admin", "admin-player-level", ""),
        ("admin", "admin-player-xp", ""),
        ("admin", "admin-player-attributes", ""),
        ("admin", "admin-set-skill-levels", ""),
        ("admin", "admin-premium-grant", "purchase.metadata"),
        ("admin", "admin-encounter-spawn-success", "site.mobs.mobs"),
        ("admin", "admin-analytics-latency-default", "series"),
        ("boss", "boss-get-defeated-participant-a", "encounter.roundSummaries"),
        ("conquest", "clear-room-1", "roundLogs.phases.mobActions.targets"),
        ("pvp", "challenge-a-vs-b", "combat combat.log"),
        ("spar", "fight", "combat combat.log"),
        ("questing", "craft-swords-1", ""),
        ("player", "skillpoints-allocate-t1", "trees.melee"),
        ("inventory", "equip-sword", "stateUpdates.equipment"),
    ]
    for suite, name, paths in cases:
        changes, step = until(suite, name)
        players = recording("players")
        if suite == "spar":
            changes = aligned_accounts(players) + changes
        load(names, changes)
        request, = step["requests"]
        actor = players["users"][request["who"]]
        who = actor["id"]
        with server(program) as s:
            s.tokens[who] = token(who, accountId=actor["accountId"], username=actor["username"], role=actor["role"])
            status, actual, _ = s.ask(request["method"], request["url"], who, request.get("body"), headers=request["headers"])
        assert status == step["responses"][0]["status"] == 200, (name, status)
        for path in paths.split() or [""]:
            expected = objects(step["responses"][0]["json"], path)
            if path == "stateUpdates.equipment":
                # The website sees alphabetical map keys. The recording used a different physical row order.
                expected = [sorted(expected[0])]
            got = objects(actual, path)
            assert expected and got == expected, (name, path, got[:1], expected[:1])
        print("ok order", name, flush=True)


if __name__ == "__main__":
    who = player(608)
    seed_workshop(who)
    sql(f"""UPDATE players SET current_hp=12,last_hp_regen_at={NOW} WHERE id='{who}';
        INSERT INTO combat_templates(id,player_id,name,is_active,updated_at) VALUES ('order-plan','{who}','Plan',false,now());
        INSERT INTO combat_template_slots(id,template_id,sort_order,action_id) VALUES ('slot','order-plan',1,'defend');""")
    program = str(Path(sys.argv[1]).absolute().with_name("standstill"))
    with server(program) as s:
        verify(s, who)
    recorded(program)
