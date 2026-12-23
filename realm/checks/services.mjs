// Offline observations from the original services. Only the synthetic rows,
// fixed equipment and attributes are supplied here. No native code is loaded.
import assert from 'node:assert/strict';
import { resolve } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { database, errors, pinned, revision, shared, stub } from '../../inventory/pinned.mjs';

const game = process.argv[2] ?? fileURLToPath(new URL('../../game/', import.meta.url));
const files = {
  shared,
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
};
const engine = stub(['hp', 'stamina', 'mana', 'turns'].map(key =>
  'export * from ' + JSON.stringify(pathToFileURL(resolve(game, files[key][0])).href) + ';').join('\n'));
// Even a partial checkout must satisfy every git show from local objects.
process.env.GIT_NO_LAZY_FETCH = '1';
process.env.GIT_ALLOW_PROTOCOL = '';
const source = pinned(game, files, {
  '@pocketrealm/database': database, '@pocketrealm/shared': 'shared', '@pocketrealm/game-engine': engine,
  '../middleware/errorHandler': errors, './turnBankService': 'bank', './guildTaxService': 'tax',
  './resourceService': 'pools', './premiumEntitlement': 'premium',
  './attributesService': stub('export const normalizePlayerAttributes = a => a;'),
  './guildService': stub('export function calculateTreasuryCap(){ throw Error("Unexpected treasury access"); }'),
  './equipmentService': stub('export async function getEquipmentStats(){ return {health:0}; }'),
});
const { getHpState, rest, recover } = await import(source.urls.hpService);
const { getResourceState, restStamina, restMana } = await import(source.urls.pools);
const { getTurnState } = await import(source.urls.bank);
const { prisma } = await import(database);
const { AppError } = await import(errors);
source.close();

const epoch = Date.parse('2028-03-01T00:00:00.123Z');
const now = new Date(epoch);
const id = 'fixture';
const ago = ms => new Date(epoch - ms);

// One player, no guild or concurrent writers. Check the actual predicates and
// publish both rows together only when the transaction callback resolves.
function fixture(until, { turns = 256, carry = 0, turnAge = 0, hp = 1, hpAge = 0,
  stamina = 0, staminaAge = 0, mana = 0, manaAge = 0, recovery = 0 }) {
  const rows = {
    bank: { playerId: id, currentTurns: turns, regenProgress: carry, lastRegenAt: ago(turnAge) },
    player: {
      id, attributes: { vitality: 5 },
      account: { isPremium: until !== 0, premiumExpiresAt: until ? new Date(until) : null },
      currentHp: recovery ? 0 : hp, lastHpRegenAt: ago(hpAge),
      currentStamina: stamina, lastStaminaRegenAt: ago(staminaAge),
      currentMana: mana, lastManaRegenAt: ago(manaAge),
      isRecovering: recovery > 0, recoveryCost: recovery || null,
    },
  };
  function check(row, where) {
    for (const key of Object.keys(where)) assert.deepEqual(row[key], where[key]);
  }
  function find(row) {
    return async ({ where }) => {
      check(row, where);
      return structuredClone(row);
    };
  }
  function writable(row) {
    const update = async ({ where, data }) => {
      check(row, where);
      Object.assign(row, data);
      return structuredClone(row);
    };
    return {
      findUnique: find(row), update,
      async updateMany(query) {
        await update(query);
        return { count: 1 };
      },
    };
  }
  Object.assign(prisma, {
    player: { findUnique: find(rows.player) },
    turnBank: { findUnique: find(rows.bank) },
    playerSkill: { findMany: async () => ['melee', 'ranged', 'evasion', 'magic'].map(skillType =>
      ({ skillType, level: 1 })) },
    async $transaction(callback) {
      const draft = structuredClone(rows);
      const result = await callback({
        player: writable(draft.player), turnBank: writable(draft.bank),
        guildMember: { findUnique: async () => null },
      });
      Object.assign(rows.player, draft.player);
      Object.assign(rows.bank, draft.bank);
      return result;
    },
  });
  return () => {
    const { bank: b, player: p } = rows;
    assert.equal(p.isRecovering, p.recoveryCost !== null);
    return {
      turns: b.currentTurns, carry: b.regenProgress, turn_at: +b.lastRegenAt,
      champion_until: p.account.premiumExpiresAt?.getTime() ?? 0,
      hp: p.currentHp, hp_at: +p.lastHpRegenAt, stamina: p.currentStamina,
      stamina_at: +p.lastStaminaRegenAt, mana: p.currentMana, mana_at: +p.lastManaRegenAt,
      recovery: p.recoveryCost ?? 0,
    };
  };
}

async function reads() {
  return {
    turns: await getTurnState(id, now),
    hp: await getHpState(id, now),
    resources: await getResourceState(id, now),
  };
}

