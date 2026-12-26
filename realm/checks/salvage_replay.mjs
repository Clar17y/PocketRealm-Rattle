// Node 24. node realm/checks/salvage_replay.mjs PROBE|--reference-only
import assert from 'node:assert/strict';
import {spawnSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {revision} from '../../inventory/pinned.mjs';
import {additions, inventorySources} from './salvage-inventory.mjs';
import {fixture, source_sha256} from './salvage-reference.mjs';

const hash = bytes => createHash('sha256').update(bytes).digest('hex');
const encode = lines => Buffer.from(lines.join('\n') + '\n');
const range = (from, to) => Array.from({length:to - from + 1}, (_, i) => from + i);
const SPAN = 2**32;
const sources = ['zone_combat', 'exploration_ambush', 'travel_ambush', 'encounter_site_room'];
const filters = {
  outcome:[undefined, 'victory', 'defeat', undefined, 'fled'],
  source:[undefined, ...sources],
};

export async function corpus() {
  const f = await fixture(), {templates, byOutput} = f;
  const inputs = [], outputs = [], marks = {};
  const coverage = {gear:templates.length, recipes:0, singles:0, batches:0, pieces:0, leftOut:0, refused:{},
    repairs:0, repairedPieces:0, broken:0, destroyed:0, lists:0, listed:0};
  let seed = 20_261_225;
  const next = () => seed = (Math.imul(seed, 1_103_515_245) + 12_345) >>> 0;
  const pick = n => Math.floor(next() / SPAN * n);
  const one = list => list[pick(list.length)];

  function row(verb, input, output) {
    if (output.error) {
      const code = output.error === 'VALIDATION_ERROR' ? 'INVALID_FORM' : output.error;
      coverage.refused[code] = (coverage.refused[code] ?? 0) + 1;
      outputs.push('ERR\t' + code);
    } else outputs.push(['OK', ...output].join('\t'));
    return inputs.push([verb, ...input].join('\t')) - 1;
  }

  // A piece is a kind of equipment, or zero for a material.
  const recipe = kind => byOutput.get(templates[kind-1]?.id);
  const item = (id, kind, more) => ({id, templateId:templates[kind-1]?.id ?? 'res.copperOre', ...more});
  const taught = (kind, learned) => learned && recipe(kind) ? [recipe(kind).resultTemplateId] : [];

  async function single(zone, kind, {found = 1, worn = 0, bound = 0, learned = 0, level = 1} = {}) {
    // A missing piece alternates between no row at all and one of another player.
    const items = found || coverage.singles % 2 ? [item('it', kind, {isSoulbound:!!bound,
      ownerId:found ? 'player' : 'other', rarity:f.rarities[coverage.singles % 5]})] : [];
    coverage.singles++;
    const result = await f.salvage({zone, items, worn:worn ? ['it'] : [], learned:taught(kind, learned),
      levels:{[recipe(kind)?.skillType]:level}}, ['it'], false);
    return row('SINGLE', [zone, found, kind, worn, bound, learned, level], result.error ? result
      : [result.turns, ...result.materials.flatMap(m => [m.templateId, m.quantity])]);
  }

  // Each kind at every level that changes its price, known and unknown.
  for (const kind of range(1, templates.length)) {
    const need = recipe(kind)?.requiredLevel;
    if (!need) { await single(0, kind); continue; }
    coverage.recipes++;
    const levels = [...new Set([1, 100, ...range(need - 1, need + 6)])].filter(n => 1 <= n && n <= 100);
    for (const learned of [0, 1]) for (const level of levels) {
      const at = await single(level % 2 * 7, kind, {learned, level});
      if (level === need + 2 && learned) marks.cheaper ??= at;
      if (level === need && !learned) marks.priced ??= at;
    }
  }
  const plain = range(1, templates.length).find(kind => recipe(kind) && !recipe(kind).isAdvanced);
  const foreign = range(1, templates.length).find(kind => !recipe(kind));
  for (const zone of range(0, 10)) for (const kind of [0, 1, plain, foreign])
    for (const bits of range(0, 7)) await single(zone, kind, {found:bits >> 2, worn:bits >> 1 & 1, bound:bits & 1});
  marks.closed = await single(1, 1);
  marks.worn = await single(0, 1, {worn:1, bound:1});

  // Pieces are [kind, worn, soulbound, learned, stored]. The table keeps the chosen order.
  async function batch(zone, pieces, levels = {}) {
    const known = new Map();
    pieces = pieces.map(([kind, worn, bound, learned, stored]) => {
      if (!known.has(kind)) known.set(kind, learned);
      return [kind, worn, bound, known.get(kind), stored];
    });
    const ids = pieces.map((_, i) => 'it' + i);
    const items = pieces.map(([kind,, bound,, stored], i) => item(ids[i], kind, {isSoulbound:!!bound, inStash:!!stored}));
    const input = {zone, items, levels, worn:ids.filter((_, i) => pieces[i][1]),
      learned:[...known].flatMap(([kind, learned]) => taught(kind, learned))};
    const result = await f.salvage(input, ids, true);
    coverage.batches++;
    if (!result.error) {
      coverage.pieces += result.taken.length;
      coverage.leftOut += ids.length - result.taken.length;
      // One turn less refuses everything. Nothing is salvaged up to the price.
      if (result.turns) assert.deepEqual(await f.salvage({...input, turns:result.turns - 1}, ids, true), {error:'INSUFFICIENT_TURNS'});
    }
    const fields = pieces.flatMap(([kind, worn, bound, learned, stored]) =>
      [kind, worn, bound, learned, levels[recipe(kind)?.skillType] ?? 1, stored]);
    return row('BATCH', [zone, ...fields], result.error ? result : [result.taken.length, result.turns,
      ids.map(id => Number(result.taken.includes(id))).join(''),
      ...result.materials.flatMap(m => [m.templateId, m.quantity, m.stashed])]);
  }
  const all = range(1, templates.length);
  for (const zone of [0, 1]) for (const count of [0, 1, 50, 51])
    marks['batch' + count + (zone ? 'wild' : '')] = await batch(zone, range(1, count).map(() => [plain, 0, 0, 0, 0]));
  for (const stored of [0, 1]) for (let i = 0; i < all.length; i += 50)
    await batch(7, all.slice(i, i + 50).map(kind => [kind, 0, 0, 1, stored]));
  await batch(0, [[foreign, 0, 0, 0, 0], [0, 0, 0, 0, 0], [1, 1, 0, 1, 0], [1, 0, 1, 1, 0]]);
  marks.mixed = await batch(0, [[1, 0, 0, 0, 0], [foreign, 0, 0, 0, 0], [plain, 0, 0, 0, 1], [1, 0, 0, 0, 1], [1, 1, 0, 0, 0]]);
  const skills = [...new Set(f.recipes.map(r => r.skillType))];
  for (let i = 0; i < 600; i++) {
    const favorites = range(1, 1 + pick(12)).map(() => 1 + pick(templates.length));
    const levels = Object.fromEntries(skills.map(skill => [skill, 1 + pick(100)]));
    await batch(i % 10 ? pick(2) * 7 : pick(11), range(1, 1 + pick(50)).map(() =>
      [pick(12) ? one(favorites) : 0, +!pick(8), +!pick(12), pick(2), pick(2)]), levels);
  }

  // Worn pieces are [kind, rarity, durability in hundredths, maximum] in the order of the places.
  async function repair(word, worn) {
    let last = word;
    const draw = () => (last = (Math.imul(last, 1_664_525) + 1_013_904_223) >>> 0) / SPAN;
    const pieces = worn.map(([kind, rarity, current, maximum]) => ({kind, rarity, current, maximum}));
    const result = await f.repair(pieces, 1_000_000, draw);
    coverage.repairs++;
    assert.equal(result.repaired, result.turns > 0);
    if (result.turns) assert.deepEqual(await f.repair(pieces, result.turns - 1, () => assert.fail('Draw before payment')),
      {error:'INSUFFICIENT_TURNS'});
    for (const [i, {turns, maximum}] of result.rows.entries()) {
      coverage.repairedPieces += turns > 0;
      coverage.broken += turns > 0 && !worn[i][2];
      coverage.destroyed += turns > 0 && !maximum;
    }
    return row('REPAIR', [word, ...worn.flat()], [result.turns, last, ...result.rows.flatMap(r => [r.turns, r.maximum])]);
  }
  const bySlot = f.slots.map(slot => all.filter(kind => templates[kind-1].slot === slot));
  for (const kind of all) for (const rarity of range(1, 5)) {
    const {maxDurability} = templates[kind-1];
    for (const current of maxDurability ? [0, maxDurability * 50 + 1] : [0]) {
      const at = await repair(next(), [[kind, rarity, current, maxDurability]]);
      if (!current && maxDurability) marks.repaired ??= at;
    }
  }
  marks.untouched = await repair(7, []);
  for (let i = 0; i < 1500; i++) {
    const worn = bySlot.flatMap(kinds => {
      if (!pick(4)) return [];
      const kind = one(kinds), full = templates[kind-1].maxDurability;
      const maximum = full && one([full, 1 + pick(full), 1 + pick(6)]);
      return [[kind, 1 + pick(5), maximum && one([0, 1, maximum * 100, maximum * 100 - 1, pick(maximum * 100)]), maximum]];
    });
    const at = await repair(next(), worn);
    if (worn.length === 12) marks.outfit ??= at;
  }

  // Fights are [outcome, source, zone, opponent, experience], the newest first.
  function stored([outcome, source, zone, opponent, xp], age) {
    const room = source === 4, rounds = 1 + age % 100;
    return {id:String(age), createdAt:new Date(1_700_000_000_000 - age * 1000), result:{
      zoneId:'zone ' + zone, zoneName:'Zone ' + String.fromCharCode(76 - zone), source:sources[source-1],
      outcome:(room ? ['cleared', 'defeated'] : ['victory', 'defeat', 'draw'])[outcome-1], rewards:{xp},
      ...(room ? {encounterSiteId:'site', siteName:'Site', mobFamilyName:'Family', room:1, totalRooms:3, mode:'auto', roundsResolved:rounds}
        : {mobTemplateId:'mob ' + opponent, mobName:'Mob ' + String.fromCharCode(90 - opponent), log:range(1, rounds).map(round => ({round}))}),
    }};
  }
  // Rows that the list has to leave out: another player, another activity, the fight of an open site.
  const strangers = [{playerId:'other'}, {activityType:'crafting'}, {}].map((more, i) => {
    const row = stored([1, 1, 1, 1, 9], i);
    if (i === 2) row.result.source = 'encounter_site_fight';
    return {...row, id:'stranger', ...more};
  });

  async function list(fights, best, page, [outcome, source, zone, opponent]) {
    const sent = await f.list([...fights.map(stored), ...strangers], {page:String(page), pageSize:'8',
      sort:best ? 'xp' : 'recent', outcome:filters.outcome[outcome], source:filters.source[source],
      zoneId:zone ? 'zone ' + zone : undefined, mobTemplateId:opponent ? 'mob ' + opponent : undefined});
    const ages = sent.logs.map(log => Number(log.logId));
    for (const [i, log] of sent.logs.entries())
      assert.deepEqual([log.xpGained, log.roundCount, log.fightCount], [fights[ages[i]][4], 1 + ages[i] % 100, 1]);
    // Both choices come from every record, sorted by name. Names run against the numbers here.
    for (const [choices, field] of [[sent.filters.zones, 2], [sent.filters.mobs, 3]])
      assert.deepEqual(choices.map(c => Number(c.id.split(' ')[1])),
        [...new Set(fights.map(row => row[field]))].filter(Boolean).sort((a, b) => b - a));
    coverage.lists++;
    coverage.listed += ages.length;
    return row('LIST', [best, page, outcome, source, zone, opponent, ...fights.flat()],
      [sent.pagination.total, sent.pagination.totalPages, ...ages]);
  }
  const fight = () => {
    const source = 1 + pick(4), outcome = one(source === 4 ? [1, 1, 2] : [1, 1, 1, 2, 3]);
    return [outcome, source, 1 + pick(4), source === 4 ? 0 : 1 + pick(5), outcome === 1 ? 10 * (1 + pick(6)) : 0];
  };
  for (const count of [0, 1, 7, 8, 9, 16, 17, 64, 99, 100]) {
    const fights = range(1, count).map(fight), pages = Math.max(1, Math.ceil(count / 8));
    for (const best of [0, 1]) for (const page of range(1, pages + 1)) {
      const at = await list(fights, best, page, [0, 0, 0, 0]);
      if (count === 100 && page === 2) marks[best ? 'best' : 'recent'] = at;
    }
  }
  const fights = range(1, 100).map(fight);
  for (const outcome of [0, 1, 2, 4]) for (const source of range(0, 4)) for (const zone of [0, 2, 9]) for (const opponent of [0, 3])
    await list(fights, outcome % 2, 1, [outcome, source, zone, opponent]);
  for (let i = 0; i < 400; i++) await list(range(1, pick(101)).map(fight), pick(2), 1 + pick(4),
    [one([0, 0, 1, 2]), one([0, 0, 1 + pick(4)]), one([0, 1 + pick(4)]), one([0, 0, 1 + pick(5)])]);

  const covered = coverage.refused;
  for (const code of ['NO_CRAFTING_FACILITY', 'NOT_FOUND', 'INVALID_ITEM_TYPE', 'ITEM_EQUIPPED', 'ITEM_SOULBOUND',
    'NOT_SALVAGEABLE', 'INVALID_FORM', 'NO_SALVAGEABLE_ITEMS']) assert.ok(covered[code] > 0, code);
  assert.ok(coverage.destroyed > 0 && coverage.broken > 0 && coverage.leftOut > 0);
  const prior = inputs.length;
  Object.assign(marks, await additions(row));
  coverage.inventory = inputs.length - prior;
  assert.equal(coverage.inventory, 123);
  return {inputs, outputs, marks, coverage};
}

function compare(inputs, expected, actual) {
  if (expected.equals(actual)) return;
  const wanted = expected.toString().split('\n'), found = actual.toString().split('\n');
  const i = wanted.findIndex((line, i) => line !== found[i]), at = i < 0 ? wanted.length : i;
  throw Error(`Probe mismatch at line ${at + 1} for ${inputs[at]}\nexpected ${wanted[at]}\nfound    ${found[at]}`);
}

// Altered answers must fail the comparison at their own line.
function controls(inputs, outputs, expected, marks) {
  const labels = [], check = bytes => compare(inputs, expected, bytes);
  check(encode(outputs));
  function reject(name, index, bytes) {
    assert.throws(() => check(bytes), new RegExp('Probe mismatch at line ' + (index + 1) + ' '), name);
    labels.push(name);
  }
  // Field 0 is the word OK or ERR.
  function change(name, index, field, value) {
    const fields = outputs[index].split('\t'), old = fields[field];
    assert.ok(old !== undefined, name);
    fields[field] = typeof value === 'function' ? value(Number(old)) : value;
    assert.notEqual(String(fields[field]), old, name);
    reject(name, index, encode(outputs.with(index, fields.join('\t'))));
  }
  change('saleGold', marks.sale, 2, n => n + 1);
  change('potionText', marks.effect, 1, 'Empty');
  change('healTooMuch', marks.drink, 1, n => n + 1);
  change('gearComparison', marks.diff, 1, n => -n);
  change('combatText', marks.share, 1, 'Missing');
  change('freeSalvage', marks.priced, 1, 0);
  change('missingDiscount', marks.cheaper, 1, 50);
  change('fullRefund', marks.priced, 3, n => n + 1);
  change('otherMaterial', marks.priced, 2, 'res.copperOre');
  change('salvageOutsideTown', marks.closed, 0, 'OK');
  change('soulboundBeforeWorn', marks.worn, 1, 'ITEM_SOULBOUND');
  change('emptyBatch', marks.batch0, 1, 'NO_SALVAGEABLE_ITEMS');
  change('batchOutsideTown', marks.batch51wild, 1, 'NO_CRAFTING_FACILITY');
  change('oversizedBatch', marks.batch51, 0, 'OK');
  change('uncountedPiece', marks.mixed, 1, n => n - 1);
  change('batchPrice', marks.mixed, 2, n => n - 50);
  change('leftOutPiece', marks.mixed, 3, '11110');
  change('mixedStores', marks.mixed, 6, n => n + 1);
  change('freeRepair', marks.repaired, 1, 0);
  change('extraDraw', marks.untouched, 2, 0);
  change('keptMaximum', marks.repaired, 4, n => n + 1);
  change('repairOrder', marks.outfit, 2, n => n ^ 1);
  change('hiddenFight', marks.recent, 1, n => n - 1);
  change('missingPage', marks.recent, 2, n => n - 1);
  change('newestFirst', marks.recent, 3, n => n + 1);
  change('bestFirst', marks.best, 3, n => n + 1);
  reject('omittedFinalLine', outputs.length - 1, encode(outputs.slice(0, -1)));
  reject('missingLF', outputs.length, expected.subarray(0, -1));
  reject('extraLine', outputs.length + 1, encode([...outputs, '']));
  return labels;
}

async function replay() {
  const [probe, ...rest] = process.argv.slice(2);
  if (!probe || rest.length) throw Error('Usage: node realm/checks/salvage_replay.mjs PROBE|--reference-only');
  const {inputs, outputs, marks, coverage} = await corpus(), compared = probe !== '--reference-only';
  const requests = encode(inputs), expected = encode(outputs);
  const negativeControls = controls(inputs, outputs, expected, marks);
  const hashes = {source_sha256, inventorySources, input_sha256:hash(requests), output_sha256:hash(expected)};
  // Freeze both streams before the native probe runs.
  assert.equal(hashes.input_sha256, 'a07979b9c0631df833132dda040276e3efe4ce3fe5b12a14c7c9be160c0e25a9');
  assert.equal(hashes.output_sha256, '780a507414cd5a382345664eb2dc3496735605319d00181635f31c02e6b06c4d');
  if (compared) {
    const result = spawnSync(probe, [], {env:{}, input:requests, timeout:90_000, maxBuffer:expected.length + 65_536});
    if (result.error) throw result.error;
    assert.equal(result.status, 0, 'Probe failed: ' + (result.signal ?? result.status));
    assert.equal(result.stderr.length, 0, 'Unexpected probe diagnostics');
    compare(inputs, expected, result.stdout);
  }
  console.log(JSON.stringify({revision, compared, rows:inputs.length, ...coverage, negativeControls, ...hashes,
    observed:'Pinned salvage, repair, combat history, bulk sale and consumable services, plus equipment, potion and combat text functions.',
    supplied:'In-memory tables, a turn bank that only subtracts, the validation library, the clock and the draws. '
      + 'The list route sends SQL. The harness evaluates each of its known conditions and orders in JavaScript, so '
      + 'PostgreSQL itself did not run. The order of worn pieces is the one in which the original creates the places.'}));
}

if (import.meta.main) await replay();
