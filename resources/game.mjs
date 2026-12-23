// Pinned calculator and service modules. Inject only the collaborators that
// would otherwise need storage, equipment, entitlements or guild context.
import assert from 'node:assert/strict';
import { resolve } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { database, errors, pinned, shared, stub } from '../inventory/pinned.mjs';

const game = fileURLToPath(new URL('../game/', import.meta.url));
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
const source = pinned(game, files, {
  '@pocketrealm/database': database, '@pocketrealm/shared': 'shared', '@pocketrealm/game-engine': engine,
  '../middleware/errorHandler': errors, './turnBankService': 'bank', './guildTaxService': 'tax',
  './resourceService': 'pools', './premiumEntitlement': stub('export async function getHasActivePremiumEntitlement(){ return false; }'),
  './attributesService': stub('export const normalizePlayerAttributes = a => a;'),
  './guildService': stub('export function calculateTreasuryCap(){ throw Error("Unexpected treasury access"); }'),
  './equipmentService': stub('export async function getEquipmentStats(){return {health:0};}'),
});
export const hp = await import(source.urls.hp);
export const stamina = await import(source.urls.stamina);
export const mana = await import(source.urls.mana);
export const tax = await import(source.urls.tax);
const { rest } = await import(source.urls.hpService);
const { prisma } = await import(database);
source.close();

// Concurrent calls are deliberately excluded. Each request gets a fresh,
// isolated in-memory row, with no elapsed time, no equipment, and no tax.
export async function restProbe({ vitality = 1, skill = 2, magic = 1, currentHp = 105,
  currentStamina = 106, currentMana = 53, turns, bank = 100, match = true, recovering = false }) {
  const now = new Date('2026-12-01T00:00:00.000Z');
  const initial = {
    currentHp, currentStamina, currentMana, attributes: { vitality }, isRecovering: recovering,
    lastHpRegenAt: now, lastStaminaRegenAt: now, lastManaRegenAt: now,
  };
  let stored = initial;
  let turnsLeft = bank;
  let proposed = null;
  let proposedCharge = null;
  Object.assign(prisma, {
    player: { findUnique: async () => ({ ...stored }) },
    playerSkill: { findMany: async () => ['melee', 'ranged', 'evasion', 'magic'].map(skillType =>
      ({ skillType, level: skillType === 'magic' ? magic : skill })) },
    async $transaction(callback) {
      const row = { currentTurns: bank, regenProgress: 0, lastRegenAt: now };
      const result = await callback({
        guildMember: { findUnique: async () => null },
        turnBank: {
          findUnique: async () => ({ ...row }),
          async updateMany({ where, data }) {
            assert.deepEqual(where, { playerId: 'fixture', ...row });
            proposedCharge = bank - data.currentTurns;
            Object.assign(row, data);
            return { count: 1 };
          },
        },
        player: { async updateMany({ where, data }) {
          assert.deepEqual(where, { id: 'fixture', currentHp, currentStamina, currentMana,
            lastHpRegenAt: now, lastStaminaRegenAt: now, lastManaRegenAt: now, isRecovering: false });
          proposed = [data.currentHp, data.currentStamina, data.currentMana];
          return { count: Number(match) };
        } },
      });
      assert.ok(proposed);
      stored = { ...initial, currentHp: proposed[0], currentStamina: proposed[1], currentMana: proposed[2] };
      turnsLeft = row.currentTurns;
      return result;
    },
  });
  try {
    const result = await rest('fixture', turns, now);
    assert.equal(result.turnsSpent, bank - turnsLeft);
    return { turns, charged: result.turnsSpent, proposed, turnsLeft };
  } catch (err) {
    if (!['INSUFFICIENT_TURNS', 'HP_STATE_CHANGED', 'IS_RECOVERING', 'FULLY_RESTED',
      'INVALID_TURNS'].includes(err.code)) throw err;
    assert.equal(stored, initial);
    assert.equal(turnsLeft, bank);
    return { turns, code: err.code, proposedCharge, proposed, turnsLeft };
  }
}
