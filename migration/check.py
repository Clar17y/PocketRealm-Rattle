"""Render or audit the mapping of pinned public names to bounded experiments."""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent

# One row per group with the same evidence and limitation. A helper called
# inside a replay does not automatically earn its own coverage entry.
GROUPS = [
    ("Bounded", ".", "spendTurns",
     "Positive u32 cost and u32 displayed balance."),
    ("Bounded", "regen", "calculateCurrentTurns calculateTimeToCapMs",
     "Two fixed tiers, elapsed whole seconds, bounded clocks and hundredths."),
    ("Bounded", "bank", "calculateTurnProgress",
     "Raw fractional carry in successful write proposals, including a newly full bank. See also [signed-time progress](../accrual/README.md)."),
    ("Bounded", "raidround", "resolveRaidRound",
     "Ordered rounds for 1–8 players and 1–8 ordinary enemies with one slot each and a 0.5 hit chance. Eight player choices, two enemy attacks, one-round effects and shared draws. [Potion fallback](../support/results/REPORT.md) is separate replay evidence."),
    ("Bounded", "inventory", "getBackpackSlots getInventoryCapacity",
     "Resolved tier, rarity, belt bonus and entitlement. Slot counting is external."),
    ("Bounded", "sales", "calculateSellPrice",
     "Item value, rarity and durability in the sale contract."),
    ("Bounded", "resources",
     "calculateCurrentHp calculateHealPerTurn calculateMaxHp calculateRecoveryCost "
     "calculateRecoveryExitHp calculateRegenPerSecond calculateRestHealing",
     "HP rate, bounded clock, recovery and rest arithmetic."),
    ("Bounded", "resources",
     "calculateCurrentMana calculateManaRegenPerRound calculateManaRegenPerSecond "
     "calculateManaRestHealPerTurn calculateManaRestHealing calculateMaxMana",
     "Mana pool and rest with rates derived from the declared levels."),
    ("Bounded", "resources",
     "calculateCurrentStamina calculateMaxStamina calculateStaminaRegenPerRound "
     "calculateStaminaRegenPerSecond calculateStaminaRestHealPerTurn calculateStaminaRestHealing",
     "Stamina pool and rest with floored average level."),
    ("Bounded", "progression",
     "applyXpGain calculateCharacterXpGain calculateEfficiency characterLevelFromXp "
     "getWindowCap getWindowIndex levelFromXp shouldResetWindowCap xpForLevel xpToNextLevel",
     "Resolved categories, local hour, elapsed reset and grant fields. Derived flags are checked in the fixture."),
    ("Bounded", "rolls", "calculateGemCritChance rollGemCrit rollGemCritBatch",
     "Resolved luck, fixed entitlement factors and complete random inputs."),
    ("Bounded", "rolls", "calculateCritChance calculateRareCraftChance calculateEpicCraftChance",
     "Signed level gap and bounded integer luck."),
    ("Bounded", "craft", "calculateCraftingCrit",
     "Multiplier precedence, eligibility, three chances, first bonus and generated draw cursor. The caller marks finite supplied fields."),
    ("Bounded", "bonuses", "getEligibleBonusStats rollBonusStat",
     "Ordered eligibility, selected key and per-pick amount rules for normalized bases and complete roll pairs."),
    ("Bounded", "craft", "rollBonusStatsForRarity",
     "All four ordered pick records, generated draw count and twelve totals from item bases and partially supplied tapes. JavaScript object and null decoding remain external."),
    ("Bounded", "rarity",
     "calculateCraftingTurnDiscount calculateDropRarityWeights calculateForgeUpgradeSuccessChance "
     "getBonusSlotCount getForgeRerollCost getForgeUpgradeCost getNextRarity rarityFromBonusSlotCount "
     "rollDropRarity rollForgeUpgradeSuccess rollRarityByWeights",
     "Rank tables, price and success arithmetic, resolved multipliers and nonnegative weights."),
    ("Bounded", "escape", "calculateFleeChance determineFleeOutcome calculateFleeResult",
     "PvE escape, bounded HP and gold, recorded roll and helper trace. The PvP path differs."),
    ("Bounded", "escape", "calculatePersistedMobHp",
     "Bounded damage and read times, fractional minutes and HP cap."),
    ("Bounded", "escape", "calculateContributionScore",
     "Four u32 counts, preserving binary64 operation order. Excludes distribution of loot."),
    ("Bounded", "events", "applyMobEventModifiers computeResourceYieldMultiplier computeEventTurnCost",
     "Resolved mob stats, ordered yield effects encoded as integer percentages 0–1,000, and turn costs. Object identity and service calls are replayed separately."),
    ("Bounded", "chests", "getChestAdvancedItemChanceForRoomCount getChestMaterialRollRangeForEncounterSize getChestMaterialRollRangeForRoomCount getChestRarityForEncounterSize getChestRarityForRoomCount getChestRecipeChanceForEncounterSize getChestRecipeChanceForRoomCount getUpgradedChestSize rollChestMaterialRolls rollChestMaterialRollsByRoomCount rollEncounterChestRecipeDrop",
     "Legacy and room-based tables, bounded callback values and recorded counts. Actual loot granting is excluded."),
    ("Bounded", "roles", "generateRoomAssignments",
     "Three fixed size definitions and recorded draws below one."),
    ("Bounded", "roles", "rollNormalExplorationMobRole",
     "Default 0.05 elite chance and one recorded draw below one."),
    ("Bounded", "threat", "initThreatTable addDamageThreat addHealThreat applyTaunt getSingleTarget tickTaunts",
     "Zero initialization, first-match updates, half-unit threat, stable live targets and timer expiry. Table assembly and service persistence are outside the proof."),
    ("Bounded", "actions", "evaluateCondition",
     "Eight condition types, actor and name flags, bounded resource values and integer thresholds."),
    ("Bounded", "actions", "isStatDebuff isMagicDot",
     "Actor match, modifier sign, potion sickness, nonnegative periodic damage and magic type."),
    ("Bounded", "actions", "resolveAction resolveInteraction",
     "Resolved slot descriptors and condition values, default defend fallback, symmetric hit and multiplier fields."),
    ("Bounded", "actions", "applyResourceCosts",
     "Individual integral current and cost, binary64 regeneration and unconditional round increment."),
    ("Bounded", "damage", "resolveScalingStat resolveActionDamageStats buildPlayerCombatStats mobToCombatantStats",
     "Encoded styles, equipment, attributes and optional HP overrides. The caller resolves strings and defaults."),
    ("Bounded", "damage", "rollD20 rollDamage rollInitiative isCriticalHit",
     "Recorded uniform draws, inclusive ranges, speed and the strict bonus-adjusted critical cutoff."),
    ("Bounded", "damage", "calculateAvoidScore calculateDefenceReduction applyDefenceReduction calculateFinalDamage",
     "Finite scores, rolls and bonuses, critical scaling and mitigation floors, with multiplier bits. The adapter normalizes signed zero defence."),
    ("Bounded", "accuracy", "guaranteedHitResult",
     "Guaranteed result with finite normalized scores, chance one and zero roll."),
    ("Bounded", "accuracy", "clamp randomUnit",
     "Finite limits, normalized zero and an explicit presence flag. The caller classifies missing or nonfinite values and supplies generated draws."),
    ("Bounded", "curves", "calculateHitChance resolveHitCheck",
     "Complete numerical breakdown, optional draw, consumption and decision through the [power graph](../power/README.md). Tested on pinned Linux. Earlier [built-in differences](../accuracy/README.md) remain."),
    ("Bounded", "exploration", "getScaledZoneExitChance",
     "Quadratic scaling above 50% progress with no final upper cap."),
    ("Bounded", "exploration", "validateExplorationTurns",
     "Inclusive 100–2,500 bounds and ordered reasons. The caller supplies the integer flag."),
    ("Bounded", "traversal", "simulateExploration",
     "Ordered masks for the full tape, draw count and continuing flags with resolved options and up to 2,500 turns. Object translation is replay evidence."),
    ("Bounded", "traversal", "simulateTravelAmbushes",
     "Entire travel mask list in order and exact draw count for 0–2,500 turns. Each position represents one travel turn."),
    ("Bounded", "curves", "estimateExploration cumulativeProbability",
     "One checked composition from numeric options to all five probabilities and both expectations. Includes active power and early returns. JavaScript decoding and [simulations](../exploration/README.md) are separate."),
    ("Bounded", "spawns", "selectTierWithBleedthrough",
     "Ordered cutoffs, asymmetric overflow and draw cost. The caller supplies the lowest and highest configured tier numbers."),
    ("Bounded", "prefixes", "rollMobPrefix",
     "One recorded draw, the pinned weight table, strict boundaries and last-prefix fallback."),
    ("Bounded", "spellbook", "applyMobPrefix",
     "Stats and the complete ordered spell list for a resolved prefix and up to 128 base spells. The caller normalizes invalid rounds and restores objects by source index."),
    ("Bounded", "prefixes", "generatePrefixSpells",
     "Count, damage and position for each requested spell through round 100. Action names and list creation are outside the numerical proof."),
    ("Bounded", "prefixes", "buildEncounterRaidMob",
     "Numeric combat fields and optional critical values. The fixture checks IDs, role, template identity and initial effects."),
    ("Bounded", "rotation", "mobToTemplate",
     "Entire ordered rotation for up to 128 spells across two lists, ASCII identifiers and up to 256 rounds. The caller renders slot IDs."),
    ("Bounded", "rotation", "buildMobActionDefinitions",
     "First key and last definition for every source, including unused rounds and collisions. The caller supplies the first effect and keeps static base definitions."),
    ("Bounded", "rotation", "mobToTemplateCombatant",
     "Identity handles, HP overrides, stats, infinite resource words, dynamic definitions and all slots. The caller reconstructs strings and game objects."),
    ("Bounded", "roulette", "generateSpinResult",
     "One recorded binary64 draw, rounded product with 37 and integer slot."),
    ("Bounded", "roulette", "getNumberColor",
     "Green zero and the red or black partitions of slots 1–36."),
    ("Bounded", "roulette", "calculatePayout",
     "Gross amount on accepted virtual wagers. Includes the original stake."),
    ("Bounded", "roulette", "isWinningBet",
     "Membership on valid decoded selections with a supplied result from zero through 36."),
    ("Bounded", "accrual", "calculateAccruedTurns",
     "Signed elapsed milliseconds through the declared year boundary, binary64 rate conversion and exact whole credit or debt."),
    ("Bounded", "accrual", "isValidTurnAmount",
     "Finite binary64 amounts and inclusive bounds including fractional and inverted endpoints."),
    ("Bounded", "bossround", "resolveBossRound",
     "Whole party transitions including targets, ordered healing, buffs, threat, costs and five callback counts. One to eight players, one slot each, 14 choices, nine replies and a 0.5 hit chance."),
    ("Bounded", "battle", "runTemplateCombat",
     "Complete numerical traces through knockout or 100 rounds, including effect order, draw use and final balances. Two fixed slots, 15 choices, a 0.5 hit chance and empty inventory."),
    ("Bounded", "participants", "resolveParticipantActions",
     "Complete ordered updates to seven fields for up to 32 participants using encoded slots, effects and interned action handles. Definition lookup and object identity are replay evidence."),
    ("Bounded", "participants", "DEFEND_FALLBACK",
     "All 112 ASCII bytes across six fields, both zero costs and the exact binary64 damage reduction. Shared object identity is observed in the game."),
    ("Bounded", "healing", "resolveSupportiveActions",
     "Ordered updates for up to 4,096 actors, including prior targets, current HP, signed healing and half-point threat. Caller supplies player indices and threat membership."),
    ("Bounded", "assignment", "assignEncounterRolesToRooms",
     "All ordered role codes, section counts and draws for up to four rooms and twenty mobs, including custom chances. The caller groups positions by ascending room ID."),
    ("Bounded", "roster", "filterAndWeightMobsByTier",
     "Full ordered positions and binary64 weights for up to 4,096 mobs and 64 configured keys, plus the travel pick and original fallback position. Object copying and identity are replay evidence."),
    ("Bounded", "windows", "getWindowsPerDay",
     "Two 12-hour windows per day, category caps, complete ordered reset and XP credit traces for two skills with shared boost uses. The service split is observed."),
    ("Bounded", "bets", "validateBet",
     "All validation reasons from kind code, raw binary64 amount and up to 32 UTF-16 units, including numeric token conversion, layout and precedence. The HTTP string field itself has no length limit."),
    ("Bounded", "rooms", "generateExpeditionRooms",
     "Complete ordered room and member records, initial HP, template handles, event flag and draw use for the three pinned compositions. Service eligibility and reconstruction of game objects remain outside the proof."),
]


