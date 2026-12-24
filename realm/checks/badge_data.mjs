// Node 24. Check by default, regenerate with --write --game ../turns-lab.
import assert from 'node:assert/strict';
import {readFileSync, writeFileSync} from 'node:fs';
import {fileURLToPath} from 'node:url';
import {parseArgs} from 'node:util';
import {pinned, revision, shared} from '../../inventory/pinned.mjs';

const {values} = parseArgs({options: {game: {type: 'string'}, write: {type: 'boolean'}}});
const game = values.game ?? fileURLToPath(new URL('../../game/', import.meta.url));
process.env.GIT_NO_LAZY_FETCH = '1';
process.env.GIT_ALLOW_PROTOCOL = 'none';
const catalogue = ['packages/shared/src/constants/achievementDefinitions.ts',
  'c13ebd63bc8305cd203231d33963c3ee9e01481f6199fee18fa9c638b5b0d684'];
const {urls, close} = pinned(game, {shared, catalogue}, {'./gameConstants': 'shared'});
const {ALL_ACHIEVEMENTS: defs} = await import(urls.catalogue).finally(close);

const stats = [
  'totalKills', 'totalZonesDiscovered', 'totalZonesFullyExplored', 'totalCrafts',
  'totalRaresCrafted', 'totalEpicsCrafted', 'totalForgeUpgrades', 'highestCharacterLevel',
  'highestSkillLevel', 'totalGatheringActions', 'totalUniqueMonsterKills', 'totalBestiaryCompleted',
  'totalTurnsSpent', 'totalDeaths', 'totalRecipesLearned', 'totalLegendariesCrafted',
  'totalSalvages', 'totalBossKills', 'totalPvpWins', 'bestPvpWinStreak', 'guildContractsCompleted',
  'guildLevel', 'guildMemberCount', 'guildTurnsContributed', 'peakGoldHeld', 'totalBetsPlaced',
  'totalGoldWagered', 'totalTurnsExchanged', 'tutorialCompleted', 'crowns_pvp', 'crowns_combat',
  'crowns_skills', 'crowns_crafting', 'crowns_gathering', 'crowns_progression', 'crowns_casino',
];
const read = path => readFileSync(new URL(path, import.meta.url), 'utf8').replaceAll('\r\n', '\n');
const roster = read('../roster/src/data.rt');
const families = [...roster.matchAll(/^\s*(\d+) => \("families\.(\w+)",/gm)].map((m, i) => {
  assert.equal(Number(m[1]), i);
  return m[2];
});
const wardrobe = read('../wardrobe/src/data.rt');
const items = new Map([...wardrobe.matchAll(/^\s*(\d+) => \("(achievement_\w+)",/gm)]
  .map(m => [m[2], Number(m[1])]));
assert.equal(stats.length, 36);
assert.equal(families.length, 19);
assert.equal(new Set([...stats, ...families]).size, 55);
assert.equal(defs.length, 155);
assert.equal(new Set(defs.map(d => d.id)).size, defs.length);
assert.deepEqual(defs.slice(153).map(d => d.id), ['shop_title_questmaster', 'shop_title_token_hoarder']);

function uint(n) {
  assert.ok(Number.isInteger(n) && n >= 0 && n <= 0xffffffff);
  return n;
}
function literal(s) {
  assert.equal(typeof s, 'string');
  assert.doesNotMatch(s, /[\x00-\x1f]/);
  return JSON.stringify(s);
}

const usedItems = [];
const groups = new Map();
const rows = defs.map((d, id) => {
  assert.ok(!(d.statKey && d.familyKey));
  const key = d.statKey ?? d.familyKey ?? '__singleton_' + d.id;
  if (!groups.has(key)) groups.set(key, []);
  groups.get(key).push(id);
  const metric = d.statKey ? uint(stats.indexOf(d.statKey))
    : d.familyKey ? stats.length + uint(families.indexOf(d.familyKey)) : 55;
  assert.equal(d.threshold === 0, metric === 55);
  assert.equal(typeof (d.secret ?? false), 'boolean');
  let points = 0, turns = 0, item = 0;
  assert.ok((d.rewards?.length ?? 0) <= 1);
  for (const r of d.rewards ?? []) {
    assert.ok(uint(r.amount) > 0);
    switch (r.type) {
      case 'attribute_points': points = r.amount; break;
      case 'turns': turns = r.amount; break;
      case 'item':
        assert.equal(r.amount, 1);
        item = uint(items.get(r.itemTemplateId));
        usedItems.push(item);
        break;
      default: assert.fail('Unknown reward in ' + d.id);
    }
  }
  const text = [d.id, d.category, d.title, d.description, d.flavorText ?? '',
    d.titleReward ?? '', d.titleStyle ?? ''].map(literal);
  const fields = [...text, uint(d.threshold), uint(d.tier ?? 0), d.secret ?? false, metric, points, turns, item];
  return '        ' + id + ' => (' + fields.join(', ') + '),';
});
assert.deepEqual(usedItems.sort((a, b) => a - b), Array.from({length: 19}, (_, i) => 144 + i));
for (const key of [...stats, ...families]) assert.ok(groups.has(key), key);
assert.equal(groups.size, 59);

// Map insertion preserves group order. Within each group a missing tier falls
// back to the threshold, even when that puts the first unlock last.
const order = i => defs[i].tier ?? defs[i].threshold;
const chains = [...groups.values()].map((ids, i) => {
  ids.sort((a, b) => order(a) - order(b) || a - b);
  assert.ok(ids.length >= 1 && ids.length <= 5);
  const padded = ids.concat(Array(5 - ids.length).fill(defs.length));
  return '        ' + i + ' => ([' + padded.join(', ') + '], ' + ids.length + '),';
});

const names = 'id, category, title, description, flavor, honor, style, threshold, tier, secret, metric, points, turns, item';
const source = [
  '// Generated from ' + revision + ' by node realm/checks/badge_data.mjs --write',
  'use super::Definition;',
  '',
  'pub const COUNT: u32 = ' + defs.length + ';',
  'pub const GROUPS: u32 = ' + groups.size + ';',
  '',
  '#[total]',
  'pub fn definition(index: u32) -> Option<Definition>',
  '    ensures outside { 155 ≤ index → result ≡ None }',
  '{',
  '    if index >= COUNT { return None; }',
  '    let (' + names + ') = match index {',
  ...rows,
  '        _ => return None,',
  '    };',
  '    Some(Definition { ' + names + ' })',
  '}',
  '',
  '#[total]',
  'pub fn group(index: u32) -> ([u32; 5], u32)',
  '    ensures bound { result.1 ≤ 5 }',
  '    ensures present { index < 59 → 0 < result.1 }',
  '{',
  '    match index {',
  ...chains,
  '        _ => ([155; 5], 0),',
  '    }',
  '}',
  '',
].join('\n');
const path = '../badges/src/data.rt';
if (values.write) writeFileSync(new URL(path, import.meta.url), source);
assert.ok(read(path) === source, 'Badge data differs from pinned definitions. Regenerate with --write.');
console.log(revision, defs.length, 'achievements,', groups.size, 'chains, 55 metrics and 19 item mappings match');
