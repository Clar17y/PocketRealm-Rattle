import assert from 'node:assert/strict';
import { fileURLToPath } from 'node:url';
import { database, pinned, shared, stub } from '../inventory/pinned.mjs';
import { chest, project, ranks } from './game.mjs';

const drops = stub(`
  export const createLootAccumulator = () => ({ add() { throw Error("Unexpected loot"); }, toArray: () => [] });
  export const rollAndGrantDropsTx = (tx, id, entries, rolls, rarity, slots) =>
    tx.record(id, entries, rolls, rarity, slots);
`);
const source = pinned(fileURLToPath(new URL('../game/', import.meta.url)), {
  shared,
  random: ['apps/api/src/utils/random.ts',
    '7f8f1de28a54d0096b1761ba2507317290ac258f7341a02f53f1eb9895523aa8'],
  service: ['apps/api/src/services/chestService.ts',
    '2a30377b4c18eef997b3e0ca033539f482bcc284f4a9bf1b6d819f2714034362'],
}, {
  '@pocketrealm/database': database, '@pocketrealm/shared': 'shared',
  '@pocketrealm/game-engine': stub(`import {chest} from ${JSON.stringify(new URL('./game.mjs', import.meta.url).href)};
    export const {getChestAdvancedItemChanceForRoomCount,getChestRarityForRoomCount,
      getChestRecipeChanceForRoomCount,rollChestMaterialRollsByRoomCount} = chest;`),
  '../utils/random': 'random', './dropRollingService': drops,
});
const { grantEncounterSiteChestRewardsTx } = await import(source.urls.service);
source.close();

const recipes = Array.from({length:1000}, (_, i) => ({
  id: String(i+1), resultTemplateId: 'advanced-' + (i+1), soulbound: true,
  resultTemplate: {name: 'Schematic', itemType: 'weapon', stackable: false, maxDurability: 10},
}));
function entry(itemTemplateId, name, itemType, chestRarity) {
  return {itemTemplateId, chestRarity, itemTemplate:{ name, itemType }, mobFamily:{name:'Goblins'}};
}

// The service can get a signature entry from a higher-rarity fallback while
// the current pool contains no resources for a role call. The general drop
// writer is deliberately a recorder: it never draws, awards or mutates loot.
export async function exercise(row) {
  const [rooms, bonus, elites, bosses, signature, eligible, count, known, material, recipe, advanced, pick] = row;
  const calls = [], queries = [];
  let trace = 0, passed = 0, unlocked = 0, selected = 0, canUnlock = false;
  const tx = {
    chestDropTable: {
      async findMany({where}) {
        const {chestRarity: rank, zoneId} = where;
        queries.push([zoneId, rank]);
        if (typeof rank === 'string') {
          if (eligible && signature) return [entry('signature','Crude Gemstone','resource',rank)];
          if (eligible) return [entry('ambient','Copper Ore','resource',rank)];
          return [entry('gear','Sword','weapon',rank)];
        }
        if (zoneId || !signature) return [];
        return [entry('signature','Crude Gemstone','resource',rank.in[0])];
      },
    },
    craftingRecipe: {
      async findMany() {
        assert.ok(trace === 12 || trace === 124);
        passed = Number(trace === 12);
        return recipes.slice(0, count);
      },
    },
    playerRecipe: {
      async findMany() {
        assert.equal(trace, 12);
        canUnlock = known < count;
        return recipes.slice(0, known).map(r => ({recipeId:r.id}));
      },
      async create({data}) {
        assert.equal(trace, 123);
        selected = Number(data.recipeId);
        assert.ok(selected > known && selected <= count);
        unlocked++;
      },
    },
    async record(id, entries, attempts, rarity, slots) {
      assert.equal(id, 'player');
      assert.equal(rarity, 'common');
      assert.equal(slots, 5);
      assert.equal(entries.length, 1);
      const key = entries[0].itemTemplateId;
      if (key.startsWith('advanced-')) {
        assert.equal(trace, 1245);
        selected = Number(key.slice(9));
        assert.ok(selected > 0 && selected <= count);
      } else {
        assert.equal(trace, 1);
      }
      calls.push({key, attempts});
      return { loot: [], overflow: [], slotsConsumed: 0, newItemIds: [], updatedItemIds: [] };
    },
  };
  let result;
  const original = Math.random;
  try {
    Math.random = () => {
      if (!trace) { trace = 1; return material; }
      if (trace === 1) { trace = 12; return recipe; }
      if (trace === 12 && canUnlock) { trace = 123; return pick; }
      if (trace === 12) { trace = 124; return advanced; }
      if (trace === 124) { trace = 1245; return pick; }
      throw Error('Unexpected draw');
    };
    result = await grantEncounterSiteChestRewardsTx(tx, {playerId:'player', mobFamilyId:'goblins',
      totalRooms:rooms, autoResolvedBonusRooms:bonus, zoneId:'zone', availableSlots:5,
      defeatedPromotedRoleCounts:{elite:elites, mini_boss:bosses}});
  } finally {
    Math.random = original;
  }
  assert.equal(unlocked, Number(Boolean(result.recipeUnlocked)));
  if (unlocked) assert.equal(String(selected), result.recipeUnlocked.recipeId);
  const tier = ranks.indexOf(result.chestRarity);
  assert.equal(queries[0][1], result.chestRarity);
  const issued = calls.at(-1).key.startsWith('advanced-');
  if (issued) assert.equal(calls.pop().attempts, 1);
  const signatures = signature ? calls.shift() : null;
  if (signatures) assert.equal(signatures.key, 'signature');
  const base = calls.shift();
  const extra = calls.shift();
  assert.equal(calls.length, 0);
  if (extra) assert.ok(eligible && extra.key !== 'gear');
  // The handler returns counts but not its intermediate probabilities.
  // Supply those from the pinned engine and the visible service formula.
  const factor = 1 + (rooms ? bonus/rooms : 0) * 0.5;
  const output = [tier, chest.rollChestMaterialRollsByRoomCount(rooms, () => material), factor,
    base.attempts, result.materialRolls, extra?.attempts ?? 0, signatures?.attempts ?? 0,
    chest.getChestRecipeChanceForRoomCount(rooms)*factor,
    chest.getChestAdvancedItemChanceForRoomCount(rooms)*factor,
    passed, unlocked, unlocked ? 1 : issued ? 2 : 0, selected, trace];
  assert.deepEqual(output, project(...row));
  return { output, queries };
}
