// Node 24. Serial synthetic campaigns, using only local, hash-checked Git
// objects. The caller supplies no binary or live player data.
import assert from 'node:assert/strict';
import {resolve} from 'node:path';
import {fileURLToPath, pathToFileURL} from 'node:url';
import {parseArgs} from 'node:util';
import {database, errors, pinned, revision, shared, stub} from '../../inventory/pinned.mjs';
import {fixture} from './attributes-reference.mjs';

const {values} = parseArgs({options: {game: {type: 'string'}}});
const game = values.game ?? fileURLToPath(new URL('../../game/', import.meta.url));
const build = await fixture(game); // Original item, equipment and melee helpers.
const files = {
  shared,
  types: ['packages/shared/src/types/player.types.ts',
    'f2b754d62288280cb072c6f7edfa987efceebebe87350d0c2acc93e89dcad460'],
  attributes: ['apps/api/src/services/attributesService.ts',
    '914b492c34371eda75287f5e537d554327a2301a792d3c40cb02166b079943e7'],
  hp: ['packages/game-engine/src/hp/hpCalculator.ts',
    '16bfb723ed681d697220c1e0db24ffd831df6f2a8379467a45a6a091c53289c8'],
  stamina: ['packages/game-engine/src/resources/staminaCalculator.ts',
    '1e887335784bbb9cd82fbd8a7c51875eb937bbd459bb8807fd0d3af02882b28e'],
  mana: ['packages/game-engine/src/resources/manaCalculator.ts',
    'f371e4978edebde5c8e6031d1baca8be83d35de78e663aef7e5687cf15d8944c'],
  turns: ['packages/game-engine/src/turns/turnCalculator.ts',
    'd2359382a6fae3297686d6098b2bb42100e84811dfa5400af1bb11602123b84a'],
  premium: ['apps/api/src/services/premiumEntitlement.ts',
    'cd81f340a2497cef025133f75c8e3e9e3ff0264d4b0ed17e2c5ca28a9cd14d79'],
  bank: ['apps/api/src/services/turnBankService.ts',
    'e9128fae4af1f43120311b3b0d524555d5f9059d2094e60561bb65bb20eb07b6'],
  tax: ['apps/api/src/services/guildTaxService.ts',
    '75b4b431c2d71cd8431ededa0bd0ce7e027c92ded454f71ec983a35330c59b21'],
  hpService: ['apps/api/src/services/hpService.ts',
    '0513b3f0226005bf61a483c06ff5e70466e30ef206dd6088a82b36415b158dba'],
  pools: ['apps/api/src/services/resourceService.ts',
    '7f7d06baf772af2b8023ba190b62fcc7b6a0cfc17093c68ae79ef88678d784a9'],
  xp: ['packages/game-engine/src/skills/xpCalculator.ts',
    'adb6c39f952fa4adb86d7bbd7bc393189eed5baec9c3562fb11fbfb373b68e54'],
  grant: ['apps/api/src/services/xpService.ts',
    '75d55de977d0e104ddaf632159273cceb96a2ea6d288fa69509b9753c0a61c2c'],
  gem: ['packages/game-engine/src/gathering/gatheringCrit.ts',
    '754b6fdcb91442dd733065526d816925a3f8b936821bad4af826ba40dee470d7'],
};
const exportsFrom = (...keys) => keys.map(k =>
  'export * from ' + JSON.stringify(pathToFileURL(resolve(game, files[k][0])).href) + ';').join('\n');
const source = pinned(game, files, {
  '@pocketrealm/database': database, '../middleware/errorHandler': errors,
  '@pocketrealm/shared': stub(exportsFrom('shared', 'types') +
    'export const SkillType = undefined, SkillXpResult = undefined;'),
  '@pocketrealm/game-engine': stub(exportsFrom('hp', 'stamina', 'mana', 'turns', 'xp')),
  './attributesService': 'attributes', './resourceService': 'pools', './turnBankService': 'bank',
  './guildTaxService': 'tax', './premiumEntitlement': 'premium',
  './equipmentService': stub(`import {prisma} from '${database}';
    export const getEquipmentStats = () => ({health: prisma.health});`),
  './guildService': stub('export function calculateTreasuryCap(){ throw Error("Unexpected treasury"); }'),
  './guildUpgradeService': stub('export const getPlayerGuildModifiers = () => ({xpBoost:0});'),
  './buffService': stub('export const consumeBuffIfActive = () => 0;'),
});
const {prisma} = await import(database);
const {AppError} = await import(errors);
const {ATTRIBUTE_TYPES: names} = await import(source.urls.types);
const {allocateAttributePoints, getPlayerProgressionState} = await import(source.urls.attributes);
const {getHpState, rest, recover} = await import(source.urls.hpService);
const {calculateHealPerTurn} = await import(source.urls.hp);
const {getResourceState, restStamina, restMana} = await import(source.urls.pools);
const {getTurnState, spendPlayerTurnsTx} = await import(source.urls.bank);
const {xpForLevel, characterLevelFromXp} = await import(source.urls.xp);
const {grantSkillXp} = await import(source.urls.grant);
const {rollGemCritBatch} = await import(source.urls.gem);
source.close();

