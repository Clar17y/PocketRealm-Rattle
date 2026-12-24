// Serial, offline calls to the original service. Only valid allocation records
// enter this fixture, so parsing copies a number record without loading Zod.
import assert from 'node:assert/strict';
import {fileURLToPath} from 'node:url';
import {database, errors, pinned, shared, stub} from '../../inventory/pinned.mjs';

export const skills = ['melee', 'ranged', 'magic', 'mining', 'foraging', 'woodcutting',
  'refining', 'tanning', 'weaving', 'weaponsmithing', 'armorsmithing', 'leatherworking',
  'tailoring', 'alchemy', 'jewelcrafting'];

export async function fixture(game = fileURLToPath(new URL('../../game/', import.meta.url))) {
  process.env.GIT_NO_LAZY_FETCH = '1';
  process.env.GIT_ALLOW_PROTOCOL = 'none';
  const {urls, close} = pinned(game, {
    shared,
    talents: ['packages/shared/src/constants/talentTreeDefinitions.ts',
      '6f83f88bf1db051815c67b6d58ef241da1b0c0f5af9edb61a2f58745241acf01'],
    actions: ['packages/shared/src/constants/combatActionDefinitions.ts',
      '4955b4b4bf2927feda8507800a7db9e643c550d86316593f93685eec418b9162'],
    service: ['apps/api/src/services/skillPointService.ts',
      'f92721eee1fe6952c8f51d8c16129b272e04374cdb0d4235512cff13e7501ee2'],
  }, {
    '@pocketrealm/shared': 'shared', './gameConstants': 'shared',
    '@pocketrealm/shared/constants/talentTreeDefinitions': 'talents',
    '@pocketrealm/shared/constants/combatActionDefinitions': 'actions',
    '@pocketrealm/database': database, '../middleware/errorHandler': errors,
    '../utils/jsonColumnSchemas': stub(`
      export const skillPointAllocationsSchema = {catch: () => ({parse: row => ({...row})})};`),
    './turnBankService': stub(`
      export const spendPlayerTurnsTx = (tx, ...args) => tx.spend(...args);`),
  });
  const [service, talents, actions, {prisma}, {AppError}] = await Promise.all([
    import(urls.service), import(urls.talents), import(urls.actions), import(database), import(errors),
  ]).finally(close);
  const nodes = talents.getAllTalentNodes();
  const playerId = 'student';
  const clock = Date.UTC(2026, 0, 1);

  // Use detached records and publish both writes only if the transaction
  // resolves. No SQL locking, regeneration or live turn bank is simulated.
  async function run(before, op, index = 0, failWrite = false) {
    const {levels, allocations, turns} = before;
    const rows = Object.entries(levels).map(([skillType, level]) => {
      assert.ok(skills.includes(skillType) && Number.isInteger(level) && level >= 1 && level <= 100);
      return {skillType, level};
    });
    const playerSkill = {
      findMany({where}) {
        assert.deepEqual(where, {playerId});
        return rows.map(({level}) => ({level}));
      },
      findFirst({where}) {
        assert.equal(where.playerId, playerId);
        assert.ok(skills.includes(where.skillType));
        return rows.find(row => row.skillType === where.skillType) ?? null;
      },
    };
    const events = [];
    const injected = new Error('injected write failure');
    const saved = {allocations, turns};
    function allocationTable(record) {
      return {
        findUnique({where}) {
          assert.deepEqual(where, {playerId});
          return record.allocations ? {allocations: {...record.allocations}} : null;
        },
        create({data}) {
          assert.equal(record.allocations, undefined);
          assert.deepEqual(data, {playerId, allocations: {}});
          record.allocations = {};
          return data;
        },
      };
    }
    prisma.playerSkill = playerSkill;
    prisma.skillPointAllocation = allocationTable(saved);
    prisma.$transaction = async work => {
      const pending = structuredClone(saved);
      const tx = {
        playerSkill,
        $queryRaw(sql, id) {
          assert.equal(id, playerId);
          assert.match(sql.join('?'), /FOR UPDATE/);
          events.push('lock');
          return [];
        },
        spend(id, amount, now) {
          assert.equal(id, playerId);
          assert.equal(amount, 50_000);
          assert.equal(now.getTime(), clock);
          events.push('spend');
          if (pending.turns < amount) throw new AppError(400, 'Insufficient turns', 'INSUFFICIENT_TURNS');
          pending.turns -= amount;
        },
        skillPointAllocation: {
          ...allocationTable(pending),
          update({where, data}) {
            assert.deepEqual(where, {playerId});
            events.push('update');
            pending.allocations = {...data.allocations};
            if (failWrite) throw injected;
          },
        },
      };
      try {
        const value = await work(tx);
        Object.assign(saved, pending);
        events.push('commit');
        return value;
      } catch (error) {
        events.push('rollback');
        throw error;
      }
    };

    let result, code = 'OK';
    try {
      if (op === 'buy') result = await service.allocatePoints(playerId, nodes[index]?.id ?? 'unknown_' + index);
      else if (op === 'reset') result = await service.respecPoints(playerId, new Date(clock));
      else {
        assert.equal(op, 'read');
        result = await service.getSkillPoints(playerId);
      }
    } catch (error) {
      if (error === injected) code = 'INJECTED';
      else if (error instanceof AppError) code = error.code;
      else throw error;
    }
    const trace = [];
    if (op === 'buy' && code !== 'NODE_NOT_FOUND') trace.push('lock');
    if (op === 'reset' && code !== 'NOTHING_TO_RESPEC') trace.push('spend');
    if (trace.length) {
      if (code === 'OK' || failWrite) trace.push('update');
      trace.push(code === 'OK' ? 'commit' : 'rollback');
    }
    assert.deepEqual(events, trace);
    const state = await service.getSkillPoints(playerId);
    if (code === 'OK') assert.deepEqual(result, state);
    const changed = op !== 'read' && code === 'OK';
    const expected = !changed ? allocations ?? {} : op === 'reset' ? {} :
      {...allocations, [nodes[index].id]: nodes[index].pointCost};
    assert.deepEqual(state.allocations, expected);
    assert.equal(saved.turns, turns - (changed && op === 'reset' ? 50_000 : 0));
    const available = await service.getUnlockedActions(playerId);
    assert.equal(new Set(available).size, available.length);
    assert.deepEqual(available, [...actions.ALWAYS_AVAILABLE_ACTION_IDS, ...state.unlockedActions]);
    return {code, state, available, after: {levels, allocations: state.allocations, turns: saved.turns}};
  }
  return {nodes, run, base: [...actions.ALWAYS_AVAILABLE_ACTION_IDS],
    registry: Object.keys(actions.BASE_ACTION_DEFINITIONS)};
}
