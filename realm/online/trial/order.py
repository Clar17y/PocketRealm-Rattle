"""Run with try order.py ./online against the disposable database."""
import sys
from pathlib import Path

from check import player, server, sql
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


if __name__ == "__main__":
    who = player(608)
    seed_workshop(who)
    sql(f"""UPDATE players SET current_hp=12,last_hp_regen_at={NOW} WHERE id='{who}';
        INSERT INTO combat_templates(id,player_id,name,is_active,updated_at) VALUES ('order-plan','{who}','Plan',false,now());
        INSERT INTO combat_template_slots(id,template_id,sort_order,action_id) VALUES ('slot','order-plan',1,'defend');""")
    with server(str(Path(sys.argv[1]).absolute().with_name("standstill"))) as s:
        verify(s, who)
