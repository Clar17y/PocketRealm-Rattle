// Node 24. node realm/checks/vex_replay.mjs (PROBE | --reference-only) [--game PATH]
import assert from 'node:assert/strict';
import {spawnSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {parseArgs} from 'node:util';
import {revision} from '../../inventory/pinned.mjs';
import {compare} from './produce_replay.mjs';
import {fixture as ranks, source_sha256 as rank_sha256} from './rank-reference.mjs';
import {TRADER, fixture, source_sha256} from './vex-reference.mjs';

const hash = bytes => createHash('sha256').update(bytes).digest('hex');
const stream = (rows, key) => Buffer.from(rows.map(row => row[key]).join('\n') + '\n');
const TROPHIES = ['Alpha Wolf Fang', 'Spirit Essence'];
const STATS = ['attack', 'magicPower', 'accuracy', 'armor', 'magicDefence', 'health'];
const KINDS = Array.from({length: 162}, (_, i) => i + 1);
const STONED = [33, 34, 35, 36];

export async function corpus(game) {
  const v = await fixture(game);
  const rows = [], counts = {}, refused = {};
  function row(op, input, expected) {
    counts[op] = (counts[op] ?? 0) + 1;
    rows.push({input: [op, ...input].join('\t'), expected: ['OK', ...expected].join('\t')});
  }
  function refusal(op, input, code) {
    counts[op] = (counts[op] ?? 0) + 1;
    refused[code] = (refused[code] ?? 0) + 1;
    rows.push({input: [op, ...input].join('\t'), expected: 'ERR\t' + code});
  }

  let made = 0;
  function piece(kind, more = {}) {
    const t = v.gear(kind);
    return {id: 'piece-' + made++, ownerId: TRADER, templateId: t.id, rarity: 'rare', quantity: 1, inStash: false,
      currentDurability: Math.min(7, t.maxDurability), maxDurability: t.maxDurability, bonusStats: null,
      isSoulbound: false, createdAt: 50, ...more};
  }
  // One stash row between the carried units that are older and newer than it.
  function trophies(name, [carried, stored, older]) {
    const templateId = v.named(name).id;
    return [[older, false], [stored, true], [carried - older, false]].map(([quantity, inStash], createdAt) =>
      ({id: 'trophy-' + createdAt, ownerId: TRADER, templateId, rarity: 'common', quantity, inStash, createdAt,
        currentDurability: null, maxDurability: null, bonusStats: null, isSoulbound: false}))
      .filter(r => r.quantity > 0);
  }
  function left(store, name) {
    const found = store.items.filter(i => i.templateId === v.named(name).id).sort((a, b) => a.createdAt - b.createdAt);
    const sum = list => list.reduce((n, r) => n + r.quantity, 0);
    const stash = found.findIndex(r => r.inStash);
    return [sum(found.filter(r => !r.inStash)), sum(found.filter(r => r.inStash)),
      stash < 0 ? 0 : sum(found.slice(0, stash))];
  }
  const world = (gold, items, augments = [], equipment = []) => ({gold, items, augments, equipment});
  const mark = (item, augmentType) => ({itemId: item.id, augmentType, sourceKey: 'earlier', metadata: {}});

  // Texts and prices come from the list itself.
  const offers = await v.list(world(0, []));
  offers.forEach((o, i) => {
    assert.equal(o.requiredItems.length, 1);
    const [need] = o.requiredItems;
    const details = [...o.preview.details];
    while (details.length < 4) details.push('');
    row('OFFER', [i], [o.key, o.name, o.category, o.description, o.preview.summary, details.join('|'),
      o.goldCost, need.quantity, TROPHIES.indexOf(need.itemTemplateName)]);
  });
  assert.deepEqual(offers.map(o => o.key), v.keys);
  assert.equal((await v.buy(world(9999, []), 'another')).error, 'INVALID_EXCHANGE');
  refusal('OFFER', [6], 'INVALID_EXCHANGE');
  const price = offers.map(o => [o.goldCost, o.requiredItems[0].quantity, o.requiredItems[0].itemTemplateName]);

  // One bag with every piece of the catalogue, and nothing else can be a target.
  const bag = KINDS.map(kind => piece(kind));
  const things = v.catalogue.filter(t => !['weapon', 'armor'].includes(t.itemType))
    .map(t => ({...piece(1), templateId: t.id}));
  const targets = (await v.list(world(0, [...bag, ...things]))).map(o => o.targetOptions.map(t => t.itemId));
  targets.forEach((ids, offer) => {
    assert.ok(ids.every(id => bag.some(b => b.id === id)));
    bag.forEach((item, i) => row('FITS', [offer, KINDS[i]], [+ids.includes(item.id)]));
  });
  const suits = (offer, kind) => targets[offer].includes(bag[kind - 1].id);

  // The list's reason at every boundary, with suitable pieces that are fresh or done.
  const reasons = [null, 'Not enough gold', '', 'No eligible target item', 'No eligible target item without this augment'];
  for (let offer = 0; offer < 6; offer++) {
    const [gold, need, name] = price[offer];
    const kind = KINDS.find(k => suits(offer, k)) ?? 1;
    for (const purse of [0, gold - 1, gold, gold + 1]) for (const held of [0, need - 1, need, need + 1]) {
      for (const [fresh, done] of [[0, 0], [1, 0], [0, 1], [1, 2]]) {
        const items = Array.from({length: fresh + done}, () => piece(kind));
        const augments = items.slice(fresh).map(i => mark(i, offer < 4 ? 'durability_reinforcement' : 'boss_stone'));
        const store = world(purse, [...items, ...trophies(name, [held >> 1, held - (held >> 1), 0])], augments);
        const {blockedReason, canPurchase, targetOptions, requiredItems} = (await v.list(store))[offer];
        assert.equal(requiredItems[0].ownedQuantity, held);
        assert.equal(canPurchase, blockedReason === null);
        const code = blockedReason === 'Not enough ' + name ? 2 : reasons.indexOf(blockedReason);
        assert.ok(code >= 0, blockedReason);
        row('LIST', [offer, purse, held, targetOptions.length, targetOptions.filter(t => !t.alreadyApplied).length], [code]);
      }
    }
  }

  // Every combination of room, choice, piece, marks, gold and trophies.
  const effects = {created: 0, transformed: 0, tempered: 0, stoned: 0, worn: 0};
  for (let offer = 0; offer < 6; offer++) {
    const [gold, need, name] = price[offer];
    const stocks = [[need - 1, 0, 0], [0, need, 0], [need, 0, 0], [need, 2, 1], [need - 1, 2, need - 1],
      [1, need + 5, 1], [need + 3, 4, 0]];
    const kinds = offer === 0 ? [1] : [KINDS.find(k => suits(offer, k)), KINDS.findLast(k => suits(offer, k)),
      137, 138, 34, 36, 139];
    for (const full of [false, true]) for (const kind of new Set(kinds)) {
      for (const choice of ['none', 'unknown', 'foreign', 'stowed', 'carried', 'worn']) {
        for (const marks of [[], ['durability_reinforcement'], ['boss_stone'], ['durability_reinforcement', 'boss_stone']]) {
          for (const purse of [gold - 1, gold, gold + 7]) for (const stock of stocks) {
            const target = piece(kind, {inStash: choice === 'stowed', ownerId: choice === 'foreign' ? 'other' : TRADER});
            // More than fits even with the small backpack among the chosen pieces.
            const packed = full ? Array.from({length: 40}, () => piece(1)) : [];
            const store = world(purse, [target, ...packed, ...trophies(name, stock)], marks.map(m => mark(target, m)),
              choice === 'worn' ? [{itemId: target.id, playerId: TRADER, slot: v.gear(kind).slot}] : []);
            const chosen = {none: undefined, unknown: 'nothing'}[choice];
            const id = Object.hasOwn({none: 0, unknown: 0}, choice) ? chosen : target.id;
            const free = await v.free(store);
            assert.equal(free === 0, full);
            const input = [offer, free, {none: 0, unknown: 1, foreign: 1, stowed: 2, carried: 3, worn: 3}[choice], kind,
              +marks.includes('durability_reinforcement'), +marks.includes('boss_stone'), purse, ...stock];
            const before = structuredClone(store);
            const {error, result} = await v.buy(store, v.keys[offer], id);
            if (error) {
              refusal('BUY', input, error);
              continue;
            }
            row('BUY', input, [store.gold, ...left(store, name)]);
            check(offer, before, store, target, result);
            if (choice === 'worn') effects.worn++;
          }
        }
      }
    }
  }

  // Exactly one item or one piece changes, in the way the contract says.
  function check(offer, before, after, target, result) {
    const others = store => store.items.filter(i => i.id !== target.id && !i.id.startsWith('trophy-') && !i.id.startsWith('made-'));
    assert.deepEqual(others(after), others(before));
    assert.deepEqual(after.equipment, before.equipment);
    const made = after.items.filter(i => i.id.startsWith('made-'));
    const now = after.items.find(i => i.id === target.id), was = before.items.find(i => i.id === target.id);
    const added = after.augments.slice(before.augments.length);
    assert.equal(made.length, +(offer === 0));
    assert.equal(added.length, +(offer > 1));
    if (offer === 0) {
      const [m] = made;
      assert.deepEqual([m.templateId, m.rarity, m.quantity, m.currentDurability, m.maxDurability, m.bonusStats, m.isSoulbound, m.inStash],
        [v.gear(137).id, 'common', 1, 100, 100, null, true, false]);
      assert.deepEqual(now, was);
      assert.equal(result.message, 'Created Wayfarer Aegis');
      effects.created++;
    } else if (offer === 1) {
      assert.deepEqual(now, {...was, templateId: v.gear(138).id, maxDurability: 140, currentDurability: 140,
        bonusStats: null, isSoulbound: true});
      assert.equal(result.message, 'Created Spiritbound Aegis');
      effects.transformed++;
    } else if (offer < 4) {
      assert.deepEqual(now, {...was, maxDurability: now.maxDurability, currentDurability: now.maxDurability});
      assert.deepEqual([added[0].itemId, added[0].augmentType], [target.id, 'durability_reinforcement']);
      effects.tempered++;
    } else {
      assert.deepEqual({...now, bonusStats: null}, was);
      assert.deepEqual([added[0].itemId, added[0].augmentType], [target.id, 'boss_stone']);
      effects.stoned++;
    }
  }

  // Every lasting piece with worn, repaired-down, new and unusually high maxima.
  for (const kind of KINDS) {
    const base = v.gear(kind).maxDurability;
    const offer = [2, 3].find(o => suits(o, kind));
    assert.equal(offer === undefined, base === 0);
    if (!base) {
      for (const key of v.keys.slice(2, 4)) {
        const target = piece(kind);
        const store = world(9999, [target, ...TROPHIES.flatMap(name => trophies(name, [9, 0, 0]))]);
        assert.equal((await v.buy(store, key, target.id)).error, 'INVALID_TARGET');
      }
      refusal('TEMPER', [kind, 9], 'INVALID_TARGET');
      continue;
    }
    const raised = Math.ceil(base * 1.2);
    for (const maximum of new Set([1, base - 1, base, raised - 1, raised, raised + 1, 400])) {
      const target = piece(kind, {maxDurability: maximum});
      const store = world(9999, [target, ...trophies(price[offer][2], [9, 0, 0])]);
      assert.ok((await v.buy(store, v.keys[offer], target.id)).result);
      const now = store.items.find(i => i.id === target.id);
      assert.equal(now.currentDurability, now.maxDurability);
      row('TEMPER', [kind, maximum], [now.maxDurability]);
    }
  }

  // What a stone adds, to a plain piece and on top of its other bonuses.
  for (const kind of [32, ...STONED, 37, 138]) {
    const offer = [4, 5].find(o => suits(o, kind));
    const none = Object.fromEntries(STATS.map(s => [s, 0]));
    let added = none;
    if (offer !== undefined) for (const bonusStats of [null, {health: 5, critChance: 0.03, evasion: 2}]) {
      const target = piece(kind, {bonusStats});
      const store = world(9999, [target, ...trophies(price[offer][2], [9, 0, 0])]);
      assert.ok((await v.buy(store, v.keys[offer], target.id)).result);
      const total = store.items.find(i => i.id === target.id).bonusStats;
      added = Object.fromEntries(STATS.map(s => [s, (total[s] ?? 0) - (bonusStats?.[s] ?? 0)]));
      for (const other of ['critChance', 'evasion']) assert.equal(total[other], bonusStats?.[other]);
    }
    row('STONE', [kind], STATS.map(s => added[s]));
  }

  // Boss pages from fights that were won, lost or are still open.
  const area = {single_target: 0, aoe: 1};
  const moves = list => list.flatMap(a => {
    assert.ok(Object.hasOwn(area, a.targetMode), a.targetMode);
    return [a.round, a.actionName, area[a.targetMode], +a.isTelegraphed];
  });
  for (let boss = 0; boss < 2; boss++) {
    const mob = v.monsters[boss];
    for (let wins = 0; wins <= 8; wins++) {
      const encounters = [...Array(wins).fill('defeated'), 'failed', 'expired', 'in_progress']
        .map(status => ({mobTemplateId: mob.id, status, baseHp: mob.bossBaseHp}));
      // The other boss's fights must not count here.
      encounters.push({mobTemplateId: v.monsters[1 - boss].id, status: 'defeated', baseHp: 1});
      const page = (await v.bosses(encounters))[boss];
      const [progress, stats, rotation] = v.counters(wins);
      assert.equal(page.defeatCount, wins);
      row('PAGE', [boss, wins], [page.name, wins, page.hpPerParticipant ?? '-', page.stats?.accuracy ?? '-',
        page.stats?.defence ?? '-', progress, Math.max(0, stats), Math.max(0, rotation), ...moves(page.rotation ?? [])]);
    }
    for (const survived of [0, 1, 2, 3, 4, 5, 9]) {
      const {totalRounds, revealedRounds, actions} = v.shown(mob.name, survived);
      row('MOVES', [boss, survived], [totalRounds, revealedRounds, ...moves(actions)]);
    }
  }

  // Boss Damage: nobody, a paid sign-up without damage, ties and several fights.
  const levels = Array(15).fill(1);
  const members = Array.from({length: 40}, (_, i) => ({id: i + 1, level: 1, xp: 0, levels, kills: [],
    damage: i % 5 === 0 ? [] : i % 5 === 1 ? [0] : i % 5 === 2 ? [120] : [i * 37, 0, 1000 - i]}));
  // The native ranking exists for two to 64 members.
  for (const some of [members, members.slice(0, 3), members.slice(0, 2)]) {
    const board = await ranks(some, game);
    for (const {id: actor} of some) for (const around of [false, true]) {
      const {count, mine, rows: shown} = await board.read('boss_damage', actor, around);
      row('RANK', [actor, +around, some.length, ...some.flatMap(m => [m.id, m.damage.reduce((a, b) => a + b, 0), +(m.damage.length > 0)])],
        [count, ...(mine ? [mine[0], mine[2]] : [0, 0]), ...shown.flat()]);
    }
  }

  // The same question must always have had the same answer.
  const answers = new Map();
  for (const r of rows) {
    assert.equal(answers.get(r.input)?.expected ?? r.expected, r.expected, r.input);
    answers.set(r.input, r);
  }
  for (const code of ['INVALID_EXCHANGE', 'BACKPACK_FULL', 'TARGET_REQUIRED', 'NOT_FOUND', 'ITEM_STASHED', 'INVALID_TARGET',
    'AUGMENT_ALREADY_APPLIED', 'INSUFFICIENT_GOLD', 'INSUFFICIENT_ITEMS']) assert.ok(refused[code], code);
  assert.ok(Object.values(effects).every(Boolean));
  return {rows: [...answers.values()], summary: {counts, refused, effects}};
}

async function replay() {
  const {values, positionals} = parseArgs({allowPositionals: true,
    options: {game: {type: 'string'}, 'reference-only': {type: 'boolean'}}});
  const referenceOnly = values['reference-only'] ?? false;
  if (positionals.length !== (referenceOnly ? 0 : 1) || positionals[0] === '') {
    throw Error('Usage: node realm/checks/vex_replay.mjs BINARY|--reference-only [--game PATH]');
  }
  const {rows, summary} = await corpus(values.game);
  const input = stream(rows, 'input'), expected = stream(rows, 'expected');
  const result = {revision, referenceOnly, rows: rows.length, ...summary, source_sha256, rank_sha256,
    input_sha256: hash(input), output_sha256: hash(expected)};
  // Freeze both streams before a candidate runs.
  assert.equal(result.input_sha256, '3058cce4d67492db1e9869579282d4613ae23f0b3638cc3ffe16b97bf53aded5');
  assert.equal(result.output_sha256, 'dea470ccfa79311cca35300f708c85310f397d2e4116f6d7c356345a57f9aaef');
  if (!referenceOnly) {
    const run = spawnSync(positionals[0], [], {input, env: {}, timeout: 120000, maxBuffer: 16 * 1024 ** 2});
    assert.deepEqual([run.error, run.status, run.stderr.toString()], [undefined, 0, '']);
    compare(rows, run.stdout);
    // A driver that cannot see a wrong row proves nothing.
    const wrong = Buffer.from(run.stdout);
    wrong[wrong.length - 2] ^= 1;
    assert.throws(() => compare(rows, wrong), /Probe mismatch/);
    assert.throws(() => compare(rows, run.stdout.subarray(0, -1)), /Probe mismatch/);
  }
  console.log(JSON.stringify(result));
}

if (import.meta.main) await replay();
