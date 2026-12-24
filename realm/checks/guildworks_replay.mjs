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

const roles = [null, 'member', 'officer', 'leader'];
const bits = [0, 1];
const cell = new DataView(new ArrayBuffer(8));
const word = x => { cell.setFloat64(0, x); return cell.getBigUint64(0); };
const effects = ['xpBoost', 'gatheringYield', 'craftingCrit', 'combatDamage', 'defenseBoost',
  'travelCostReduction', 'repairCostReduction'];
const twoDays = 172800000;

/// One guild 'g' in which 'me' has this role, or none.
function guild(db, role, data) {
  db.reset();
  db.player.create({data:{id:'me', turns:1e9}});
  db.guild.create({data:{id:'g', leaderId:'me', ...data}});
  if (role) db.guildMember.create({data:{guildId:'g', playerId:'me', role:roles[role]}});
}

async function buying({db, clock, outcome, upgrades, constants}, answer) {
  const kinds = [...constants.GUILD_UPGRADE_DEFINITIONS.map(d => d.key), 'unknown'];
  for (const [kind, tier, role, own, level, spare, running] of
    product(range(0, 5), [0, 1, 2, 10, 25, 26], range(0, 3), bits, [1, 9, 10, 24, 25], [-1, 0, 7], bits)) {
    const cost = constants.GUILD_UPGRADE_DEFINITIONS[kind]?.tiers.find(t => t.level === tier)?.cost ?? 100;
    guild(db, role, {level, treasuryTurns:cost + spare});
    // An upgrade that ends now no longer runs. Another kind never matters.
    const row = {guildId:'g', upgradeType:kinds[kind], expiresAt:new Date(clock.now + running)};
    db.guildUpgrade.create({data:row});
    db.guildUpgrade.create({data:{...row, upgradeType:'other', expiresAt:new Date(clock.now + 9)}});
    const code = await outcome(() => upgrades.activateUpgrade('me', own ? 'g' : 'h', kinds[kind], tier));
    answer('BUY', [kind, tier, role, own, level, cost + spare, running], code);
    if (code) continue;
    answer('PRICE', [kind, tier], cost + spare - db.rows('guild')[0].treasuryTurns);
    assert.equal(db.rows('guildUpgrade')[2].expiresAt.getTime(), clock.now + 7200000);
  }
}

// Every part of a bonus as the original adds it up for one member.
async function bonuses({db, clock, upgrades, constants}, answer) {
  const kinds = constants.GUILD_UPGRADE_DEFINITIONS, projects = constants.GUILD_PROJECT_DEFINITIONS.map(d => d.key);
  const paths = [null, ...constants.GUILD_SPECIALIZATION_DEFINITIONS.map(d => d.path)];
  const builds = [[], ...projects.map((_, i) => [i]), [0, 3, 7], [1, 4, 8], [2, 5, 9], range(0, 9)];
  async function read(idle, active, tiers, built, path, level) {
    guild(db, 1, {specialization:paths[path], level});
    db.guildMember.update({where:{playerId:'me'}, data:{lastActiveAt:new Date(clock.now - idle)}});
    for (let i = 1; i < active; i++) db.guildMember.create({data:{guildId:'g', playerId:'p' + i}});
    db.guildMember.create({data:{guildId:'g', playerId:'gone', lastActiveAt:new Date(clock.now - twoDays)}});
    tiers.forEach((tier, i) => tier && db.guildUpgrade.create({data:{guildId:'g', upgradeType:kinds[i].key, tier,
      expiresAt:new Date(clock.now + 1)}}));
    for (const i of built) db.guildProject.create({data:{guildId:'g', projectKey:projects[i], status:'completed'}});
    if (built.length < 10) db.guildProject.create({data:{guildId:'g', projectKey:projects.at(-1), turnsContributed:5}});
    const found = await upgrades.getPlayerGuildModifiers('me');
    effects.forEach((name, effect) => answer('BONUS',
      [idle, active, tiers[effect] ?? 0, path, level, effect, ...built], word(found[name])));
  }
  for (const [tier, active] of product([0, 1, 10, 25], range(1, 13))) await read(0, active, Array(5).fill(tier), [], 0, 1);
  for (const [built, path, level] of product(builds, range(0, 3), [1, 9, 10, 24, 25, 39, 40])) {
    await read(twoDays - 1, 7, [25, 10, 1, 25, 10], built, path, level);
  }
  await read(twoDays, 7, [25, 25, 25, 25, 25], range(0, 9), 1, 40);
}

