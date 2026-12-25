// What the pages about items and crafting have to say. See wiki-reference.mjs.
import assert from 'node:assert/strict';
import {drawing, line, n, pct, shares, table, word, x} from './wiki-reference.mjs';

const services = 'apps/api/src/services/', seeds = 'packages/database/prisma/';
const capital = name => name[0].toUpperCase() + name.slice(1);
const span = (low, high) => low === high ? n(low) : n(low) + '–' + n(high);

export async function goods(o) {
  const {c, e, fact, part, text} = o;
  const {ITEM_RARITY_CONSTANTS:R, CRAFTING_CONSTANTS:C, GATHERING_CONSTANTS:G, GEM_CRIT_CONSTANTS:J, DURABILITY_CONSTANTS:D,
    HIDDEN_CACHE_CONSTANTS:H, INVENTORY_CONSTANTS:I, SELL_CONSTANTS:S, PREMIUM_CONSTANTS:M, WORLD_EVENT_CONSTANTS:W} = c;
  const [{getAllItemTemplates}, {getAllDropTables}, {getAllRecipes}, {getAllResourceNodes}, {IDS}] =
    await Promise.all(['items', 'drops', 'recipes', 'resources', 'ids'].map(f => o.open(seeds + 'seed-data/' + f + '.ts')));
  const items = getAllItemTemplates();
  const order = R.ORDER;
  const champion = M.BONUS_MULTIPLIER;

  const names = {attack:'Attack', rangedPower:'Ranged power', magicPower:'Magic power', critChance:'Critical chance',
    critDamage:'Critical damage', accuracy:'Accuracy', luck:'Luck', armor:'Armour', magicDefence:'Magic Defence',
    dodge:'Dodge', health:'HP', inventorySlots:'Inventory slots'};
  const bonuses = (name, type, slot, stats = {}) => [name, e.getEligibleBonusStats(type, stats, slot).map(s => names[s]).join(', ')];
  const fixed = c.CRIT_STAT_CONSTANTS.FIXED_RANGE_BONUS_STATS;
  // Which Luck each service reads.
  const luck = path => [/attributes\.luck/, /(?:equipStats|equipmentStats)\.luck/].map(p => p.test(text.get(path)) ? 'yes' : 'no');
  const rarity = [
    line('Equipment comes in', word(order.length)),
    line('Five rarities', word(order.length)),
    table(['Rarity', 'Bonus values'], order.map(r => [capital(r), e.getBonusSlotCount(r)])),
    table(['Item', 'Possible bonus values'], [
      bonuses('Melee weapon', 'weapon', 'main_hand', {attack:1}), bonuses('Ranged weapon', 'weapon', 'main_hand', {rangedPower:1}),
      bonuses('Magic weapon', 'weapon', 'main_hand', {magicPower:1}), bonuses('Off hand', 'armor', 'off_hand'),
      ...['head', 'chest', 'legs', 'boots', 'gloves', 'belt', 'ring', 'neck', 'charm', 'backpack'].map(s => bonuses(capital(s), 'armor', s))]),
    line('Most bonuses add', pct(C.MIN_BONUS_PERCENT), pct(C.MAX_BONUS_PERCENT), C.MIN_BONUS_MAGNITUDE, word(Object.keys(fixed).length)),
    table(['Bonus', 'Lowest', 'Highest'], [['Critical chance', fixed.critChance], ['Critical damage', fixed.critDamage]].map(([name, b]) =>
      [name, '+' + pct(b.min), '+' + pct(b.max)])),
    table(['For', 'Attribute', 'Equipment'], [
      ['Rarity from a hidden cache', ...luck(services + 'exploration/startRouteService.ts')],
      ['Critical crafts', ...luck(services + 'crafting/craftRouteService.ts')],
      ['Gems while gathering', ...luck(services + 'gatheringRouteService.ts')],
      ['Forge upgrades', ...luck('apps/api/src/routes/crafting/forge.ts')]]),
  ];

  const title = id => items.find(i => i.id === id).name;
  const cache = part(services + 'cacheLootService.ts', 'rollRarityWithLuck', {HIDDEN_CACHE_CONSTANTS:H});
  const trophies = Object.values(W.BOSS_TROPHY_DROPS).flat().map(t => t.minQty + ' ' + t.maxQty);
  assert.equal(new Set(trophies).size, 1);
  const drops = [
    table(['Item', 'Chance', 'Amount'], getAllDropTables().filter(d => d.mobTemplateId === IDS.mobs.forestRat).map(d =>
      [title(d.itemTemplateId), pct(d.dropChance), span(d.minQuantity, d.maxQuantity)])),
    table(['Luck', ...order.map(capital)], [0, 10, 25, 50, 100].map(points => {
      const found = shares(roll => drawing([roll], () => cache(points)));
      return [points, ...order.map(r => pct(found.get(r), 1))];
    })),
    line('A world boss leaves', ...trophies[0].split(' ')),
  ];

  const [luckPrice, luckTimes, luckUses] = fact(seeds + 'seed.ts', /key: 'forge_luck_scroll'.* cost: (\d+), category: 'upgrade'.* buffValue: ([\d.]+), buffUses: (\d+)/);
  const [guardPrice, guardUses] = fact(seeds + 'seed.ts', /key: 'forge_protection_scroll'.* cost: (\d+), category: 'upgrade'.* buffUses: (\d+)/);
  assert.equal(guardUses, 1);
  const forgeLimit = fact('apps/api/src/routes/crafting/forge.ts', /adjustedChance = Math\.min\((\d+), adjustedChance \* forgeLuckBonus\)/);
  const temper = Array.from(text.get(services + 'vexExchangeDefinitions.ts').matchAll(/type: 'reinforce_durability'.*bonusPercent: ([\d.]+)/g), m => Number(m[1]));
  assert.equal(new Set(temper).size, 1);
  const forge = [
    line('chance = base + Luck', pct(R.FORGE_LUCK_SUCCESS_BONUS_PER_POINT, 1), '+' + pct(R.FORGE_LUCK_SUCCESS_BONUS_CAP)),
    table(['From', 'To', 'Base', 'With the most Luck', 'Turns'], order.slice(0, -1).map(r => [capital(r), capital(e.getNextRarity(r)),
      pct(e.calculateForgeUpgradeSuccessChance(r, 0)), pct(e.calculateForgeUpgradeSuccessChance(r, 1_000_000)), e.getForgeUpgradeCost(r)])),
    table(['Rarity', 'Turns'], order.filter(r => e.getForgeRerollCost(r) !== null).map(r => [capital(r), e.getForgeRerollCost(r)])),
    table(['Levels above the recipe', 'Price of an upgrade'], [0, 1, 2, 3, 4, 5].map(l => [l, pct(e.calculateCraftingTurnDiscount(1000, l, 0) / 1000)])),
    line('The quest shop sells', word(text.get(seeds + 'seed.ts').match(/category: 'upgrade'/g).length)),
    line('Forge Luck Scroll for', luckPrice, luckUses, luckTimes, pct(forgeLimit)),
    line('Forge Protection Scroll for', guardPrice),
    line('In a private group you can trade boss trophies with Vex.', pct(temper[0])),
  ];

  // Repairs one item without a database and tells what its maximum loses.
  const tx = {item:{updateMany:async () => ({count:1})}};
  const repair = part(services + 'repairService.ts', 'repairItemDurability', {DURABILITY_CONSTANTS:D, REPAIR_DECAY:D.REPAIR_MAX_DECAY_BY_RARITY, AppError:Error});
  const losses = new Map();
  for (const r of order) {
    const found = new Map();
    for (let i = 0; i < 60; i++) {
      const {decay} = await repair(tx, {currentDurability:1, maxDurability:100, rarity:r, template:{maxDurability:100}}, () => (i + 0.5) / 60);
      found.set(decay, (found.get(decay) ?? 0) + 1);
    }
    const [least, ...others] = [...found.keys()].sort((a, b) => a - b);
    assert.equal(least, 1);
    for (const other of others) assert.equal(found.get(1), 2 * found.get(other));
    losses.set(r, span(least, others.at(-1) ?? least));
  }
  const sale = (r, current, most) => e.calculateSellPrice({baseSellPrice:1000, rarity:r, currentDurability:current, maxDurability:most}) / 1000;
  assert.equal(sale('common', 500, 1000), 1);
  assert.equal(sale('common', 499, 1000), 0.499);
  const wear = [
    line('Your weapon wears with every hit you land', D.COMBAT_DEGRADATION, D.DEGRADATION_MULTIPLIER.elite),
    line('A warning appears', pct(D.WARNING_THRESHOLD), 0),
    line('A repair restores a piece completely', D.MIN_MAX_DURABILITY),
    table(['Tier', 'Turns', 'Turns when broken'], [1, 2, 3, 4, 5].map(t => [t, c.repairTurnCost(t, false), c.repairTurnCost(t, true)])),
    table(['Rarity', 'Maximum lost by a repair', 'Sale price'], order.map(r => [capital(r), losses.get(r), x(sale(r, null, null))])),
    line('In the lists of possible losses', 1, 'twice'),
    line('Below', pct(S.DURABILITY_PENALTY_THRESHOLD)),
    line('price = price', e.calculateSellPrice({baseSellPrice:1, rarity:'common', currentDurability:1, maxDurability:100})),
  ];

  const capacity = (isChampion, beltSlotBonus = 0) => e.getInventoryCapacity({backpackTier:0, backpackRarity:'common', beltSlotBonus, isChampion});
  const belts = items.filter(i => i.slot === 'belt');
  assert.ok(belts.length);
  // Belts have no slots of their own, so a bonus of this kind is always the least.
  for (const belt of belts) assert.equal(belt.baseStats.inventorySlots, undefined);
  const slot = belt => [0, 0.999].map(roll => e.rollBonusStat(['inventorySlots'], belt.baseStats, {statRoll:0, bonusPercentRoll:roll}).value);
  const slots = new Set(belts.flatMap(slot));
  assert.equal(slots.size, 1);
  const pack = [
    line('slots = ', capacity(false), capacity(true) - capacity(false)),
    table(['Tier', ...order.map(capital)], [1, 2, 3, 4, 5].map(t => [t, ...order.map(r => '+' + n(e.getBackpackSlots(t, r)))])),
    line('Every bonus value of the kind Inventory slots', slots.values().next().value),
    line('Finds that do not fit wait for', I.PENDING_LOOT_TTL_SECONDS / 60),
  ];

  const rule = (name, places, base, level, point, most) => line(name + ' = ', ...[base, level, point, most].map(v => pct(v, places)));
  const craft = (levels, roll) => e.calculateCraftingCrit({skillLevel:levels, requiredLevel:0, luckStat:0, itemType:'weapon', baseStats:{attack:10},
    slot:'main_hand'}, {critRoll:roll, statRoll:0, bonusPercentRoll:0}).rarity;
  const prices = getAllRecipes().map(r => r.turnCost);
  const crafts = [
    rule('critical', 1, C.BASE_CRIT_CHANCE, C.CRIT_CHANCE_PER_LEVEL, C.LUCK_CRIT_BONUS_PER_POINT, C.MAX_CRIT_CHANCE),
    rule('rare or better', 2, C.RARE_CRAFT_BASE_CHANCE, C.RARE_CRAFT_CHANCE_PER_LEVEL, C.RARE_CRAFT_LUCK_BONUS_PER_POINT, C.RARE_CRAFT_MAX_CHANCE),
    rule('epic', 3, C.EPIC_CRAFT_BASE_CHANCE, C.EPIC_CRAFT_CHANCE_PER_LEVEL, C.EPIC_CRAFT_LUCK_BONUS_PER_POINT, C.EPIC_CRAFT_MAX_CHANCE),
    line('One roll decides all three', word(3)),
    table(['Levels above', 'Common', 'Uncommon', 'Rare', 'Epic'], [0, 5, 10, 25, 50].map(levels => {
      const found = shares(roll => craft(levels, roll));
      assert.equal(found.size, 4);
      return [levels, ...order.slice(0, 4).map(r => pct(found.get(r), 2))];
    })),
    line('For a Champion each chance is', champion),
    line('An uncommon craft has', ...['uncommon', 'rare', 'epic'].map(e.getBonusSlotCount)),
    line('Every', fact(services + 'crafting/craftRouteService.ts', /Math\.floor\(\(skillLevel - recipe\.requiredLevel\) \/ (\d+)\)/), pct(C.DURABILITY_BONUS_PER_10_LEVELS / 100)),
    line('Each recipe has its own price', Math.min(...prices), Math.max(...prices)),
  ];

  // The two formulas of the gathering service.
  const [least] = [fact(services + 'gatheringRouteService.ts', /const yieldMultiplier = (\d+) \+ levelsAbove \* GATHERING_CONSTANTS\.YIELD_MULTIPLIER_PER_LEVEL;/)];
  assert.match(text.get(services + 'gatheringRouteService.ts'), /xpPerAction = GATHERING_CONSTANTS\.XP_PER_ACTION_BASE\s+\+ Math\.floor\(template\.levelRequired \/ GATHERING_CONSTANTS\.XP_LEVEL_SCALING_DIVISOR\);/);
  const nodes = getAllResourceNodes();
  assert.ok(nodes.every(r => Math.max(r.baseYield, G.BASE_YIELD) === 1));
  const poorer = scope => Math.min(...c.WORLD_EVENT_TEMPLATES.filter(t => t.scope === scope && t.effectType === 'yield_down').map(t => e.computeResourceYieldMultiplier([t])));
  const gathering = [
    line('A gathering action costs', e.computeEventTurnCost(1)),
    line('amount = actions', least, G.YIELD_MULTIPLIER_PER_LEVEL),
    line('chance of a gem', pct(J.BASE_CHANCE), pct(J.LEVEL_BONUS, 1), pct(J.LUCK_BONUS, 1), pct(J.MAX_CHANCE)),
    table(['Levels above', 'Amount for each action', 'Chance of a gem'], [0, 5, 10, 25, 50].map(l =>
      [l, least + l * G.YIELD_MULTIPLIER_PER_LEVEL, pct(e.calculateGemCritChance(l, 0, 0), 1)])),
    table(['Level of the node', 'Experience'], [...new Set(nodes.map(r => r.levelRequired))].sort((a, b) => a - b).map(l =>
      [l, G.XP_PER_ACTION_BASE + Math.floor(l / G.XP_LEVEL_SCALING_DIVISOR)])),
    line('A Champion gathers', champion, champion),
    line('A world event can make a resource', e.computeEventTurnCost(Math.min(poorer('zone'), poorer('world'))), e.computeEventTurnCost(poorer('zone') * poorer('world'))),
  ];

  const price = level => e.calculateCraftingTurnDiscount(C.SALVAGE_TURN_COST, level, 0);
  let free = 0;
  while (price(free)) free++;
  const materials = part(services + 'crafting/helpers.ts', 'calculateSalvageMaterials', {CRAFTING_CONSTANTS:C});
  // Nothing comes back only from recipes with a single piece of everything.
  assert.deepEqual(materials([{templateId:'a', quantity:1}, {templateId:'b', quantity:1}]), [{templateId:'a', quantity:C.SALVAGE_MIN_PRIMARY_RETURN}]);
  assert.equal(materials([{templateId:'a', quantity:2}])[0].quantity, 1);
  const salvage = [
    line('amount = amount in the recipe', pct(C.SALVAGE_BASE_REFUND_RATE)),
    line('If nothing would come back', C.SALVAGE_MIN_PRIMARY_RETURN),
    line('Each piece costs', price(0), price(0) - price(1), free, C.SALVAGE_BATCH_LIMIT),
  ];
  return {'items/rarity':rarity, 'items/drops':drops, 'items/forge':forge, 'items/durability':wear, 'items/inventory':pack,
    'crafting/crits':crafts, 'crafting/gathering':gathering, 'crafting/salvage':salvage};
}
