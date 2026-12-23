// Node 24. Read only objects at the fixture revision, as in coffer-reference.
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {readFileSync} from 'node:fs';
import {resolve} from 'node:path';
import {fileURLToPath, pathToFileURL} from 'node:url';
import {database, errors, pinned, revision, shared, stub} from '../../inventory/pinned.mjs';

export const bit = code => 1n << BigInt(code - 1);
export const allKnown = (1n << 36n) - 1n;

function catalog(crate, name, first, count) {
  const source = readFileSync(new URL('../' + crate + '/src/data.rt', import.meta.url), 'utf8');
  assert.ok(source.startsWith('// Generated from ' + revision + ' '));
  const body = source.split('pub fn ' + name + '(')[1].split('Some(')[0];
  const rows = [...body.matchAll(/^ +(\d+) => \((.+)\),/gm)].map(([,id,row], i) => {
    assert.equal(+id, first + i);
    return JSON.parse('[' + row + ']');
  });
  assert.equal(rows.length, count);
  return rows;
}

export async function fixture(game = fileURLToPath(new URL('../../game/', import.meta.url))) {
  process.env.GIT_NO_LAZY_FETCH = '1';
  process.env.GIT_ALLOW_PROTOCOL = 'none';
  const root = pathToFileURL(resolve(game) + '/');
  const read = path => execFileSync('git', ['-C',game,'show',revision + ':' + path], {encoding:'utf8'});
  const files = {
    shared,
    ids: ['packages/database/prisma/seed-data/ids.ts',
      'e887fa28e21d53e7148fe87bffad68c4aa3222513265939f54a0b03b70c5f7aa'],
    items: ['packages/database/prisma/seed-data/items.ts',
      '1acabc968c8c4ca7fdad80b22a12c32fe106dcc286a0dfce9755b5d20bdf5444'],
    families: ['packages/database/prisma/seed-data/families.ts',
      '226e98d8342f623fa260d0a1d37978028f4dc69ea392e4a858fadbd85728d1fa'],
    recipes: ['packages/database/prisma/seed-data/recipes.ts',
      '7071f7e51ebb8fd5eb2d52c84f255d1687a904cd25862a66f3666fea3d91ecb9'],
    chests: ['packages/database/prisma/seed-data/chests.ts',
      'c13858c09f936adc11d96e28dd341912e6762eebd5aa59d67aa7879ff7d5c407'],
    capacity: ['packages/game-engine/src/inventory/inventoryCapacity.ts',
      '377ffd2b5a11c7839ccbafb8caadf8a85a453024784b695c42f63c162f55d492'],
    encounter: ['packages/game-engine/src/exploration/encounterChest.ts',
      '6f872b08a204a36617296e687cff4bc1ceee99822dbe71988ab98fe1161d5648'],
    random: ['apps/api/src/utils/random.ts',
      '7f8f1de28a54d0096b1761ba2507317290ac258f7341a02f53f1eb9895523aa8'],
    weighted: ['apps/api/src/utils/pickWeighted.ts',
      'b2a0d9d4d9bbbe0f1872568e4d3e1604c9d7b37cd07e5a9daf29fac525bc4ae8'],
    inventory: ['apps/api/src/services/inventoryService.ts',
      '7a09808ed5a605cd0eb27b6505e9ee1bf9d7eb2c98f920e04c1423eec9535f65'],
    drops: ['apps/api/src/services/dropRollingService.ts',
      '5165bc55e01eabad3f01af5f18a9fcdbc82287e2ebae31633b23deab4a602352'],
    chest: ['apps/api/src/services/chestService.ts',
      '2a30377b4c18eef997b3e0ca033539f482bcc284f4a9bf1b6d819f2714034362'],
  };
  const {urls, close} = pinned(game, files, {
    crypto: stub("let id = 0; export const randomUUID = () => 'seed-' + String(++id).padStart(6, '0');"),
    './ids': 'ids', '@pocketrealm/database': database, '@pocketrealm/shared': 'shared',
    '@pocketrealm/game-engine': stub(`
      export * from '${new URL(files.capacity[0], root).href}';
      export * from '${new URL(files.encounter[0], root).href}';
    `),
    '../middleware/errorHandler': errors, '../utils/random': 'random',
    '../utils/pickWeighted.js': 'weighted', './inventoryService': 'inventory',
    './dropRollingService': 'drops',
    './premiumEntitlement': stub('export const getHasActivePremiumEntitlement = () => false;'),
  });
  const {IDS} = await import(urls.ids);
  for (const [group, entries] of Object.entries(IDS)) {
    for (const key of Object.keys(entries)) entries[key] = group + '.' + key;
  }
  const {getAllItemTemplates} = await import(urls.items);
  const {getAllMobFamilies, getAllZoneMobFamilies} = await import(urls.families);
  const {getAllRecipes} = await import(urls.recipes);
  const {getAllChestDropTables} = await import(urls.chests);
  const {grantEncounterSiteChestRewardsTx} = await import(urls.chest);
  const engine = await import(urls.encounter);
  const {ENCOUNTER_SITE_CONSTANTS:constants} = await import(urls.shared);
  close();

  const seed = read('packages/database/prisma/seed.ts');
  const zones = [...seed.matchAll(/\{ id: IDS\.zones\.(\w+), name: '([^']+)'/g)]
    .map(([,key,name]) => ({id:IDS.zones[key], name}));
  assert.deepEqual(zones.map(z => z.id), Object.values(IDS.zones));
  const families = getAllMobFamilies();
  assert.deepEqual(catalog('roster','family',0,19).map(row => row.slice(0,2)),
    families.map(f => [f.id,f.name]));
  const sizes = ['small','medium','large'];
  const links = getAllZoneMobFamilies().map(s => [zones.findIndex(z => z.id === s.zoneId),
    families.findIndex(f => f.id === s.mobFamilyId), sizes.indexOf(s.minSize), sizes.indexOf(s.maxSize)]);
  assert.deepEqual(links, catalog('roster','site',0,27).map(([z,f,,lo,hi]) => [z,f,lo,hi]));
  const items = catalog('roster','item',0,88).map(r => r[0]);
  const pieces = catalog('relics','piece',1,36);
  const templates = new Map(getAllItemTemplates().map(t => [t.id,t]));
  const entries = getAllChestDropTables().map((e,i) => {
    const itemTemplate = templates.get(e.itemTemplateId);
    const item = items.indexOf(e.itemTemplateId);
    const mobFamily = families.find(f => f.id === e.mobFamilyId);
    const zone = e.zoneId === null ? null : zones.find(z => z.id === e.zoneId);
    assert.ok(mobFamily && zone !== undefined && itemTemplate.stackable && item >= 0, e.itemTemplateId);
    return {...e, row:i+1, item, itemTemplate, mobFamily, zone};
  });

  // Padded fixture IDs sort in recipe seed order within each required level.
  // Actual databases can break these ties differently with fresh UUIDs.
  const recipes = getAllRecipes().filter(r => r.isAdvanced).map(r => {
    const code = pieces.findIndex(p => p[0] === r.resultTemplateId) + 1;
    assert.ok(code && r.soulbound && families[pieces[code-1][5]].id === r.mobFamilyId);
    return {...r, code, resultTemplate:templates.get(r.resultTemplateId)};
  });
  assert.equal(recipes.length, 36);
  assert.equal(new Set(recipes.map(r => r.code)).size, 36);
  const pool = family => recipes.filter(r => r.mobFamilyId === families[family].id)
    .sort((a,b) => a.requiredLevel - b.requiredLevel || a.id.localeCompare(b.id));
  const chestDropTable = {findMany({where:{mobFamilyId,zoneId,chestRarity}}) {
    const rarities = chestRarity.in ?? [chestRarity];
    return entries.filter(e => e.mobFamilyId === mobFamilyId && e.zoneId === zoneId
      && rarities.includes(e.chestRarity));
  }};

  let active = false;
  async function open(zone, family, rooms, automatic, elites, minis, known, seed, slots = 88, existing = -1) {
    assert.ok(!active && seed === (seed >>> 0) && known >= 0n && known <= allKnown);
    const mobFamilyId = families[family].id;
    const rows = new Map(), writes = [], learned = [], phases = [];
    if (existing >= 0) {
      const id = items[existing];
      rows.set(id, {id, templateId:id, quantity:7, rarity:'common'});
    }
    const initial = rows.size;
    const candidates = pool(family);
    const tx = {
      chestDropTable,
      craftingRecipe:{findMany({where,orderBy}) {
        assert.deepEqual(where, {isAdvanced:true,mobFamilyId});
        assert.deepEqual(orderBy, [{requiredLevel:'asc'},{id:'asc'}]);
        return candidates;
      }},
      playerRecipe:{
        findMany({where}) {
          assert.deepEqual(where, {playerId:'fixture', recipeId:{in:candidates.map(r => r.id)}});
          return candidates.filter(r => known & bit(r.code)).map(r => ({recipeId:r.id}));
        },
        create({data}) {
          const row = candidates.find(r => r.id === data.recipeId);
          assert.ok(row && !(known & bit(row.code)) && data.playerId === 'fixture');
          learned.push(row.id);
          return data;
        },
      },
      itemTemplate:{
        findMany({where}) {
          const list = where.id.in.map(id => templates.get(id));
          if (list.every(t => t.stackable)) phases.push(writes.length);
          return list;
        },
        findUnique:({where}) => templates.get(where.id),
      },
      item:{
        findMany:() => [...rows.values()],
        findFirst({where}) {
          assert.equal(where.inStash, false);
          return rows.get(where.templateId) ?? null;
        },
        create({data}) {
          const id = data.templateId;
          assert.ok(!rows.has(id) && data.ownerId === 'fixture' && data.rarity === 'common');
          if (templates.get(id).stackable) writes.push([items.indexOf(id),data.quantity]);
          rows.set(id, {id,...data});
          return rows.get(id);
        },
        update({where,data}) {
          const row = rows.get(where.id);
          writes.push([items.indexOf(where.id),data.quantity-row.quantity]);
          return Object.assign(row,data);
        },
      },
    };
    const random = Math.random, now = Date.now;
    let result, draws = 0;
    active = true;
    try {
      Date.now = () => 1700000000000;
      Math.random = () => {
        draws++;
        seed = (Math.imul(seed,1664525) + 1013904223) >>> 0;
        return seed / 2**32;
      };
      result = await grantEncounterSiteChestRewardsTx(tx, {
        playerId:'fixture', zoneId:zones[zone].id, mobFamilyId, totalRooms:rooms,
        autoResolvedBonusRooms:automatic, defeatedPromotedRoleCounts:{elite:elites,mini_boss:minis},
        availableSlots:slots,
      });
    } finally {
      Math.random = random;
      Date.now = now;
      active = false;
    }
    const {materialRolls:rolls, recipeUnlocked:unlock, slotsConsumed:used, overflow} = result;
    assert.equal(result.chestRarity, engine.getChestRarityForRoomCount(rooms));
    assert.deepEqual(learned, unlock ? [unlock.recipeId] : []);
    assert.equal(rows.size - initial, used);
    assert.ok(used <= slots);
    const recipe = unlock ? candidates.find(r => r.id === unlock.recipeId).code : 0;
    let gear = 0, stored = false;
    for (const {itemTemplateId:id,quantity,rarity} of result.loot) {
      assert.equal(rarity,'common');
      if (templates.get(id).stackable) {
        assert.equal(rows.get(id).quantity, quantity + (items[existing] === id ? 7 : 0));
      } else {
        assert.ok(!recipe && !gear && quantity === 1);
        gear = candidates.find(r => r.resultTemplateId === id).code;
        stored = rows.has(id);
        const grant = stored ? rows.get(id) : overflow.at(-1);
        assert.equal(grant.templateId,id);
        assert.equal(grant.currentDurability, templates.get(id).maxDurability);
        assert.equal(grant.maxDurability, grant.currentDurability);
      }
    }
    const pending = overflow.map(o => {
      assert.equal(o.rarity,'common');
      assert.ok(!rows.has(o.templateId));
      const item = items.indexOf(o.templateId);
      if (item >= 0) return [item,o.quantity];
      assert.ok(gear && !stored && o.quantity === 1);
      return [items.length + gear,1];
    });
    // Signature and ordinary phases always run on this fixture. The third
    // material phase runs only with eligible rows and a positive bonus.
    assert.ok(phases.length === 2 || phases.length === 3);
    const ends = [phases[1],phases[2] ?? writes.length];
    if (slots === 88) {
      assert.equal(pending.length,0);
      assert.equal(draws, 1 + 2*writes.length + 2 + (gear ? 3 : 0));
    }
    return {seed,rolls,recipe,gear,writes,ends,used,stored,pending,draws};
  }
  return {open,links,entries,zones,families,pool,chestDropTable,engine,constants,
    service:() => read(files.chest[0])};
}