const actions = { rest, stamina: restStamina, mana: restMana, recover };
const games = [];
async function observe(group, tier, until, input, requests) {
  const snapshot = fixture(until, input);
  const initial = snapshot();
  const before = await reads();
  const steps = [];
  for (const [action, turns] of requests) {
    const previous = steps.at(-1);
    let code = null, spent = 0;
    try {
      const result = action === 'recover' ? await recover(id, now) : await actions[action](id, turns, now);
      spent = result.turnsSpent;
      assert.ok(spent > 0);
    } catch (err) {
      if (!(err instanceof AppError) || err.status !== 400 ||
          !['IS_RECOVERING', 'NOT_RECOVERING', 'RESOURCE_FULL', 'FULLY_RESTED',
            'INSUFFICIENT_TURNS'].includes(err.code)) throw err;
      code = err.code;
    }
    const stored = snapshot();
    const after = await reads();
    const prior = previous?.after ?? before;
    if (code) {
      assert.deepEqual(stored, previous?.stored ?? initial);
      assert.deepEqual(after, prior);
    } else {
      assert.equal(spent, prior.turns.currentTurns - after.turns.currentTurns);
    }
    steps.push({ action, turns, code, spent, stored, after });
  }
  games.push({ group, tier, initial, before, steps });
}

// Exercise the same offers across the entitlement boundary. Ages cross leap
// day, whole seconds in the bank and partial seconds in each independent pool.
const stale = 31_536_000_999;
const max = 95_042;
const full = { hp: 125, stamina: 103, mana: 53 };
const tiers = { free: 0, active: epoch + 1, expiresNow: epoch, expired: epoch - 1 };
for (const [tier, until] of Object.entries(tiers)) {
  const add = (group, input, ...requests) => observe(group, tier, until, input, requests);
  for (const action of Object.keys(actions)) {
    const recovery = action === 'recover';
    const test = (group, input, offer) => add(group, { recovery: recovery ? 125 : 0, ...input },
      recovery ? [action] : [action, offer]);
    await test('empty', { turns: 0 }, 1);
    await test('exact', { turns: recovery ? 125 : 7 }, 7);
    await test('short', { turns: recovery ? 124 : 6 }, 7);
    await test('full', { ...full, recovery: 0 }, max);
    await test('knockout', { recovery: 1, hpAge: stale, turns: 1 }, 1);
    await test('almostFull', { hp: 124, stamina: 102, mana: 52, turns: 1, recovery: recovery ? 2 : 0 }, max);
    await test('belowTick', { turns: 0, carry: 99, turnAge: 999, hpAge: 1666,
      staminaAge: 980, manaAge: 1941, recovery: recovery ? 1 : 0 }, 1);
    await test('atTick', { turns: 0, carry: 99, turnAge: 1000, hpAge: 1667,
      staminaAge: 981, manaAge: 1942, recovery: recovery ? 1 : 0 }, 1);
    await test('independent', { turns: 128, carry: 51, turnAge: 2999, hpAge: 43_021,
      staminaAge: 17_099, manaAge: 55_000, hp: 64, stamina: 32, mana: 8 }, 4);
    await test('passiveFull', { turnAge: stale, hpAge: stale, staminaAge: stale, manaAge: stale }, 16);
    await test('freeCap', { turns: 64_800, carry: 99, turnAge: 1999 }, max);
    await test('championCap', { turns: 95_039, carry: 90, turnAge: 1000 }, 32);
    await test('overCap', { turns: 95_041, carry: 37, turnAge: stale }, 8);
    await test('grant', { turns: 86_400, carry: 1, turnAge: 999, hpAge: 456,
      manaAge: 987, staminaAge: 654 }, 2);
  }
  for (const cost of [64_800, 64_801, 95_040, 95_041, max]) {
    await add('highCost', { turns: 95_041, carry: 99, recovery: cost, hpAge: stale }, ['recover']);
  }
  for (const pools of [{ hp: 1 }, { stamina: 0 }, { mana: 0 },
    { hp: 120, stamina: 1 }, { hp: 123, mana: 1 }, { stamina: 102, mana: 0 }]) {
    await add('combinedPrice', { ...full, ...pools, hpAge: 123, staminaAge: 456, manaAge: 789 }, ['rest', max]);
  }
  await add('accruedPrice', { turns: 0, turnAge: 10_000 }, ['rest', 11]);
  if (tier === 'active' || tier === 'expiresNow') {
    await add('sequence', { recovery: 125, turns: 128, hpAge: stale, manaAge: 5555 },
      ['rest', 1], ['stamina', 1], ['recover'], ['recover'], ['rest', 3], ['rest', 2], ['mana', 1]);
    await add('sequence', { turns: 95_041, carry: 97, turnAge: 1999, hpAge: 2222, staminaAge: 3333 },
      ['mana', 2], ['stamina', max], ['stamina', 1], ['rest', 8], ['rest', max], ['rest', 1]);
  }
}

// Date.toJSON supplies the ISO timestamps for the original resource reads.
console.log(JSON.stringify({ revision, epoch, games }));