async function effective({db, applied, scroll, xp, constants}, answer) {
  const {fight, travel, repair, luck, harvest} = applied;
  const sizes = [0, 1, 2, 3, 9, 10, 19, 33, 50, 99, 100, 101, 333, 1000, 9999, 123456];
  const shares = [0, 0.015, 0.05, 0.1, 0.15, 0.1 + 0.05, 0.15 * 0.7, 0.3, 0.15 + 0.15 + 0.15, 0.5, 0.3 + 0.15 + 0.5];
  const scrolls = [...new Set([0, 5, 10, 20, 25, 30, 50])];
  for (const [n, share] of product(sizes, shares)) {
    const {damageMin, damageMax, defence, magicDefence} = fight({damageMin:n, damageMax:n + 1, defence:n, magicDefence:n}, share, share);
    assert.deepEqual([defence, magicDefence], [damageMin, damageMin]);
    answer('BOOST', [n, word(share)], damageMin);
    answer('BOOST', [n + 1, word(share)], damageMax);
    if (share > 0.5) continue;
    assert.equal(travel(n, share), repair(n, share));
    answer('REDUCE', [n, word(share)], travel(n, share));
  }
  for (const [n, share, percent] of product(sizes, shares, scrolls)) {
    guild(db, 0, {});
    db.playerSkill.create({data:{playerId:'me', skillType:'melee', xp:0n, level:1, dailyXpGained:0, lastXpResetAt:new Date()}});
    db.player.update({where:{id:'me'}, data:{}});
    Object.assign(db.rows('player')[0], {characterXp:0n, characterLevel:1, attributePoints:0});
    scroll.value = percent / 100;
    const gained = await xp.grantSkillXp('me', 'melee', n, new Date(), share);
    // The window counts the amount before the bonus, the character the one after it.
    assert.equal(gained.newDailyXpGained, n);
    assert.equal(gained.characterXpGain, gained.boostedXpAfterEfficiency);
    answer('TRAIN', [n, word(share), percent], gained.boostedXpAfterEfficiency);
  }
  for (const [share, percent] of product(shares, scrolls)) {
    answer('LUCK', [word(share), percent], luck(100, share, percent / 100) - 100);
    answer('HARVEST', [word(share), percent], word(harvest(share, percent / 100, 1, 1)));
  }
  assert.equal(constants.SKILL_CONSTANTS.MAX_XP_BOOST, 0.5);
}

async function weekly({db, clock, chance, contracts, reroll, outcome, constants}, answer) {
  const kinds = constants.GUILD_CONTRACT_DEFINITIONS.map(d => d.key);
  const seen = new Set();
  for (const [kind, level] of product(range(0, 7), [1, 10, 11, 25, 26, 1000])) {
    const bracket = level <= 10 ? 'low' : level <= 25 ? 'mid' : 'high';
    answer('GOAL', [kind, level], constants.GUILD_CONTRACT_DEFINITIONS[kind].targets[bracket]);
  }
  for (const [i, level] of product(range(0, 999), [1, 11, 26])) {
    guild(db, 3, {level});
    const seed = Math.imul(i, 2654435761) >>> 0;
    Object.assign(chance, {seed, draws:0});
    const rows = await contracts.getActiveContracts('g');
    assert.equal(chance.draws, 16);
    seen.add(rows.map(r => r.contractKey).join());
    answer('WEEK', [seed, level], ...rows.flatMap(r => [kinds.indexOf(r.contractKey), r.targetValue,
      r.rewardGuildXp, r.rewardTreasuryTurns, r.rewardRenown]), chance.seed);
    const drawn = chance.seed;
    // Reroll one of the three while some are already finished.
    const done = i % 4, place = i % 3, stored = db.rows('guildContract');
    if (done < 3) stored[done].status = 'completed';
    const used = stored.filter(r => r.status === 'active').map(r => kinds.indexOf(r.contractKey));
    const code = await outcome(() => reroll(db, 'me', stored[place].id));
    assert.equal(code, done === place ? 72 : 0);
    if (code) continue;
    const fresh = db.rows('guildContract').at(-1);
    assert.deepEqual([fresh.currentValue, fresh.rewardRenown, fresh.status], [0, 0, 'active']);
    answer('REROLL', [drawn, level, ...used], kinds.indexOf(fresh.contractKey),
      fresh.targetValue, fresh.rewardGuildXp, fresh.rewardTreasuryTurns, fresh.rewardRenown, chance.seed);
  }
  assert.ok(seen.size > 200);
  for (const [role, own, open] of product(range(0, 3), bits, bits)) {
    guild(db, role, {});
    db.guildContract.create({data:{id:'c', guildId:own ? 'g' : 'h', contractKey:'pvp_wins', targetValue:9,
      weekStartedAt:new Date(0), expiresAt:new Date(0), status:open ? 'active' : 'completed'}});
    answer('SPEND', [role, own && open], await outcome(() => reroll(db, 'me', 'c')));
  }
  for (const [count, amount, target] of product([0, 1, 49, 50, 999], [1, 2, 50, 5000], [1, 50, 51, 1000, 5000])) {
    if (count >= target) continue;
    guild(db, 1, {});
    db.guildContract.create({data:{guildId:'g', contractKey:'craft_rare', targetValue:target, currentValue:count,
      weekStartedAt:new Date(clock.now - 1), expiresAt:new Date(clock.now + 1)}});
    db.guildContract.update({where:{guildId:'g'}, data:{weekStartedAt:new Date(Date.UTC(2026, 0, 5))}});
    await contracts.incrementContractProgress('g', 'craft_rare', amount);
    const [row] = db.rows('guildContract');
    answer('COUNT', [count, amount, target], row.currentValue, Number(row.status === 'completed'));
  }
}

