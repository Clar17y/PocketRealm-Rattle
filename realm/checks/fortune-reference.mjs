// Node 24. Load the pinned service into an isolated replay with no database.
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {fileURLToPath} from 'node:url';
import {database, pinned, revision, shared, stub} from '../../inventory/pinned.mjs';

// Check the actual argument sources separately from the synthetic grants.
function checkCallers(game) {
  const source = path => execFileSync('git', ['-C', game, 'show',
    revision + ':apps/api/src/' + path + '.ts'], {encoding:'utf8'});
  assert.match(source('services/exploration/startRouteService'),
    /persistExplorationResults\(\{[^}]*luck: progression\.attributes\.luck as number,/);
  assert.match(source('services/explorationPersistenceService'),
    /grantCacheLootTx\(tx, \{[^}]*\bluck,\s+availableSlots,/);
  const equipment = source('services/equipmentService');
  assert.match(equipment, /if \(cur <= 0\) continue;/);
  assert.match(equipment, /const statSources = \[baseStats, bonusStats\];/);
  assert.match(equipment, /if \(typeof stats\.luck === 'number'\) luck \+= stats\.luck;/);
  assert.match(source('services/gatheringRouteService'),
    /const equipStats = await getEquipmentStats\(playerId\);\s+const luckStat = equipStats\.luck;\s+const critResult = rollGemCritBatch\(\s*\{[^}]*\bluckStat,/);
  const craft = source('services/crafting/craftRouteService');
  assert.match(craft, /const equipStats = await getEquipmentStats\(playerId\);/);
  assert.match(craft, /const combinedCritBonus = guildMods\.craftingCrit \+ shopCraftingCrit;/);
  assert.match(craft, /const effectiveLuck = combinedCritBonus > 0\s+\? equipStats\.luck \+ Math\.floor\(combinedCritBonus \/ CRAFTING_CONSTANTS\.LUCK_CRIT_BONUS_PER_POINT\)\s+: equipStats\.luck;/);
  assert.match(craft, /calculateCraftingCrit\(\{[^}]*luckStat: effectiveLuck,/);
  assert.match(source('routes/crafting/forge'),
    /const totalLuck = equipmentStats\.luck \+ progression\.attributes\.luck;/);
}

function load(game) {
  const {GIT_NO_LAZY_FETCH, GIT_ALLOW_PROTOCOL} = process.env;
  process.env.GIT_NO_LAZY_FETCH = '1';
  process.env.GIT_ALLOW_PROTOCOL = 'none';
  try {
    checkCallers(game);
    return pinned(game, {
      shared,
      random: ['apps/api/src/utils/random.ts',
        '7f8f1de28a54d0096b1761ba2507317290ac258f7341a02f53f1eb9895523aa8'],
      loot: ['apps/api/src/services/cacheLootService.ts',
        '34546e2bddd169d7fe0e9b0a681f73c6e2a4a5f422f8f9cddbbf799a9333200f'],
    }, {
      '@pocketrealm/database': database, '@pocketrealm/shared': 'shared', '../utils/random': 'random',
      './inventoryService': stub('export const addStackableItemTx = tx => tx.credit();'),
      './premiumEntitlement': stub('export const getHasActivePremiumEntitlement = () => false;'),
    });
  } finally {
    for (const [key, value] of Object.entries({GIT_NO_LAZY_FETCH, GIT_ALLOW_PROTOCOL})) {
      if (value === undefined) delete process.env[key];
      else process.env[key] = value;
    }
  }
}

// Run serially. The service draws on both sides of asynchronous writes.
let active = false;
async function play(words, action) {
  assert.ok(!active, 'Await the previous cache');
  const original = Math.random;
  let used = 0;
  active = true;
  try {
    Math.random = () => {
      assert.ok(used < words.length, 'extra draw');
      return words[used++] / 2**32;
    };
    const result = await action();
    assert.equal(used, words.length, 'unused draw');
    return result;
  } finally {
    Math.random = original;
    active = false;
  }
}

export async function fixture(game = fileURLToPath(new URL('../../game/', import.meta.url))) {
  const {urls, close} = load(game);
  let service, constants;
  try {
    constants = await import(urls.shared);
    service = await import(urls.loot);
  } finally {
    close();
  }
  const {HIDDEN_CACHE_CONSTANTS: cache, ITEM_RARITY_CONSTANTS: {ORDER}} = constants;
  assert.deepEqual(ORDER, ['common', 'uncommon', 'rare', 'epic', 'legendary']);
  assert.deepEqual(ORDER.map(name => cache.RARITY_WEIGHTS[name]), [50, 30, 15, 5, 1]);
  assert.equal(cache.LUCK_RARITY_SCALING, 0.005);

  async function rarity(luck, word) {
    const name = await play([word], () => service.rollRarityWithLuck(luck));
    assert.ok(ORDER.includes(name));
    return ORDER.indexOf(name) + 1;
  }

  // One repeated gem and a singleton recipe. Distinct template IDs expose
  // which query won, even when both the gem and the gear are deferred.
  async function grant(luck, words, slots, path) {
    let credits = 0;
    const created = [];
    const tx = {
      resourceNode: {findMany: () => [{skillRequired:'mining', levelRequired:1}]},
      itemTemplate: {findMany: () => [{id:'raw', name:'Rough Ruby'}]},
      craftingRecipe: {findMany({where}) {
        if (where.skillType === 'refining') {
          return [{materials:[{templateId:'raw'}], resultTemplateId:'gem', resultTemplate:{name:'Cut Ruby'}}];
        }
        const id = where.mobFamilyId ? 'family' : 'fallback';
        assert.equal(id, path);
        return [{resultTemplateId:id, resultTemplate:{name:id, itemType:'armor', maxDurability:10}}];
      }},
      credit: () => ({itemId:'gem', created:++credits === 1}),
      item: {findMany: () => [], create({data}) {
        created.push(data);
        return {id:data.templateId};
      }},
    };
    const result = await play(words, () => service.grantCacheLootTx(tx, {
      playerId:'fixture', zoneId:'zone', mobFamilyId:'family', luck, availableSlots:slots,
    }));
    const {materials, soulboundItem, overflow, slotsConsumed} = result;
    assert.equal(credits, slots ? 2 : 0);
    assert.deepEqual(materials.map(m => m.quantity), slots ? [2] : []);
    assert.equal(slotsConsumed, Math.min(slots, path ? 2 : 1));
    assert.deepEqual(overflow.map(row => [row.templateId, row.quantity]),
      [...(slots ? [] : [['gem', 2]]), ...(path && slots < 2 ? [[path, 1]] : [])]);
    assert.equal(created.length, Number(!!path && slots >= 2));
    if (!path) {
      assert.equal(soulboundItem, null);
      return;
    }
    const item = slots >= 2 ? created[0] : overflow.at(-1);
    assert.equal(soulboundItem.itemTemplateId, path);
    assert.equal(item.templateId, path);
    assert.equal(item.rarity, soulboundItem.rarity);
    const rank = await rarity(luck, words.at(-1));
    assert.equal(ORDER.indexOf(item.rarity) + 1, rank);
    return rank;
  }
  return {rarity, grant};
}
