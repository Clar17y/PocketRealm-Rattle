// Node 24. Only pinned Git blobs and an in-memory transaction. As in roster,
// substitute stable IDS paths before importing any module that captures IDs.
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {stripTypeScriptTypes} from 'node:module';
import {fileURLToPath} from 'node:url';
import {compileFunction} from 'node:vm';
import {database, errors, pinned, revision, shared, stub} from '../../inventory/pinned.mjs';

export async function fixture(game = fileURLToPath(new URL('../../game/', import.meta.url))) {
  process.env.GIT_NO_LAZY_FETCH = '1';
  process.env.GIT_ALLOW_PROTOCOL = 'none';
  const {urls, close} = pinned(game, {
    shared,
    ids:['packages/database/prisma/seed-data/ids.ts',
      'e887fa28e21d53e7148fe87bffad68c4aa3222513265939f54a0b03b70c5f7aa'],
    items:['packages/database/prisma/seed-data/items.ts',
      '1acabc968c8c4ca7fdad80b22a12c32fe106dcc286a0dfce9755b5d20bdf5444'],
    recipes:['packages/database/prisma/seed-data/recipes.ts',
      '7071f7e51ebb8fd5eb2d52c84f255d1687a904cd25862a66f3666fea3d91ecb9'],
    families:['packages/database/prisma/seed-data/families.ts',
      '226e98d8342f623fa260d0a1d37978028f4dc69ea392e4a858fadbd85728d1fa'],
    resources:['packages/database/prisma/seed-data/resources.ts',
      'c453772aa965fab6da8a86f4b34f2db45458c7e49c24ab29205fa3dc9c537f36'],
    capacity:['packages/game-engine/src/inventory/inventoryCapacity.ts',
      '377ffd2b5a11c7839ccbafb8caadf8a85a453024784b695c42f63c162f55d492'],
    random:['apps/api/src/utils/random.ts',
      '7f8f1de28a54d0096b1761ba2507317290ac258f7341a02f53f1eb9895523aa8'],
    weighted:['apps/api/src/utils/pickWeighted.ts',
      'b2a0d9d4d9bbbe0f1872568e4d3e1604c9d7b37cd07e5a9daf29fac525bc4ae8'],
    inventory:['apps/api/src/services/inventoryService.ts',
      '7a09808ed5a605cd0eb27b6505e9ee1bf9d7eb2c98f920e04c1423eec9535f65'],
    loot:['apps/api/src/services/cacheLootService.ts',
      '34546e2bddd169d7fe0e9b0a681f73c6e2a4a5f422f8f9cddbbf799a9333200f'],
  }, {
    crypto:stub('let n = 0; export const randomUUID = () => "fixture-" + ++n;'),
    './ids':'ids', '@pocketrealm/shared':'shared', '@pocketrealm/database':database,
    '@pocketrealm/game-engine':'capacity', '../middleware/errorHandler':errors,
    '../utils/random':'random', './inventoryService':'inventory',
    './premiumEntitlement':stub('export const getHasActivePremiumEntitlement = tx => tx.champion;'),
  });
  const {IDS} = await import(urls.ids);
  for (const [group, entries] of Object.entries(IDS)) {
    for (const key of Object.keys(entries)) entries[key] = group + '.' + key;
  }
  const {getAllItemTemplates} = await import(urls.items);
  const {getAllRecipes} = await import(urls.recipes);
  const {getAllMobFamilies, getAllZoneMobFamilies} = await import(urls.families);
  const {getAllResourceNodes} = await import(urls.resources);
  const {HIDDEN_CACHE_CONSTANTS:cache, PREMIUM_CONSTANTS, ITEM_RARITY_CONSTANTS:{ORDER},
    GEM_CONSTANTS, levelToGemTier} = await import(urls.shared);
  const {pickWeighted} = await import(urls.weighted);
  const {grantCacheLootTx} = await import(urls.loot);
  close();

  const service = name => execFileSync('git', ['-C', game, 'show',
    revision + ':apps/api/src/services/' + name + '.ts'], {encoding:'utf8'});
  const helpers = service('exploration/helpers');
  const start = helpers.indexOf('export function pickWeighted');
  const end = helpers.indexOf('export function randomIntInclusive', start);
  assert.ok(start >= 0 && end > start);
  const select = compileFunction(stripTypeScriptTypes(helpers.slice(start, end).replace('export ', '')) +
    '\nreturn pickWeighted;', ['pickWeightedGeneric'])(pickWeighted);
  assert.match(service('explorationOutcomeService'), /const cacheFamily = zoneFamilies.length > 0\s+\? pickWeighted\(zoneFamilies, 'discoveryWeight'\)/);

  assert.deepEqual([cache.MATERIAL_ROLLS_MIN, cache.MATERIAL_ROLLS_MAX, cache.SOULBOUND_DROP_CHANCE,
    PREMIUM_CONSTANTS.BONUS_MULTIPLIER], [2,4,0.15,1.1]);
  assert.deepEqual(ORDER, ['common','uncommon','rare','epic','legendary']);
  assert.deepEqual(ORDER.map(key => cache.RARITY_WEIGHTS[key]), [50,30,15,5,1]);
  const zones = Object.values(IDS.zones), families = getAllMobFamilies().map(f => f.id);
  const sites = getAllZoneMobFamilies(), nodes = getAllResourceNodes();
  const templates = getAllItemTemplates(), byId = new Map(templates.map(t => [t.id, t]));
  const recipes = getAllRecipes().map(r => ({...r, resultTemplate:byId.get(r.resultTemplateId)}));
  const refining = recipes.filter(r => r.skillType === 'refining');
  const cuts = refining.filter(r => r.resultTemplateId.startsWith('gems.cut'));
  const bound = recipes.filter(r => r.soulbound);
  assert.deepEqual(bound, recipes.filter(r => r.isAdvanced));
  const ordered = (rows, first) => [...first, ...rows.map(r => r.resultTemplateId).filter(k => !first.includes(k))];
  const gems = ordered(cuts, [IDS.gems.cutRuby, IDS.gems.cutResin, IDS.gems.cutAmber]);
  const gear = ordered(bound, [IDS.adv.ratHideGloves, IDS.adv.spiderSilkBelt, IDS.adv.boarHideBoots, IDS.wep.boarTuskMace]);
  assert.deepEqual([zones.length, families.length, cuts.length, bound.length], [11,19,15,36]);
  for (const [keys, rows] of [[gems,cuts],[gear,bound]]) {
    assert.deepEqual([...keys].sort(), [...new Set(rows.map(r => r.resultTemplateId))].sort());
  }
  const rawName = n => GEM_CONSTANTS.GEM_BY_SKILL_TIER[n.skillRequired][levelToGemTier(n.levelRequired)];
  const zoneSites = zone => sites.filter(s => s.zoneId === zones[zone]);
  const familyRecipes = family => bound.filter(r => r.mobFamilyId === families[family]);
  const zoneRecipes = zone => bound.filter(r => zoneSites(zone).some(s => s.mobFamilyId === r.mobFamilyId));

  function family(zone, seed) {
    const rng = stream(seed);
    const original = Math.random;
    try {
      Math.random = rng.random;
      const picked = select(zoneSites(zone), 'discoveryWeight');
      assert.equal(rng.draws, 1);
      return [families.indexOf(picked.mobFamilyId), rng.seed];
    } finally {
      Math.random = original;
    }
  }

  // Serial calls only. Trace every actual stack write in the roomy run to
  // recover the draw order before the service collapses duplicate gems.
  async function open(zone, family, champion, seed, slots = 4, existing = 0) {
    const zoneId = zones[zone], mobFamilyId = families[family];
    assert.ok(zoneSites(zone).some(s => s.mobFamilyId === mobFamilyId));
    const rows = new Map(), credited = [];
    for (const [i, templateId] of gems.entries()) {
      if (existing & (1 << i)) rows.set(templateId, {id:templateId, templateId, quantity:7});
    }
    const initial = rows.size;
    let fallback = false, queried = false;
    const tx = {
      champion:!!champion,
      resourceNode:{findMany({where}) {
        assert.deepEqual(where, {zoneId});
        return nodes.filter(n => n.zoneId === zoneId);
      }},
      itemTemplate:{
        findMany:({where}) => templates.filter(t => t.itemType === where.itemType && where.name.in.includes(t.name)),
        findUnique:({where}) => byId.get(where.id),
      },
      craftingRecipe:{findMany({where}) {
        if (where.skillType === 'refining') return refining;
        if (where.mobFamilyId) {
          assert.deepEqual(where, {soulbound:true, mobFamilyId});
          queried = true;
          return familyRecipes(family);
        }
        assert.deepEqual(where, {soulbound:true, mobFamily:{zoneMappings:{some:{zoneId}}}});
        fallback = true;
        return zoneRecipes(zone);
      }},
      item:{
        findMany:() => [...rows.values()],
        findFirst({where}) {
          assert.equal(where.inStash, false);
          const id = gems.indexOf(where.templateId);
          assert.ok(id >= 0);
          credited.push(id);
          return rows.get(where.templateId) ?? null;
        },
        create({data}) {
          const id = data.templateId;
          assert.equal(data.ownerId, 'fixture');
          assert.ok(!rows.has(id));
          rows.set(id, {id, ...data});
          return rows.get(id);
        },
        update:({where, data}) => Object.assign(rows.get(where.id), data),
      },
    };
    const rng = stream(seed);
    const original = Math.random;
    let result;
    try {
      Math.random = rng.random;
      result = await grantCacheLootTx(tx, {playerId:'fixture', zoneId, mobFamilyId, luck:0, availableSlots:slots});
    } finally {
      Math.random = original;
    }
    const {materials, soulboundItem:item, overflow, slotsConsumed} = result;
    assert.equal(rows.size - initial, slotsConsumed);
    assert.ok(slotsConsumed <= slots);
    assert.deepEqual(materials.map(m => gems.indexOf(m.itemTemplateId)), [...new Set(credited)]);
    for (const m of materials) {
      const id = gems.indexOf(m.itemTemplateId);
      assert.equal(m.quantity, credited.filter(g => g === id).length);
      assert.equal(rows.get(m.itemTemplateId).quantity, m.quantity + (existing & (1 << id) ? 7 : 0));
    }
    const pending = [], code = item ? gear.indexOf(item.itemTemplateId) + 1 : 0;
    const rarity = item ? ORDER.indexOf(item.rarity) + 1 : 0;
    const stored = !!item && rows.has(item.itemTemplateId);
    for (const row of overflow) {
      if (row.templateId === item?.itemTemplateId) continue;
      const id = gems.indexOf(row.templateId);
      assert.ok(id >= 0 && !rows.has(row.templateId));
      pending.push(id, row.quantity);
    }
    if (item) {
      assert.ok(code && rarity);
      const row = stored ? rows.get(item.itemTemplateId) : overflow.at(-1);
      assert.equal(row.templateId, item.itemTemplateId);
      assert.equal(row.rarity, item.rarity);
      assert.equal(row.currentDurability, byId.get(item.itemTemplateId).maxDurability);
      assert.equal(row.maxDurability, row.currentDurability);
    }
    assert.equal(overflow.length, pending.length / 2 + Number(!!item && !stored));
    const count = credited.length + pending.reduce((n,x,i) => n + (i % 2 ? x : 0), 0);
    assert.ok(count >= 2 + champion && count <= 4 + champion);
    assert.equal(rng.draws, count + (item ? 4 : 2));
    return {credited, pending, code, rarity, seed:rng.seed, slotsConsumed, stored, fallback, queried};
  }
  return {zones, families, sites, nodes, byId, cuts, bound, gems, gear, rawName,
    zoneSites, familyRecipes, zoneRecipes, family, open};
}

function stream(seed) {
  assert.equal(seed >>> 0, seed);
  const rng = {seed, draws:0};
  rng.random = () => {
    rng.draws++;
    rng.seed = (Math.imul(rng.seed, 1664525) + 1013904223) >>> 0;
    return rng.seed / 2**32;
  };
  return rng;
}
