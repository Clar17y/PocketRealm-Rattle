// Synthetic store for the original grant service and its pinned calculator.
import assert from 'node:assert/strict';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { resolve } from 'node:path';
import { database, pinned, shared, stub } from '../inventory/pinned.mjs';

const game = fileURLToPath(new URL('../game/', import.meta.url));
const playerTypes = ['packages/shared/src/types/player.types.ts',
  'f2b754d62288280cb072c6f7edfa987efceebebe87350d0c2acc93e89dcad460'];
const moduleUrl = path => JSON.stringify(pathToFileURL(resolve(game, path)).href);
// Node's built-in type stripper retains the two unmarked type-only imports.
const sharedUrl = stub('export * from ' + moduleUrl(shared[0]) + '; export * from ' + moduleUrl(playerTypes[0])
  + '; export const SkillType = undefined, SkillXpResult = undefined;');
const source = pinned(game, {
  shared, playerTypes,
  xp: ['packages/game-engine/src/skills/xpCalculator.ts',
    'adb6c39f952fa4adb86d7bbd7bc393189eed5baec9c3562fb11fbfb373b68e54'],
  service: ['apps/api/src/services/xpService.ts',
    '75d55de977d0e104ddaf632159273cceb96a2ea6d288fa69509b9753c0a61c2c'],
}, {
  '@pocketrealm/database': database, '@pocketrealm/shared': sharedUrl, '@pocketrealm/game-engine': 'xp',
  './guildUpgradeService': stub('export async function getPlayerGuildModifiers(){throw Error("Missing explicit boost");}'),
  './buffService': stub('export const consumeBuffIfActive = async (tx, id, key) => tx.consume(id, key);'),
});
export const xp = await import(source.urls.xp);
const types = await import(source.urls.playerTypes);
const { grantSkillXp } = await import(source.urls.service);
const { prisma } = await import(database);
source.close();

export const groups = [types.COMBAT_SKILLS, types.GATHERING_SKILLS, types.PROCESSING_SKILLS, types.CRAFTING_SKILLS];
assert.equal(xp.getWindowsPerDay(), 2);
assert.equal(xp.getWindowCap('unclassified'), xp.getWindowCap('melee'));
for (let k = 0; k < groups.length; k++) {
  const expected = k === 0 ? 7000 : 10000;
  for (const type of groups[k]) assert.equal(xp.getWindowCap(type), expected);
}

// Calls must be serialized. The lock and consumption order are observations
// about calls to this client, not a test of isolation on a real database.
export async function grant(row, index = 0) {
  const [category, skillXp, skillLevel, window, raw, guild, shop, characterXp,
    characterLevel, points, last, now, hour] = row;
  const skillType = groups[category][index % groups[category].length];
  const playerId = 'fixture';
  const instant = new Date(now), previous = new Date(last);
  let locked = false, consumed = false, skillWrite = null, playerWrite = null;
  prisma.$transaction = callback => callback({
    async $queryRaw(strings, id) {
      assert.equal(id, playerId);
      assert.match(strings.join('?'), /SELECT id FROM "players" WHERE id = \? FOR UPDATE/);
      assert.ok(!locked && !consumed);
      locked = true;
      return [{ id }];
    },
    async consume(id, key) {
      assert.equal(id, playerId);
      assert.equal(key, 'xp_boost');
      assert.ok(locked && !consumed);
      consumed = true;
      return shop / 100;
    },
    playerSkill: {
      async findUnique({ where }) {
        assert.ok(consumed);
        assert.deepEqual(where.playerId_skillType, { playerId, skillType });
        return { xp: BigInt(skillXp), level: skillLevel, dailyXpGained: window, lastXpResetAt: previous };
      },
      async update({ where, data }) {
        assert.deepEqual(where.playerId_skillType, { playerId, skillType });
        assert.equal(skillWrite, null);
        skillWrite = data;
      },
    },
    player: {
      async findUnique({ where }) {
        assert.ok(consumed);
        assert.equal(where.id, playerId);
        return { characterXp: BigInt(characterXp), characterLevel, attributePoints: points };
      },
      async update({ where, data }) {
        assert.equal(where.id, playerId);
        assert.equal(playerWrite, null);
        playerWrite = data;
      },
    },
  });
  const r = await grantSkillXp(playerId, skillType, raw, instant, guild / 100);
  const base = r.xpResult;
  const reset = xp.shouldResetWindowCap(previous, instant);
  assert.equal(base.xpGained, raw);
  assert.equal(base.leveledUp, base.newLevel > skillLevel);
  assert.equal(r.skillLeveledUp, r.newLevel > skillLevel);
  assert.equal(r.characterLeveledUp, r.characterLevelAfter > characterLevel);
  assert.equal(r.characterLevelBefore, characterLevel);
  assert.equal(skillWrite.xp, BigInt(r.newTotalXp));
  assert.equal(skillWrite.dailyXpGained, r.newDailyXpGained);
  assert.equal(skillWrite.level, r.newLevel);
  assert.equal(skillWrite.lastXpResetAt, reset ? instant : undefined);
  assert.equal(playerWrite.characterXp.increment, BigInt(r.characterXpGain));
  assert.equal(playerWrite.characterLevel, r.characterLevelAfter);
  assert.equal(points + (playerWrite.attributePoints?.increment ?? 0), r.attributePointsAfter);
  return [xp.getWindowCap(skillType), xp.getWindowIndex(new Date(2026, 0, 15, hour)), Number(reset),
    base.efficiency, base.xpAfterEfficiency, base.newLevel, r.newDailyXpGained, Number(base.atDailyCap),
    r.boostedXpAfterEfficiency, r.newTotalXp, r.newLevel, r.skillPointsGained,
    r.characterXpGain, r.characterXpAfter, r.characterLevelAfter, r.attributePointsAfter];
}
