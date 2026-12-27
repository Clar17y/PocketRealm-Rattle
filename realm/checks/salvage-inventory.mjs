// Run the inventory services and the pure parts of three original screens.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {execFileSync} from 'node:child_process';
import {stripTypeScriptTypes} from 'node:module';
import {fileURLToPath} from 'node:url';
import {database, errors, pinned, revision, shared, stub} from '../../inventory/pinned.mjs';

const files = {
  sell:['apps/api/src/services/sellService.ts',
    '98dfaf76d705f0e6ee1a15a9aa20032494fff4ecab5e0c352547b64114968d5e'],
  engine:['packages/game-engine/src/inventory/sellPrice.ts',
    '8c03310bb677e95d9f5da342d141928b78b41d6e63d0b8f41b0b88097efc3ccf'],
  drink:['apps/api/src/services/consumableService.ts',
    'f54b29d148224722505fa418feb0dcc8b72fa34637dedb30e88df1dbe70e8b51'],
  share:['apps/web/src/lib/combatShare.ts',
    'fff8c1f5d73a9cb16ebf914071803257f3da3343f7aea09837f5b8c414c653b4'],
  format:['apps/web/src/lib/statFormat.ts',
    '6059f698e115949b09a6862112f89fa1aa7f3b78ba5325c53652f3da2b5a3600'],
  equipment:['apps/web/src/components/screens/Equipment.tsx',
    '0575d622ae259454f2b3cef83866ba9cbb85df17acdb354cfddc4a222d878a0f'],
  craft:['apps/web/src/components/screens/Crafting.tsx',
    'c6c1180739aa196aaf4ffecdbb1a058bdb0c9f5a90e7f66ec1e1d48807ce5982'],
};
const hash = bytes => createHash('sha256').update(bytes).digest('hex');
export const inventorySources = hash(JSON.stringify(files));

// The components contain JSX. Only extract their unmodified pure functions.
function screens(game) {
  const part = (name, start, end) => {
    const [path, sha] = files[name];
    const raw = execFileSync('git', ['-C', game, 'show', revision + ':' + path]);
    assert.equal(hash(raw), sha);
    return raw.toString().split('\n').slice(start - 1, end).join('\n');
  };
  return import(stub(stripTypeScriptTypes([
    part('format', 79, 81), part('equipment', 76, 101), part('craft', 98, 154),
    'export {COMPARE_STATS, totalStatValue, formatConsumableEffect};',
  ].join('\n'))));
}

export async function additions(row, game = fileURLToPath(new URL('../../game/', import.meta.url))) {
  const {sell, engine, drink, share} = files;
  const {urls, close} = pinned(game, {sell, engine, drink, share, shared}, {
    '@pocketrealm/shared':'shared', '@pocketrealm/game-engine':'engine',
    '@pocketrealm/database':database, '../middleware/errorHandler':errors,
    './hpService':stub('import {prisma} from '+JSON.stringify(database)+'; export const getHpState = () => prisma.hp;'),
    '../utils/jsonColumnSchemas':stub('export const consumableEffectSchema={safeParse:data=>({success:true,data})};'),
  });
  const {prisma} = await import(database);
  const {sellBulk} = await import(urls.sell);
  const {useConsumable} = await import(urls.drink);
  const {formatCombatShareText} = await import(urls.share);
  close();
  const {COMPARE_STATS, totalStatValue, formatConsumableEffect} = await screens(game);
  const marks = {};
  const rows = new Map();
  Object.assign(prisma, {
    $transaction:async work => work(prisma),
    item:{findUnique:({where}) => rows.get(where.id), delete:({where}) => rows.delete(where.id)},
    player:{findUnique:() => prisma.hp, updateMany:() => ({count:1}), update:({data}) => ({gold:data.gold.increment})},
  });
  for (const n of [1, 2, 5, 49, 50]) {
    rows.clear();
    const ids = [], lots = [];
    for (let i = 0; i < n; i++) {
      const id = String(i), price = i + 1, quantity = i === 0 ? 1_000_000 : i;
      const skipped = i % 7;
      rows.set(id, {ownerId:skipped === 1 ? 'other' : 'p', inStash:skipped === 2,
        equipment:skipped === 3 ? [{}] : [], isSoulbound:skipped === 4,
        template:{sellPrice:skipped === 5 ? null : price}, quantity, rarity:'common'});
      ids.push(skipped === 6 ? '0' : id);
      lots.push(skipped === 0 ? price : 0, quantity);
    }
    const result = await sellBulk('p', ids);
    marks.sale = row('SALE', lots, [result.soldCount, result.totalGoldEarned]);
  }

  const potions = [
    [9, 'heal_flat', 50], [10, 'restore_stamina', 75], [100000057, 'heal_flat', 150],
    [100000058, 'heal_flat', 400], [100000059, 'buff_defence', 15, 5],
    [100000060, 'buff_attack', 0.25, 5], [100000061, 'restore_mana', 45],
    [100000062, 'restore_mana', 65], [100000063, 'restore_mana', 80],
    [100000276, 'cleanse_magic_dot', 1], [100000277, 'restore_stamina', 100],
    [100000278, 'restore_stamina', 150], [100000279, 'restore_mana', 25],
    [100000280, 'restore_mana', 100],
  ];
  for (const [key, type, value, duration] of potions) {
    const effect = {type, value, duration};
    marks.effect = row('EFFECT', [key], [formatConsumableEffect(effect)]);
    for (const [found, recovering, hp] of [[0,1,500], [1,1,500], [1,0,500], [1,0,499], [1,0,1]]) {
      rows.clear();
      if (found) rows.set('a', {ownerId:'p', quantity:1, template:{itemType:'consumable', consumableEffect:effect}});
      prisma.hp = {isRecovering:!!recovering, currentHp:hp, maxHp:500};
      const result = await useConsumable('p', 'a', new Date(0)).then(r => [r.healedAmount], e => {
        assert.ok(e.code);
        return {error:e.code};
      });
      const i = row('DRINK', [key, found, recovering, hp, 500], result);
      if (!result.error) marks.drink = i;
    }
  }
  assert.equal(COMPARE_STATS.length, 11);
  for (const [i, {key}] of COMPARE_STATS.entries()) {
    const scale = i >= 9 ? 100 : 1;
    for (const [base, roll, worn] of [[2, 1, 7], [3, 2, 5], [7, 1, 0]]) {
      const spare = totalStatValue({[key]:base/scale}, {[key]:roll/scale}, key);
      const before = totalStatValue(worn ? {[key]:worn/scale} : undefined, null, key);
      marks.diff = row('DIFF', [i, base, roll, worn], [Math.round((spare - before) * scale)]);
    }
  }
  const log = [
    {round:1, actor:'combatantA', actorName:'Hazel', damage:12, combatantAHpAfter:90, combatantBHpAfter:8},
    {round:1, actor:'combatantB', actorName:'Forest Rat', hitChance:0.7, hitRollValue:0.8,
      attackerHitScore:1, defenderAvoidScore:1, combatantAHpAfter:90, combatantBHpAfter:8},
  ];
  const text = formatCombatShareText({outcome:'Victory', mobName:'Forest Rat', zoneName:'Forest Edge',
    createdAt:'now', playerMaxHp:100, mobMaxHp:20, log,
    rewards:{xp:14, skillXpGrants:[{skillType:'melee', xpAfterEfficiency:7}], loot:[{itemName:'Copper Ore', quantity:3}]}});
  marks.share = row('SHARE', [12,90,8], [text.replaceAll('\n','|')]);
  return marks;
}
