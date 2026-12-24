// Node 24. node realm/checks/guildworks_replay.mjs (PROBE | --reference-only) [--game PATH]
import assert from 'node:assert/strict';
import {product, replay} from './guild-reference.mjs';

const range = (from, to) => Array.from({length:to - from + 1}, (_, i) => from + i);

// Round amounts and both sides of every rounding step up to 200 turns.
const usual = [...range(0, 200), 249, 250, 251, 999, 1000, 1001, 9999, 10000, 50000, 99999, 100000, 199999,
  200000, 1000000];

/// Every amount up to 200,000 whose binary64 result differs from exact arithmetic.
function inexact(rate) {
  const left = 100 - rate;
  return range(1, 200000).filter(turns => Math.ceil(turns / (1 - rate / 100)) !== Math.ceil(turns * 100 / left)
    || Math.floor(turns * (1 - rate / 100)) !== Math.floor(turns * left / 100));
}

async function treasury({db, guilds, tax, constants}, answer) {
  const bounds = [1, 2, 9, 10, 20, 25, 40, 1000];
  for (const level of bounds) answer('VAULT', [level], guilds.calculateTreasuryCap(level));
  const surprising = [];
  for (const rate of range(0, constants.GUILD_CONSTANTS.MAX_TAX_RATE)) {
    db.reset();
    db.guild.create({data:{id:'g', leaderId:'me', taxRate:rate}});
    db.guildMember.create({data:{guildId:'g', playerId:'me'}});
    const odd = inexact(rate);
    if (odd.length) surprising.push(rate, odd.length);
    for (const turns of new Set([...usual, ...odd])) {
      const paid = await tax.applyGuildTaxTx(db, 'me', turns);
      assert.equal(paid.postTaxAmount, turns - paid.taxAmount);
      answer('TAX', [turns, rate], paid.taxAmount);
      answer('RAISE', [turns, rate], tax.calculateInflatedCost(turns, rate));
      answer('LOWER', [turns, rate], tax.calculateEffectiveTurns(turns, rate));
    }
  }
  assert.deepEqual(surprising, [6, 223, 7, 917]);

  // The member pays the whole tax. Only what fits arrives and counts as given.
  for (const [level, room, amount] of product(bounds, [-40000, -1, 0, 1, 49, 50, 51, 9000], [0, 1, 50, 10000])) {
    db.reset();
    const treasuryTurns = guilds.calculateTreasuryCap(level) - room, joined = new Date(5);
    db.guild.create({data:{id:'g', leaderId:'me', taxRate:5, level, treasuryTurns}});
    db.guildMember.create({data:{guildId:'g', playerId:'me', lastActiveAt:joined}});
    assert.equal((await tax.applyGuildTaxTx(db, 'me', amount * 20)).taxAmount, amount);
    const [guild] = db.rows('guild'), [member] = db.rows('guildMember');
    const arrived = guild.treasuryTurns - treasuryTurns;
    assert.equal(member.totalTurnsContributed, arrived);
    assert.deepEqual(member.lastActiveAt, arrived ? new Date() : joined);
    answer('RECEIVE', [amount, level, treasuryTurns], arrived);
  }
}

async function growth({db, guilds}, answer) {
  for (const level of range(0, 1000)) answer('NEED', [level], guilds.calculateXpForLevel(level));
  for (const [level, before, amount] of product([1, 2, 9, 10, 24, 25, 39, 40, 999], [0, 1, 99], [0, 1, 50, 100, 448, 2000])) {
    for (const xp of [before, guilds.calculateXpForLevel(level) - 1 - before]) {
      if (xp < 0 || level === 999 && amount > 1) continue;
      db.reset();
      db.guild.create({data:{id:'g', leaderId:'me', level, xp:BigInt(xp)}});
      const grown = await guilds.addGuildXp('g', amount);
      const lines = db.rows('guildLog').map(line => line.message);
      assert.deepEqual(lines, grown.level > level ? ['Guild reached level ' + grown.level] : []);
      answer('GAIN', [level, xp, amount], grown.level, grown.xp);
    }
  }
}

await replay({
  async corpus(f, answer) {
    f.clock.now = Date.UTC(2026, 0, 7, 12);
    for (const part of [treasury, growth]) await part(f, answer);
  },
  wrong:[
    ['exactRaise', 'RAISE\t3807\t6', 'OK\t4050'],
    ['exactLower', 'LOWER\t2150\t6', 'OK\t2021'],
    ['roundedTax', 'TAX\t19\t5', 'OK\t1'],
    ['overfullTreasury', 'RECEIVE\t50\t1\t214951', 'OK\t50'],
    ['nearestThreshold', 'NEED\t2', 'OK\t349'],
    ['lateLevel', 'GAIN\t1\t99\t1', 'OK\t1\t100'],
  ],
  frozen:['78c0befdd7b8073158e329a43c6eb62739917af29d058caa332ca480ac5cd539',
    'fa5c2177c21bf96c31ad40f017a84a7ddda052bf5ce91e95f952fbdb0415bee7'],
  observed:'Pinned guild services, one call per case.',
  supplied:'In-memory tables with the original defaults, the clock, the turn bank and the caches.',
});
