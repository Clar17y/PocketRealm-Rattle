// Node 24. node realm/checks/guildhall_replay.mjs (PROBE | --reference-only) [--game PATH]
// Whole histories of a group: the same acts through the pinned services and the
// native state, with every guild, seat, request and new log line after each act
// and now and then the three lists of guilds in the rankings.
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {fileURLToPath} from 'node:url';
import {revision} from '../../inventory/pinned.mjs';
import {replay} from './guild-reference.mjs';

const HISTORIES = 40, ACTS = 400, LISTED = 8, CROWD = 64, DAY = 86400000;
const roles = [null, 'member', 'officer', 'leader'];
const modes = ['open', 'request_to_join', 'closed'];
const states = ['pending', 'accepted', 'rejected'];
const goods = ['ore', 'ingot', 'log', 'plank', 'herb', 'leather', 'cloth'];
const names = ['Iron Oath', 'iron oath', 'Dawn', 'DAWN', 'Moon Guard', 'Ab', 'Long'.repeat(8), 'Long'.repeat(8) + '!'];
const tags = ['IO', 'DAWN', 'MG', 'X', 'ABCDE', 'LONG'];
const texts = ['', 'We march at dawn.', 'x'.repeat(200), 'x'.repeat(201)];

/// The names of all materials, consumables, weapons and named pieces of the original.
function items() {
  const at = process.argv.indexOf('--game');
  const game = at > 0 ? process.argv[at + 1] : fileURLToPath(new URL('../../game/', import.meta.url));
  const source = execFileSync('git', ['-C', game, 'show', revision + ':packages/database/prisma/seed-data/items.ts'],
    {timeout:10000, maxBuffer:1 << 24});
  assert.equal(createHash('sha256').update(source).digest('hex'), '1acabc968c8c4ca7fdad80b22a12c32fe106dcc286a0dfce9755b5d20bdf5444');
  return [...source.toString().matchAll(/\b(?:IDS\.[\w.]+, |name: )(['"])(.*?)\1/g)].map(found => found[2]);
}

// Which act comes next. Independent of the draws of the game.
function dice(seed) {
  let state = seed >>> 0;
  const next = () => {
    state = state + 0x6d2b79f5 >>> 0;
    let t = Math.imul(state ^ state >>> 15, state | 1);
    t ^= t + Math.imul(t ^ t >>> 7, t | 61);
    return ((t ^ t >>> 14) >>> 0) / 2 ** 32;
  };
  const upTo = n => Math.floor(next() * (n + 1));
  return {upTo, pick:list => list[upTo(list.length - 1)], often:p => next() < p};
}

const totals = {};

async function corpus(f, record) {
  const {db, clock, chance, outcome, guilds, members, tax, upgrades, contracts, projects, paths, ranks, constants} = f;
  const kinds = constants.GUILD_CONTRACT_DEFINITIONS.map(d => d.key);
  const upgradeKeys = constants.GUILD_UPGRADE_DEFINITIONS.map(d => d.key);
  const projectKeys = constants.GUILD_PROJECT_DEFINITIONS.map(d => d.key);
  const pathKeys = [null, ...constants.GUILD_SPECIALIZATION_DEFINITIONS.map(d => d.path)];
  const player = i => 'P' + String(i).padStart(2, '0');
  const byNumber = text => Number(text.slice(1));
  let count, numbers, peaks;

  const seat = i => db.rows('guildMember').find(m => m.playerId === player(i));
  const row = id => db.rows('guild').find(g => g.id === id);
  const number = id => numbers.indexOf(id) + 1;
  const guildId = n => numbers[n - 1] ?? 'missing';
  const week = (id, now) => db.rows('guildContract').filter(c => c.guildId === id && +c.weekStartedAt >= monday(now));
  const monday = now => contracts.getWeekStart(new Date(now)).getTime();
  // The contracts of the last drawn week, which may be over.
  function drawn(id) {
    const all = db.rows('guildContract').filter(c => c.guildId === id);
    const last = Math.max(...all.map(c => +c.weekStartedAt));
    return all.filter(c => +c.weekStartedAt === last);
  }
  const running = id => db.rows('guildProject').find(p => p.guildId === id && p.status === 'active');

  function shown(now) {
    const amounts = held => goods.map(name => held?.[name] ?? 0).join('-');
    const seats = Array.from({length:count}, (_, i) => {
      const m = seat(i + 1);
      const own = m ? [number(m.guildId), roles.indexOf(m.role), +m.joinedAt, +m.lastActiveAt, m.totalTurnsContributed] : [0, 0, 0, 0, 0];
      return [...own, ...peaks[i]].join(' ');
    });
    const requests = db.rows('guildJoinRequest').map(r =>
      [number(r.guildId), byNumber(r.playerId), +r.createdAt, states.indexOf(r.status)].join(' '));
    const halls = db.rows('guild').map(g => {
      const mine = name => db.rows(name).filter(r => r.guildId === g.id);
      const boosts = upgradeKeys.flatMap((key, k) => mine('guildUpgrade')
        .filter(u => u.upgradeType === key && +u.expiresAt > now).map(u => [k, u.tier, +u.expiresAt].join('-')));
      const project = mine('guildProject').filter(p => p.status === 'active').map(p => {
        const shares = db.rows('guildProjectContribution').filter(c => c.projectId === p.id)
          .map(c => [byNumber(c.playerId), c.turnsContributed, amounts(c.materialsContributed)].join('-'));
        return [projectKeys.indexOf(p.projectKey), +p.startedAt, p.turnsContributed, amounts(p.materialsProgress)].join('-') +
          ' ' + shares.join(' ');
      });
      return [
        [number(g.id), byNumber(g.leaderId), modes.indexOf(g.recruitmentMode), g.minLevelRequirement, g.taxRate, g.level,
          pathKeys.indexOf(g.specialization)].join(' '),
        [g.name, g.tag, g.description ?? ''].join('|'),
        [+g.createdAt, g.xp, g.renown, g.treasuryTurns, mine('guildContract').filter(c => c.status === 'completed').length].join(' '),
        boosts.join(' '),
        drawn(g.id).map(c => [kinds.indexOf(c.contractKey), c.targetValue, c.currentValue, Number(c.status === 'completed'),
          c.rewardGuildXp, c.rewardTreasuryTurns, c.rewardRenown].join('-')).join(' '),
        project.join(' '),
        mine('guildProject').filter(p => p.status === 'completed')
          .map(p => [projectKeys.indexOf(p.projectKey), +p.startedAt, +p.completedAt].join('-')).join(' '),
        mine('guildLog').slice(-12).reverse().map(l => +l.createdAt + ' ' + l.message).join('|'),
      ].join(';');
    });
    return [seats.join(','), requests.join(','), halls.join('#'), chance.seed];
  }

  /// The lists that this player sees after a refresh. The original finds nobody's own place in them.
  async function lists(i, aroundMe) {
    await ranks.refreshAllLeaderboards();
    const seen = [];
    for (const {slug} of ranks.getCategories().groups.find(g => g.name === 'Guilds').categories) {
      const {totalPlayers, myRank, entries} = await ranks.getLeaderboard(slug, player(i), aroundMe);
      assert.equal(myRank, null);
      seen.push(totalPlayers + ';' + entries.map(e =>
        [e.rank, number(e.playerId), e.score, e.characterLevel, e.username].join(' ')).join(','));
      const ties = new Set(entries.map(e => e.score)).size < entries.length;
      for (const [name, met] of [['empty', !totalPlayers], ['tied', ties], ['cut', totalPlayers > entries.length]]) {
        if (met) totals[name + ' lists'] = (totals[name + ' lists'] ?? 0) + 1;
      }
    }
    assert.equal(seen.length, 3);
    record('RANKS', [], ...seen);
    totals.lists = (totals.lists ?? 0) + 3;
  }

  // What an ordinary action of this member calls, in the original's order.
  async function work(i, [taxed, wins, kills, crafts, rares, gathers, explored, signups, rounds, duels]) {
    const id = seat(i).guildId, step = (kind, n) => contracts.incrementContractProgress(id, kind, n);
    await tax.applyGuildTaxTx(db, player(i), taxed);
    for (let n = 0; n < wins; n++) {
      await guilds.addGuildXp(id, constants.GUILD_CONSTANTS.XP_PER_MOB_KILL);
      await step('kill_count', 1);
      await step('kill_family', 1);
    }
    await step('kill_count', kills);
    await step('kill_family', kills);
    if (crafts) await guilds.addGuildXp(id, constants.GUILD_CONSTANTS.XP_PER_CRAFT * crafts);
    await step('craft_items', crafts);
    await step('craft_rare', rares);
    await step('gather_actions', gathers);
    await step('exploration_turns', explored);
    await step('boss_rounds', signups);
    for (let n = 0; n < rounds; n++) await guilds.addGuildXp(id, constants.GUILD_CONSTANTS.XP_PER_BOSS_ROUND);
    await step('pvp_wins', duels);
  }

  /// The service call of one act. A member without a guild never reaches some.
  function call(i, verb, a) {
    const me = player(i), mine = seat(i), id = mine?.guildId ?? 'missing', other = n => player(n);
    const project = key => { const p = running(id); return p?.projectKey === projectKeys[key] ? p.id : 'missing'; };
    switch (verb) {
      case 'FOUND': return outcome(() => guilds.createGuild(me, a[0], a[1], a[2] || null));
      case 'WORK': return mine ? outcome(() => work(i, a)) : 14;
      case 'TURNS': return outcome(() => projects.contributeTurns(me, id, project(a[0]), a[1]));
      case 'GOODS': return outcome(() => projects.contributeMaterials(me, id, project(a[0]), goods[a[1]], a[2]));
      case 'REROLL': return outcome(() => f.reroll(db, me, mine ? drawn(id)[a[0]]?.id ?? 'missing' : 'missing'));
      case 'JOIN': return outcome(() => members.joinGuild(me, guildId(a[0])));
      case 'ASK': return outcome(() => members.requestJoinGuild(me, guildId(a[0])));
      case 'ANSWER': return outcome(() => members.respondToJoinRequest(me, db.rows('guildJoinRequest')
        .find(r => r.guildId === id && r.playerId === other(a[0]))?.id ?? 'missing', !!a[1]));
      case 'LEAVE': return outcome(() => members.leaveGuild(me));
      case 'REMOVE': return outcome(() => members.kickMember(me, other(a[0])));
      case 'PROMOTE': return outcome(() => members.promoteMember(me, other(a[0])));
      case 'DEMOTE': return outcome(() => members.demoteMember(me, other(a[0])));
      case 'HAND': return outcome(() => members.transferLeadership(me, other(a[0])));
      case 'SETTLE': return outcome(() => guilds.updateSettings(me, guildId(a[0]),
        {recruitmentMode:modes[a[1]], minLevelRequirement:a[2], taxRate:a[3], description:a[4] || null}));
      case 'CLOSE': return outcome(() => members.disbandGuild(me, guildId(a[0])));
      case 'BUY': return outcome(() => upgrades.activateUpgrade(me, id, upgradeKeys[a[0]], a[1]));
      // The original draws while a member looks at the page.
      case 'DRAW': return !mine ? 14 : week(id, clock.now).length ? 81 : outcome(() => contracts.getActiveContracts(id));
      case 'START': return outcome(() => projects.startProject(me, id, projectKeys[a[0]]));
      case 'ENDOW': return outcome(() => projects.contributeTurns(me, id, project(a[0]), a[1], {source:'guild'}));
      case 'CHOOSE': return outcome(() => paths.selectSpecialization(me, id, pathKeys[a[0]]));
      case 'CHANGE': return outcome(() => paths.respecSpecialization(me, id, pathKeys[a[0]]));
      // An expedition of this guild. Its own rules are not part of this comparison.
      case 'CHARGE': return !mine ? 14 : outcome(() => f.expedition.launch(row(id), f.expedition.costs.indexOf(a[0]) + 1));
      case 'TEACH': return !mine ? 14 : outcome(() => assert.equal(f.expedition.lessons[Number(a[0] === 100)](id), a[0]));
    }
  }

  /// The next useful gift to a running project, now and then a useless one.
  function gift({upTo, pick, often}, i, p, key) {
    const definition = constants.GUILD_PROJECT_DEFINITIONS[key];
    const lacking = definition.materialCosts.filter(c => (p?.materialsProgress[c.category] ?? 0) < c.quantity);
    if (often(0.1) || !lacking.length && p?.turnsContributed >= definition.memberTurnGoal) {
      return pick([['TURNS', [key, upTo(60000)]], ['GOODS', [key, upTo(6), upTo(300)]]]);
    }
    if (p?.turnsContributed < definition.memberTurnGoal && (often(0.4) || !lacking.length)) {
      const given = db.rows('guildProjectContribution').find(c => c.projectId === p.id && c.playerId === player(i));
      return ['TURNS', [key, Math.max(1, often(0.5) ? 50000 - (given?.turnsContributed ?? 0) : upTo(50000))]];
    }
    return ['GOODS', [key, goods.indexOf((pick(lacking) ?? definition.materialCosts[0]).category), often(0.8) ? 200 : 1 + upTo(199)]];
  }

  /// A likely act for this member, now and then a senseless one.
  function choose({upTo, pick, often}, i, n) {
    const m = seat(i), someone = () => 1 + upTo(count - 1), any = () => 1 + upTo(numbers.length);
    const known = m ? number(m.guildId) : 0, open = m && running(m.guildId);
    const key = open ? projectKeys.indexOf(open.projectKey) : upTo(9);
    // Half of the groups first gather in one open guild.
    if (n < 0) return i > 1 ? ['JOIN', [1]] : n < -count ? ['FOUND', ['Iron Oath', 'IO', '']] : ['SETTLE', [1, 0, 0, 5, '']];
    if (!m && !often(0.1)) {
      const roll = upTo(9);
      if (roll < 1 || !numbers.length) return ['FOUND', [pick(names), pick(tags), pick(texts)]];
      return [pick(['JOIN', 'ASK']), [any()]];
    }
    if (often(0.08)) return often(0.85) ? ['TEACH', [pick([25, 25, 100])]] : ['CHARGE', [pick(f.expedition.costs)]];
    const roll = upTo(99);
    if (roll < 34) {
      const big = often(0.3) ? 40 : 1;
      return ['WORK', [often(0.7) ? upTo(60000) : 0, often(0.4) ? upTo(4) : 0, often(0.2) ? upTo(90) * big : 0,
        often(0.3) ? upTo(400) * big : 0, often(0.2) ? upTo(5) * big : 0, often(0.3) ? upTo(500) * big : 0,
        often(0.4) ? upTo(9000) * big : 0, often(0.2) ? upTo(20) * big : 0, often(0.2) ? upTo(2) : 0, often(0.2) ? upTo(30) * big : 0]];
    }
    if (roll < 62) return open || often(0.1) ? gift({upTo, pick, often}, i, open, key) : ['START', [upTo(9)]];
    if (roll < 66) return ['START', [upTo(9)]];
    if (roll < 69) return ['ENDOW', [key, upTo(40000)]];
    if (roll < 74) return ['BUY', [upTo(4), pick([1, 10, 25])]];
    if (roll < 78) return ['DRAW', []];
    if (roll < 80) return ['REROLL', [upTo(3)]];
    if (roll < 86) return ['ANSWER', [someone(), upTo(3) ? 1 : 0]];
    if (roll < 88) return ['SETTLE', [often(0.9) ? known : any(), upTo(2), pick([0, 0, 15, 40]), pick([0, 5, 6, 7, 20, 21]), pick(texts)]];
    if (roll < 90) return ['PROMOTE', [someone()]];
    if (roll < 91) return ['DEMOTE', [someone()]];
    if (roll < 92) return ['REMOVE', [someone()]];
    if (roll < 93) return often(0.5) ? ['HAND', [someone()]] : ['LEAVE', []];
    if (roll < 94) return ['CLOSE', [often(0.2) ? known : any()]];
    if (roll < 97) return ['CHOOSE', [1 + upTo(2)]];
    return ['CHANGE', [upTo(4)]];
  }

  let levels;
  /// A new group with these character levels.
  function gather(h, ...given) {
    db.reset();
    count = given.length;
    levels = given;
    numbers = [];
    peaks = levels.map(() => [0, 0, 0, 0]);
    chance.seed = Math.imul(h + 1, 2654435761) >>> 0;
    record('NEW', [count, chance.seed], 'NEW');
    levels.forEach((level, i) => db.player.create({data:{id:player(i + 1), username:player(i + 1), characterLevel:level, turns:0}}));
    for (const id of goods) db.itemTemplate.create({data:{id, name:constants.GUILD_MATERIAL_CATEGORIES[id][0]}});
  }

  /// One act of this player through the original.
  async function act(i, turns, verb, fields) {
    db.player.update({where:{id:player(i)}, data:{turns}});
    const [level, now] = [levels[i - 1], clock.now], before = db.rows('guild').length;
    const code = await call(i, verb, fields);
    // The original checks achievements without waiting for them.
    await new Promise(done => setImmediate(done));
    if (verb === 'FOUND' && !code) numbers.push(db.rows('guild')[before].id);
    for (const [who, keys] of f.achieved.splice(0)) {
      const m = db.rows('guildMember').find(row => row.playerId === who), g = row(m.guildId);
      const values = {guildLevel:[0, g.level], guildTurnsContributed:[2, m.totalTurnsContributed],
        guildContractsCompleted:[1, db.rows('guildContract').filter(c => c.guildId === g.id && c.status === 'completed').length],
        guildMemberCount:[3, db.rows('guildMember').filter(x => x.guildId === g.id).length]};
      for (const key of keys) {
        const [k, value] = values[key], own = peaks[byNumber(who) - 1];
        own[k] = Math.max(own[k], value);
      }
    }
    record(i, [level, turns, now, verb, ...fields], code, ...shown(now));
    for (const name of [code ? 'refusals' : 'acts', verb + (code ? ' refused' : '')]) totals[name] = (totals[name] ?? 0) + 1;
    // Experience of an expedition that waits for the next other award.
    if (db.rows('guild').some(g => g.xp >= guilds.calculateXpForLevel(g.level))) totals.waiting = (totals.waiting ?? 0) + 1;
    return code;
  }

  /// Everybody leads an own guild. Some then rise, and the last ones join others.
  async function crowd() {
    gather(HISTORIES, ...Array(CROWD).fill(60));
    clock.now = Date.UTC(2026, 0, 6);
    const done = async (i, verb, fields) => assert.equal(await act(i, 1e9, verb, fields), 0);
    await lists(1, false);
    for (let i = 1; i <= CROWD; i++) {
      await done(i, 'FOUND', ['Guild ' + i, 'G' + i, '']);
      if ([1, 2, 24, 25, 26, CROWD].includes(i)) await lists(i, true);
    }
    // Renown comes with finished contracts, levels with crafts.
    for (let i = 1; i <= CROWD; i += 3) {
      await done(i, 'DRAW', []);
      await done(i, 'WORK', [0, 0, 9000 * (i % 2), i % 7 * 100, 500, 9000 * (i % 4), 90000, 0, 0, 0]);
    }
    await lists(2, true);
    for (let i = 1; i <= 4; i++) await done(i, 'SETTLE', [i, 0, 0, 5, '']);
    for (let i = CROWD, room = [0, 9, 3, 9, 6]; i > 30; i--) {
      const to = room.findIndex(n => n > 0);
      await done(i, 'CLOSE', [i]);
      if (to > 0) { room[to]--; await done(i, 'JOIN', [to]); }
      if ([40, 39, 38, 31].includes(i)) await lists(i, false);
    }
    // One guild gathers the price of another path. Below level 20 no treasury holds that much.
    await done(1, 'SETTLE', [1, 0, 0, 20, '']);
    for (let n = 0; n < 2; n++) await done(1, 'WORK', [0, 0, 0, 40000, 0, 0, 0, 0, 0, 0]);
    for (let n = 0; n < 3; n++) await done(1, 'WORK', [1000000, 0, 0, 0, 0, 0, 0, 0, 0, 0]);
    await done(1, 'CHOOSE', [1]);
    await done(1, 'CHANGE', [2]);
    assert.notEqual(await act(1, 1e9, 'CHANGE', [3]), 0);
  }

  for (let h = 0; h < HISTORIES; h++) {
    const d = dice(h + 1), size = d.pick([2, 3, 6, 15]);
    gather(h, ...Array.from({length:size}, (_, i) => i ? d.pick([9, 15, 25, 60, 60, 60]) : 60));
    clock.now = Date.UTC(2026, 0, 1) + d.upTo(9 * DAY);
    for (let n = h % 2 ? -count - 1 : 0; n < ACTS; n++) {
      clock.now += d.often(0.03) ? d.pick([DAY, 2 * DAY, 3 * DAY, 7 * DAY]) : d.upTo(2 * 3600000);
      const i = n < 0 ? Math.max(1, n + count + 1) : 1 + d.upTo(count - 1), [verb, fields] = choose(d, i, n);
      await act(i, verb === 'FOUND' && d.often(0.2) ? 49999 : 1e9, verb, fields);
      if (n % LISTED === 0) await lists(i, n % (2 * LISTED) === 0);
    }
    for (const [name, rows] of [['levels', db.rows('guild').map(g => g.level)], ['projects', db.rows('guildProject')
      .filter(p => p.status === 'completed').map(() => 1)]]) totals[name] = Math.max(totals[name] ?? 0, name === 'levels' ? Math.max(0, ...rows) : rows.length);
  }
  await crowd();
  const all = Object.values(constants.GUILD_MATERIAL_CATEGORIES).flat(), known = items();
  assert.ok(all.every(name => known.includes(name)) && known.length > 200, 'items ' + known.length);
  for (const name of new Set([...known, ...all.flatMap(x => [x.toLowerCase(), x + ' ', x.slice(1)]), 'ore', ''])) {
    const kind = goods.indexOf(constants.getCategoryForTemplate(name));
    record('KIND', [name], kind < 0 ? 'none' : kind);
    totals[kind < 0 ? 'other items' : 'materials'] = (totals[kind < 0 ? 'other items' : 'materials'] ?? 0) + 1;
  }
  return totals;
}

await replay({
  corpus,
  // One altered fact in the last act that shows a single guild with a new member,
  // and two equal guilds in the other order.
  wrong:({inputs, outputs}) => {
    const line = outputs.findLastIndex(text => text.includes('joined the guild') && !text.includes('#'));
    const TIE = /1 (\d+) (\d+) ([^,]*),2 (\d+) \2 ([^,\t]*)/;
    const tie = outputs.findLastIndex((text, i) => inputs[i].startsWith('RANKS') && TIE.test(text));
    const alter = (name, from, to) => { assert.match(outputs[line], from, name); return [name, line, outputs[line].replace(from, to)]; };
    return [
      alter('otherRefusal', /^OK\t\d+/, 'OK\t99'),
      alter('lostSeat', /([\t,])[1-9]\d* [123] /, '$10 0 '),
      alter('richerTreasury', /(;\d+ \d+ \d+ )(\d+)/, (_, a, b) => a + (Number(b) + 1)),
      alter('otherSentence', /joined the guild/, 'left the guild'),
      ['otherTie', tie, outputs[tie].replace(TIE, '1 $4 $2 $5,2 $1 $2 $3')],
    ];
  },
  frozen:['d60fc428a6fa8293222575108e669223b7f3866c270440afd42e993c668754c3',
    '2a9de4dc5fa880982dbcc50c8691ae4263ac74c1763d4b17d3c8db7262584ee8'],
  observed:'Pinned guild services, one act after another, with every table after each act, and the pinned rankings of guilds.',
  supplied:'In-memory tables with the original defaults, the sorted sets, the clock, draws of the native generator, the turn bank, materials and the caches.',
});