const epoch = 1_700_000_000_000;
const id = 'fixture';
const trades = ['mining', 'woodcutting', 'foraging'];
const stats = p => names.map(name => p.attributes[name]);
const games = [];

function start({level = 1, xp = xpForLevel(level), balance = level - 1, format = 2,
  turns = 3000, age = 2999, hp = 35, hpAge = 1666, recovery = 0, champion = 0,
  full = false, seed = 12345, rev = 37, mask = 0, melee = 1, carry = 51} = {}) {
  return {
    rev, format, mask, melee, seed, forest: false, stock: Array(6).fill(0),
    player: {
      id, characterXp: BigInt(xp), characterLevel: characterLevelFromXp(xp), attributePoints: balance,
      attributes: Object.fromEntries(names.map((n, i) => [n, build.starter[i]])),
      account: {isPremium: !!champion, premiumExpiresAt: champion ? new Date(champion) : null},
      currentHp: recovery ? 0 : hp, lastHpRegenAt: new Date(epoch - hpAge),
      isRecovering: !!recovery, recoveryCost: recovery || null,
      currentStamina: full ? (melee === 100 ? 202 : 103) : 18, lastStaminaRegenAt: new Date(epoch - (rev ? 28 : 0)),
      currentMana: full ? 53 : 5, lastManaRegenAt: new Date(epoch - (rev ? 29 : 0)),
    },
    bank: {playerId: id, currentTurns: turns, regenProgress: carry, lastRegenAt: new Date(epoch - age)},
    skills: trades.map(() => ({xp: 0n, level: 1, dailyXpGained: 0, lastXpResetAt: new Date(epoch), points: 0})),
  };
}

// One private draft per submission. Check predicates and apply Prisma's
// atomic increments on the draft.
function table(row) {
  function findUnique({where}) {
    for (const [key, value] of Object.entries(where)) assert.deepEqual(row[key], value);
    return structuredClone(row);
  }
  function update({where, data}) {
    findUnique({where});
    for (const [key, value] of Object.entries(data)) {
      if (value === undefined) continue;
      if (value?.increment !== undefined) row[key] += value.increment;
      else row[key] = structuredClone(value);
    }
    return structuredClone(row);
  }
  return {findUnique, update, updateMany(query) { update(query); return {count: 1}; }};
}

function bind(s) {
  function skill({playerId_skillType: key}) {
    assert.equal(key.playerId, id);
    return s.skills[trades.indexOf(key.skillType)];
  }
  Object.assign(prisma, {
    health: build.maximum(build.starter, s.mask) - build.maximum(build.starter, 0),
    player: table(s.player), turnBank: table(s.bank),
    guildMember: {findUnique: () => null},
    playerSkill: {
      findMany: () => [{skillType: 'melee', level: s.melee}],
      findUnique: ({where}) => structuredClone(skill(where)),
      update: ({where, data}) => Object.assign(skill(where), data),
    },
    $transaction: run => run(prisma),
    $queryRaw(strings, player) {
      assert.match(strings.join('?'), /FOR UPDATE/);
      assert.equal(player, id);
      return [{id}];
    },
  });
}

function stored({rev, format, player: p, bank: b, seed, stock, skills, forest}) {
  return {
    rev, format, stats: stats(p), character_xp: Number(p.characterXp), attributes: p.attributePoints,
    turns: b.currentTurns, carry: b.regenProgress, turn_at: +b.lastRegenAt,
    champion_until: p.account.premiumExpiresAt?.getTime() ?? 0,
    hp: p.currentHp, hp_at: +p.lastHpRegenAt, recovery: p.recoveryCost ?? 0,
    stamina: p.currentStamina, stamina_at: +p.lastStaminaRegenAt,
    mana: p.currentMana, mana_at: +p.lastManaRegenAt,
    seed, stock, forest, skills: skills.map(k => ({xp: Number(k.xp), window: k.dailyXpGained,
      reset_at: +k.lastXpResetAt, points: k.points})),
  };
}