async function building({db, clock, outcome, projects, constants}, answer) {
  const definitions = constants.GUILD_PROJECT_DEFINITIONS, keys = [...definitions.map(d => d.key), 'unknown'];
  const goods = ['ore', 'ingot', 'log', 'plank', 'herb', 'leather', 'cloth'];
  const samples = goods.map(name => constants.GUILD_MATERIAL_CATEGORIES[name][0]);
  assert.deepEqual(Object.keys(constants.GUILD_MATERIAL_CATEGORIES), goods);
  definitions.forEach((d, i) => {
    answer('PROJECT', [i], d.memberTurnGoal, d.guildXpReward,
      ...goods.map(name => d.materialCosts.find(c => c.category === name)?.quantity ?? 0));
  });
  // Every set of the seven projects that others require.
  for (const [mask, project] of product(range(0, 127), range(0, 9))) {
    const built = range(0, 6).filter(i => mask >> i & 1);
    guild(db, 3, {});
    for (const i of built) db.guildProject.create({data:{guildId:'g', projectKey:keys[i], status:'completed'}});
    answer('START', [project, 3, 1, 0, ...built], await outcome(() => projects.startProject('me', 'g', keys[project])));
  }
  for (const [project, role, own, running, built] of product([0, 3, 10], range(0, 3), bits, bits, [[], [0], [0, 3]])) {
    guild(db, role, {});
    if (running) db.guildProject.create({data:{guildId:'g', projectKey:'war_room'}});
    for (const i of built) db.guildProject.create({data:{guildId:'g', projectKey:keys[i], status:'completed'}});
    answer('START', [project, role, own, running, ...built],
      await outcome(() => projects.startProject('me', own ? 'g' : 'h', keys[project])));
  }
  function running(project, role, open, turns, progress, mine) {
    guild(db, role, {treasuryTurns:500});
    db.guildProject.create({data:{id:'p', guildId:'g', projectKey:keys[project], turnsContributed:turns,
      materialsProgress:progress, status:open ? 'active' : 'completed'}});
    db.guildProjectContribution.create({data:{projectId:'p', playerId:'me', ...mine}});
  }
  for (const [amount, own, open, left, mine] of product([0, 1, 499, 500, 501, 50001], bits, bits, [0, 1, 500, 150000],
    [0, 49500, 49999, 50000])) {
    const given = 150000 - left;
    running(1, 1, open, given, {}, {turnsContributed:mine});
    const code = await outcome(() => projects.contributeTurns('me', own ? 'g' : 'h', 'p', amount));
    answer('FUND', [amount, own, open, given, 150000, mine], code);
    if (!code) assert.equal(1e9 - db.rows('player')[0].turns, Math.min(amount, left));
  }
  for (const [amount, own, open, project, left] of product([0, 1, 500, 501], bits, bits, [0, 1], [0, 400, 9000])) {
    const given = 150000 - left;
    running(project, 1, open, given, {}, {});
    const code = await outcome(() => projects.contributeTurns('me', own ? 'g' : 'h', 'p', amount, {source:'guild'}));
    answer('ENDOW', [amount, own, open, project, given, 150000, 500], code);
    if (!code) assert.equal(500 - db.rows('guild')[0].treasuryTurns, Math.min(amount, left));
  }
  for (const [amount, own, open, material, left, mine] of product([0, 1, 200, 201], bits, bits, range(0, 6), [0, 1, 300],
    [0, 199, 200])) {
    const needed = definitions[3].materialCosts.find(c => c.category === goods[material])?.quantity ?? 0;
    const given = Math.max(0, needed - left);
    running(3, 1, open, 0, {[goods[material]]:given}, {materialsContributed:{[goods[material]]:mine}});
    db.itemTemplate.create({data:{id:'t', name:samples[material]}});
    answer('SUPPLY', [amount, own, open, given, needed, mine],
      await outcome(() => projects.contributeMaterials('me', own ? 'g' : 'h', 'p', 't', amount)));
  }
}