def mapping(exports):
    evidence = {}
    for state, area, group, scope in GROUPS:
        if state not in {"Bounded", "Partial", "Observed"} or not group.split() or not scope:
            raise ValueError(f"Incomplete or unknown evidence group for {area}")
        path = ROOT / area
        for file in ("CONTRACT.md", "specs/Lib.antt", "src/lib.rt", "README.md"):
            if not (path / file).is_file():
                raise ValueError(f"Missing evidence file {area}/{file}")
        for name in group.split():
            if name in evidence or name not in exports:
                raise ValueError(f"Duplicate or unknown public name {name}")
            evidence[name] = state, area, scope
    return evidence


def render(data):
    exports = {entry["name"]: entry for entry in data["exports"]}
    if len(exports) != len(data["exports"]):
        raise ValueError("Duplicate public name")
    mapped = mapping(exports)
    modules = defaultdict(list)
    counts = Counter()
    for name, entry in exports.items():
        if entry["module"] not in data["files"]:
            raise ValueError(f"Missing source module for {name}")
        state, area, scope = mapped.get(name, ("Open", None, ""))
        counts[state] += 1
        modules[entry["module"]].append((name, state, area, scope))
    prefix = f"https://github.com/Clar17y/PocketRealm/blob/{data['revision']}/packages/game-engine/src"
    rows = [
        "# Game engine migration ledger", "",
        f"The pinned [entry point]({prefix}/index.ts) exposes **{len(exports)} runtime names** "
        f"through {len(modules)} modules. The tree contains {len(data['files'])} non-test TypeScript files "
        "including the entry point and internal helpers.", "",
        "| Evidence | Names | Meaning |", "|---|---:|---|",
        f"| Bounded | {counts['Bounded']} | A checked rule covers the stated numerical behavior on a declared domain. |",
        f"| Partial | {counts['Partial']} | A specific output, configuration or component is checked. Composition or other behavior remains open. |",
        f"| Observed | {counts['Observed']} | A fixture checks behavior without a separate numeric proof. |",
        f"| Open | {counts['Open']} | No dedicated port is recorded for this name. |", "",
        "These counts track names, which vary greatly in complexity. They cannot measure the percentage "
        "of the application migrated. No entry certifies production replacement, storage, route validation "
        "or equivalence to all TypeScript inputs. Each experiment links to its own bounds, replays and exclusions.", "",
        "The [inventory](engine.json) includes constants and re-exports, and excludes type-only declarations. "
        "Service work such as [conditional writes](../bank/README.md), [FIFO consumption](../inventory/README.md) "
        "and [guild tax](../resources/README.md) adds evidence outside the exported engine surface. "
        "It creates no extra names here.", "",
        "## Evidence by module", "",
        "| Source module | Evidence | Public names | Scope |", "|---|---|---|---|",
    ]
    for module, entries in sorted(modules.items()):
        grouped = defaultdict(list)
        for name, state, area, scope in entries:
            grouped[state, area, scope].append(name)
        for (state, area, scope), names in grouped.items():
            target = "../README.md" if area == "." else f"../{area}/README.md"
            label = f"[{state}]({target})" if area else state
            public = ", ".join(f"`{name}`" for name in sorted(names))
            rows.append(f"| [{module}]({prefix}/{module}) | {label} | {public} | {scope or '—'} |")
    rows.extend([
        "", "## Reproduce and update", "",
        "From the repository root, run `python3 -B scripts/engine_surface.py` with the pinned game in "
        "`game`, or pass `--game PATH`. This checks the recorded source tree and public names from Git "
        "objects without executing the game. The extractor recognizes only the syntax used by this revision. "
        "A different source tree needs a new audit.", "",
        "Run `python3 -B migration/check.py` for the offline consistency check. When adding evidence, update "
        "the groups in [check.py](check.py) and regenerate this page with `python3 -B migration/check.py --write`. "
        "Unmapped names remain open. The check detects stale rendered text, missing linked experiment files "
        "and duplicate or unknown assignments. The mapping itself is a source review judgment. Re-run each "
        "experiment to check its actual proof and replay.",
    ])
    return "\n".join(rows) + "\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    report = render(json.loads((HERE / "engine.json").read_text(encoding="utf-8")))
    path = HERE / "README.md"
    if args.write:
        path.write_bytes(report.encode())
    elif path.read_bytes() != report.encode():
        raise SystemExit("The migration ledger is stale")
    print("\n".join(report.splitlines()[:10]))