async function read(s, now) {
  bind(s);
  const player = await getPlayerProgressionState(id);
  const hp = await getHpState(id, now);
  assert.equal(player.characterLevel, characterLevelFromXp(player.characterXp));
  assert.equal(hp.maxHp, build.maximum(stats(player), s.mask));
  // As on the character sheet, preview HP-independent stats even during KO.
  const c = build.combat(stats(player), hp.currentHp || 1, s.melee, s.mask);
  const melee = {Attack: c[4], Accuracy: c[5], 'Base damage': c[10] + '–' + c[11],
    Armor: c[6], Dodge: c[8], Avoidance: c[16], Speed: c[12]};
  const next = player.characterLevel < 100 ? xpForLevel(player.characterLevel + 1) : null;
  return {melee, next, heal: calculateHealPerTurn(player.attributes.vitality),
    api: {'player/attributes': player, hp, turns: await getTurnState(id, now),
    resources: await getResourceState(id, now)}};
}

// Only the first outbound trip and fresh level-one nodes. Base yield one,
// 30 turns and 5 XP per action, no event or equipment luck. The full route
// matrix lives in field-reference.mjs. Character awards come from xpService.
async function activity(s, action, form, now) {
  if (action === 'travel') {
    assert.ok(!s.forest && form.destination === 1);
    await spendPlayerTurnsTx(prisma, id, 50, now);
    s.forest = true;
    return 50;
  }
  assert.equal(action, 'gather');
  const {node, turns} = form;
  const actions = turns / 30;
  assert.ok(s.forest && !s.stock[node] && !s.mask && !s.player.account.isPremium);
  assert.ok(Number.isInteger(actions) && actions > 0 && actions <= 80);
  await spendPlayerTurnsTx(prisma, id, turns, now);
  const grant = await grantSkillXp(id, trades[node], actions * 5, now);
  s.skills[node].points += grant.skillPointsGained;
  assert.equal(s.player.attributePoints, grant.attributePointsAfter);
  const rolls = Array.from({length: actions}, () => {
    s.seed = (Math.imul(s.seed, 1664525) + 1013904223) >>> 0;
    return s.seed / 2**32;
  });
  s.stock[node] = actions;
  s.stock[node + 3] = rollGemCritBatch({skillLevel: 1, nodeLevel: 1, luckStat: 0}, actions, rolls).gemsFound;
  return turns;
}

async function apply(s, action, form, now) {
  bind(s);
  if (form.rev !== s.rev) throw new AppError(409, 'Stale', 'STALE_FORM');
  if (action === 'allocate') {
    const {attribute, points} = form;
    // Numeric ID and transport checks belong to the local browser form.
    if (![attribute, points].every(x => x === (x >>> 0))) throw new AppError(400, 'Form', 'INVALID_FORM');
    if (!names[attribute]) throw new AppError(400, 'ID', 'INVALID_ATTRIBUTE');
    const result = await allocateAttributePoints(id, names[attribute], points);
    assert.deepEqual(result, await getPlayerProgressionState(id));
    return 0;
  }
  if (action === 'recover') return (await recover(id, now)).turnsSpent;
  if (action === 'rest') {
    const result = await [rest, restStamina, restMana][form.pool](id, form.turns, now);
    // Keep fractional healing through the service's turn charge. Truncate
    // only at the boundary where the local game writes an integer.
    s.player.currentHp = Math.trunc(s.player.currentHp);
    return result.turnsSpent;
  }
  return activity(s, action, form, now);
}

async function campaign(group, s, requests) {
  const initial = stored(s);
  let now = new Date(epoch);
  const before = await read(s, now);
  const steps = [];
  for (const [action, fields, expected = null, elapsed = 0] of requests) {
    const draft = structuredClone(s);
    const form = {rev: s.rev - Number(expected === 'STALE_FORM'), ...fields};
    now = new Date(+now + elapsed);
    const prior = elapsed ? await read(s, now) : steps.at(-1)?.after ?? before;
    let code = null, status = 200, spent = 0;
    try {
      spent = await apply(draft, action, form, now);
      draft.rev++;
      if (draft.format === 1) draft.format = 2;
      s = draft;
    } catch (err) {
      if (!(err instanceof AppError)) throw err;
      ({code, status} = err);
      assert.deepEqual(draft, s);
    }
    assert.equal(code, expected, group + ' ' + action);
    const after = await read(s, now);
    assert.equal(prior.api.turns.currentTurns - after.api.turns.currentTurns, spent);
    if (code) assert.deepEqual(after, prior);
    if (action !== 'allocate') {
      const a = prior.api['player/attributes'], b = after.api['player/attributes'];
      assert.equal(b.attributePoints - a.attributePoints, b.characterLevel - a.characterLevel);
      if (action !== 'gather') assert.deepEqual(a, b);
    }
    steps.push({action, form, code, status, spent, now: +now, reopened: elapsed ? prior : null,
      stored: stored(s), after});
  }
  games.push({group, initial, before, steps});
}