async function paths({db, outcome, paths:service, constants}, answer) {
  const names = [null, ...constants.GUILD_SPECIALIZATION_DEFINITIONS.map(d => d.path), 'unknown'];
  assert.deepEqual(names.slice(1, 4), ['warfare', 'industry', 'discovery']);
  for (const [path, role, own, level, current, treasury] of
    product(range(0, 4), range(0, 3), bits, [9, 10], range(0, 3), [499999, 500000])) {
    for (const [verb, act, fields] of [
      ['CHOOSE', service.selectSpecialization, [path, role, own, level, current]],
      ['CHANGE', service.respecSpecialization, [path, role, own, current, treasury]]]) {
      guild(db, role, {level, specialization:names[current], treasuryTurns:treasury});
      const code = await outcome(() => act('me', own ? 'g' : 'h', names[path]));
      answer(verb, fields, code);
      const [g] = db.rows('guild');
      assert.equal(g.specialization, names[code ? current : path]);
      assert.equal(treasury - g.treasuryTurns, !code && verb === 'CHANGE' ? 500000 : 0);
    }
  }
}

await replay({
  async corpus(f, answer) {
    f.clock.now = Date.UTC(2026, 0, 7, 12);
    for (const part of [treasury, growth, buying, bonuses, effective, weekly, building, paths]) await part(f, answer);
  },
  wrong:[
    ['exactRaise', 'RAISE\t3807\t6', 'OK\t4050'],
    ['exactLower', 'LOWER\t2150\t6', 'OK\t2021'],
    ['roundedTax', 'TAX\t19\t5', 'OK\t1'],
    ['overfullTreasury', 'RECEIVE\t50\t1\t214951', 'OK\t50'],
    ['nearestThreshold', 'NEED\t2', 'OK\t349'],
    ['lateLevel', 'GAIN\t1\t99\t1', 'OK\t1\t100'],
    ['upgradeOnCredit', 'BUY\t0\t1\t2\t1\t1\t4999\t0', 'OK\t0'],
    ['earlyTier', 'BUY\t0\t10\t2\t1\t9\t10000\t0', 'OK\t0'],
    ['twoMeasures', 'REDUCE\t1\t' + word(0.5), 'OK\t0'],
    ['skipApothecary', 'START\t7\t3\t1\t0\t3', 'OK\t0'],
    ['overMemberLimit', 'FUND\t500\t1\t1\t149500\t150000\t49999', 'OK\t0'],
    ['foreignMaterial', 'SUPPLY\t1\t1\t1\t0\t0\t0', 'OK\t0'],
    ['cheapChange', 'CHANGE\t1\t3\t1\t2\t499999', 'OK\t0'],
  ],
  frozen:['9d7fdc08aa26b633bf4d0be56c95492c5c2988d702df806640d57b8c46998ee7',
    '12bd8414654f8603eb64ccb6d21a5b8a7585ea282c053e961e471f107ac851d3'],
  observed:'Pinned guild services, one call per case, and the original statements that apply each bonus.',
  supplied:'In-memory tables with the original defaults, the clock, draws of the native generator, the turn bank and the caches.',
});