const empty = 'INSUFFICIENT_ATTRIBUTE_POINTS';
const stale = 'STALE_FORM';
const spend = (attribute, points, code, delay) => ['allocate', {attribute, points}, code, delay];
const pause = (turns, pool = 0, code, delay) => ['rest', {turns, pool}, code, delay];
const wake = (code, delay) => ['recover', {}, code, delay];
const travel = ['travel', {destination: 1}];
const gather = (node, turns) => ['gather', {node, turns}];

// Begin with no XP or spendable points. Three separate grants reach 270
// character XP, crossing two thresholds with a spend between them.
await campaign('earned', start({rev: 0, turns: 86400, recovery: 125, age: 0, hpAge: 0, carry: 0}), [
  spend(0, 1, empty), wake(), travel, gather(0, 1800), spend(1, 1), spend(1, 1, stale),
  gather(1, 1800), spend(0, 1, empty), gather(2, 1800), spend(0, 1), pause(3, 0, null, 1667),
]);
await campaign('legacy-1', start({format: 1}), [
  spend(1, 1, empty), travel, gather(0, 2400), spend(1, 1), spend(1, 1, stale, 1),
]);
await campaign('threshold', start({level: 2, xp: xpForLevel(3) - 1, seed: 2052}), [
  spend(4, 1), travel, gather(0, 30), spend(5, 1), spend(5, 1, stale, 1000), pause(2),
]);
await campaign('mixed', start({level: 31, champion: epoch + 1}), [
  spend(0, 0, 'INVALID_POINTS'), spend(6, 1, 'INVALID_ATTRIBUTE'), spend(0xffffffff, 1, 'INVALID_ATTRIBUTE'),
  spend(1, -1, 'INVALID_FORM'), spend(1, 1.5, 'INVALID_FORM'), spend(1, 2**32, 'INVALID_FORM'),
  ['allocate', {attribute: 1}, 'INVALID_FORM'], spend(1, 0xffffffff, empty),
  spend(1, 4), spend(1, 4, stale), spend(0, 2), pause(2, 1), spend(2, 3), spend(3, 5),
  spend(4, 6), spend(5, 9), pause(1, 2, null, 1), spend(5, 2, empty), spend(5, 1),
  pause(3), pause(95042), pause(1, 0, 'FULLY_RESTED'), spend(0, 1, empty),
]);
for (const turns of [124, 125]) {
  await campaign('knockout-' + turns, start({level: 100, recovery: 125, turns, age: 0, hpAge: 31_536_001_000}), [
    spend(0, 99), pause(1, 0, 'IS_RECOVERING'), ...(turns === 124 ? [wake('INSUFFICIENT_TURNS')] : []),
    wake(null, turns === 124 ? 1000 : 0), wake('NOT_RECOVERING'), pause(1, 0, 'INSUFFICIENT_TURNS'),
  ]);
}
await campaign('limits', start({level: 100, full: true, hp: 1, hpAge: 999}), [
  spend(0, 94), pause(1), spend(0, 1), pause(2, 0, null, 999), spend(0, 1), pause(3),
  spend(0, 3), spend(0, 3, stale, 1001), pause(95042), pause(1, 0, 'FULLY_RESTED'),
]);
for (const attribute of names.keys()) {
  await campaign('single-' + names[attribute], start({level: 100, hp: 125, full: true}), [
    spend(attribute, 100, empty), spend(attribute, 99), spend(attribute, 1, empty, 1),
  ]);
}
// Legacy history and gear bytes are supplied by the same Python builders
// as the restart checks. The saved balance may differ from level minus one.
for (let format = 2; format <= 10; format++) {
  await campaign('legacy-' + format, start({format, level: 8, balance: 3,
    melee: format >= 4 ? 100 : 1, mask: format >= 7 && format !== 8 ? 15 : 0, hp: format >= 7 ? 130 : 125,
    hpAge: 0, full: true}), [
    spend(0, 4, empty), spend(0, 1), spend(1, 2), spend(1, 2, stale, 1),
    // Removing the kit in PR8 only hid five stored HP. The new cap reveals them.
    pause(1, 0, format === 8 ? 'FULLY_RESTED' : null),
  ]);
}
await campaign('equipped-limit', start({format: 7, level: 100, mask: 15, melee: 100, full: true}), [
  spend(0, 99), pause(95042), pause(1, 0, 'FULLY_RESTED', 1),
]);
console.log(JSON.stringify({revision, epoch, names, games}));
