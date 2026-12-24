// Node 24. node realm/checks/guild_replay.mjs (PROBE | --reference-only) [--game PATH]
import assert from 'node:assert/strict';
import {spawnSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {parseArgs} from 'node:util';
import {revision} from '../../inventory/pinned.mjs';
import {fixture, source_sha256} from './guild-reference.mjs';

const hash = bytes => createHash('sha256').update(bytes).digest('hex');
const encode = lines => Buffer.from(lines.join('\n') + '\n');
const roles = [null, 'member', 'officer', 'leader'];
const modes = ['open', 'request_to_join', 'closed'];
const product = (...lists) => lists.reduce((all, list) => all.flatMap(row => list.map(x => [...row, x])), [[]]);
const bits = [0, 1];

// Each case prepares the tables, calls the service once and records its answer.
export async function corpus(game) {
  const f = await fixture(game);
  const {db, outcome, guilds, members, constants} = f;
  const inputs = [], outputs = [], coverage = {}, codes = new Set();
  f.clock.now = Date.UTC(2026, 0, 7, 12);
  function record(verb, fields, code) {
    inputs.push([verb, ...fields.map(Number)].join('\t'));
    outputs.push('OK\t' + code);
    coverage[verb] = (coverage[verb] ?? 0) + 1;
    codes.add(code);
  }
  const player = (id, level = 50, turns = 0) =>
    db.player.create({data:{id, username:id, characterLevel:level, turns}});
  const guild = (id, data) => db.guild.create({data:{id, name:'Name ' + id, tag:id, leaderId:'none', ...data}});
  const seat = (playerId, guildId, role) => role && db.guildMember.create({data:{playerId, guildId, role}});
  const crowd = (guildId, count) => {
    for (let i = 0; i < count; i++) seat('extra' + i, guildId, 'member');
  };

  for (const level of [1, 2, 3, 9, 10, 11, 24, 25, 40, 99, 100, 999, 1000]) {
    inputs.push('ROOM\t' + level);
    outputs.push('OK\t' + guilds.calculateMaxMembers(level));
    coverage.ROOM = (coverage.ROOM ?? 0) + 1;
  }

  for (const [name, tag, text, level, seated, taken, turns] of
    product([2, 3, 32, 33], [1, 2, 4, 5], [0, 200, 201], [19, 20], bits, [0, 1, 2], [49999, 50000])) {
    db.reset();
    player('me', level, turns);
    guild('g', {name:'x'.repeat(name), tag:'zz'});
    if (taken === 0) db.guild.update({where:{id:'g'}, data:{name:'y'.repeat(name)}});
    // The tag alone can clash too. Case never matters.
    if (taken === 2) db.guild.update({where:{id:'g'}, data:{name:'other', tag:'t'.repeat(tag)}});
    seat('me', 'g', seated && 'member');
    const before = structuredClone(db.rows('player'));
    const code = await outcome(() => guilds.createGuild('me', 'X'.repeat(name), 'T'.repeat(tag), 'd'.repeat(text) || null));
    record('FOUND', [name, tag, text, level, seated, taken > 0, turns], code);
    if (code) { assert.deepEqual(db.rows('player'), before); assert.equal(db.rows('guild').length, 1); continue; }
    assert.equal(db.rows('player')[0].turns, 0);
    const [, made] = db.rows('guild'), [leader] = db.rows('guildMember');
    assert.deepEqual([made.level, made.xp, made.recruitmentMode, made.minLevelRequirement, made.taxRate, made.treasuryTurns, made.leaderId],
      [1, 0n, 'request_to_join', 0, 5, 0, 'me']);
    assert.deepEqual([leader.guildId, leader.role], [made.id, 'leader']);
    assert.deepEqual(db.rows('guildLog').map(l => l.message), ['me created the guild']);
  }

  for (const [seated, found, level, mode, minimum, count] of
    product(bits, bits, [9, 10, 11], [0, 1, 2], [0, 10, 11], [9, 10])) {
    db.reset();
    player('me', level);
    guild('g', {recruitmentMode:modes[mode], minLevelRequirement:minimum});
    crowd('g', count);
    seat('me', 'other', seated && 'member');
    const code = await outcome(() => members.joinGuild('me', found ? 'g' : 'missing'));
    record('JOIN', [seated, found, level, mode, minimum, count, 10], code);
    assert.equal(db.rows('guild')[0].xp, code ? 0n : 50n);
    assert.equal(db.rows('guildMember').filter(m => m.guildId === 'g').length, code ? count : count + 1);
  }
  for (const [seated, level, found, mode, count, minimum, state] of
    product(bits, [9, 10, 11], bits, [0, 1, 2], [9, 10], [0, 10, 11], [null, 'pending', 'accepted', 'rejected'])) {
    db.reset();
    player('me', level);
    guild('g', {recruitmentMode:modes[mode], minLevelRequirement:minimum});
    crowd('g', count);
    seat('me', 'other', seated && 'member');
    const createdAt = new Date(5);
    if (state) db.guildJoinRequest.create({data:{guildId:'g', playerId:'me', status:state, createdAt}});
    const code = await outcome(() => members.requestJoinGuild('me', found ? 'g' : 'missing'));
    record('ASK', [seated, level, found, mode, count, 10, minimum, state === 'pending'], code);
    // A repeated request reopens the old row and keeps its first date.
    const [row] = db.rows('guildJoinRequest');
    assert.equal(row?.status ?? null, code ? state : 'pending');
    if (state) assert.deepEqual(row.createdAt, createdAt);
  }
  for (const [role, state, accept, count, seated] of
    product([0, 1, 2, 3], ['pending', 'accepted', 'rejected', 'elsewhere'], bits, [8, 9], bits)) {
    db.reset();
    player('me');
    player('you');
    guild('g');
    crowd('g', count);
    seat('me', role ? 'g' : 'other', roles[role]);
    if (role === 0) seat('extra', 'g', 'member');
    seat('you', 'other', seated && 'member');
    db.guildJoinRequest.create({data:{id:'r', guildId:state === 'elsewhere' ? 'other' : 'g', playerId:'you',
      status:state === 'elsewhere' ? 'pending' : state}});
    const code = await outcome(() => members.respondToJoinRequest('me', 'r', !!accept));
    record('ANSWER', [role, state === 'pending', accept, count + 1, 10, seated], code);
    const {status} = db.rows('guildJoinRequest')[0];
    if (code === 18) assert.equal(status, 'rejected');
    else if (code === 0) assert.equal(status, accept ? 'accepted' : 'rejected');
    else assert.equal(status, state === 'elsewhere' ? 'pending' : state);
  }

  // The requester, or nobody, and a target in the same or another guild.
  function pair(role, together, target, recorded = false) {
    db.reset();
    player('me');
    player('you');
    guild('g', {leaderId:recorded ? 'me' : 'someone'});
    guild('h');
    seat('me', 'g', roles[role]);
    seat('you', together ? 'g' : 'h', roles[target]);
  }
  const role = id => roles.indexOf(db.rows('guildMember').find(m => m.playerId === id)?.role ?? null);
  for (const [r, recorded] of product([0, 1, 2, 3], bits)) {
    pair(r, 1, 1, recorded);
    record('LEAVE', [r, recorded], await outcome(() => members.leaveGuild('me')));
  }
  for (const [oneself, r, together, target] of product(bits, [0, 1, 2, 3], bits, [0, 1, 2, 3])) {
    if (oneself && (!together || target !== r)) continue;
    pair(r, together, target);
    const code = await outcome(() => members.kickMember('me', oneself ? 'me' : 'you'));
    // Without a seat the target is nowhere, so it cannot be together.
    record('REMOVE', [oneself, r, oneself || (together && target > 0), target], code);
    if (!oneself) assert.equal(role('you'), code ? target : 0);
  }
  for (const [verb, act, next] of [['PROMOTE', members.promoteMember, 2], ['DEMOTE', members.demoteMember, 1]]) {
    for (const [r, together, target] of product([0, 1, 2, 3], bits, [0, 1, 2, 3])) {
      pair(r, together, target);
      const code = await outcome(() => act('me', 'you'));
      record(verb, [r, together && target > 0, target], code);
      assert.equal(role('you'), code ? target : next);
    }
  }
  for (const [r, together, target] of product([0, 1, 2, 3], bits, [0, 1, 2, 3])) {
    pair(r, together, target);
    const code = await outcome(() => members.transferLeadership('me', 'you'));
    record('HAND', [r, together && target > 0], code);
    assert.deepEqual([role('me'), role('you')], code ? [r, target] : [2, 3]);
    assert.equal(db.rows('guild')[0].leaderId, code ? 'someone' : 'you');
  }
  // Naming oneself leaves the guild without a leader's role.
  pair(3, 1, 1, true);
  record('HAND', [3, 1], await outcome(() => members.transferLeadership('me', 'me')));
  assert.deepEqual([role('me'), db.rows('guild')[0].leaderId], [2, 'me']);

  for (const [r, own, rate, text] of product([0, 1, 2, 3], bits, [0, 20, 21], [0, 200, 201])) {
    pair(r, 1, 1);
    const code = await outcome(() => guilds.updateSettings('me', own ? 'g' : 'h',
      {recruitmentMode:'open', minLevelRequirement:7, taxRate:rate, description:'d'.repeat(text) || null}));
    record('SETTLE', [r, own, rate, text], code);
    assert.equal(db.rows('guild')[0].taxRate, code ? 5 : rate);
    if (!code) {
      assert.equal(db.rows('guildLog')[0].message,
        `Settings updated: recruitment → open, min level → 7, tax rate → ${rate}%, description updated`);
    }
  }
  for (const [r, own] of product([0, 1, 2, 3], bits)) {
    pair(r, 1, 1);
    const code = await outcome(() => members.disbandGuild('me', own ? 'g' : 'h'));
    record('CLOSE', [r, own], code);
    assert.deepEqual(db.rows('guild').map(g => g.id), code ? ['g', 'h'] : ['h']);
    assert.equal(db.rows('guildMember').length, code ? 1 + (r > 0) : 0);
  }
  assert.deepEqual([...codes].sort((a, b) => a - b), Array.from({length:28}, (_, i) => i));
  assert.equal(constants.GUILD_CONSTANTS.CREATION_TURN_COST, 50000);
  f.close();
  return {inputs, outputs, coverage};
}

// Compare the unmodified bytes, including the final line end.
export function compare(inputs, expected, actual) {
  if (expected.equals(actual)) return;
  const [want, got] = [expected, actual].map(bytes => bytes.toString().split('\n'));
  const line = want.findIndex((text, i) => text !== got[i]);
  throw Error('Probe mismatch at line ' + (line + 1) + ' [' + inputs[line] + '], expected ' + want[line] +
    ', received ' + got[line]);
}

function controls(inputs, outputs, expected) {
  compare(inputs, expected, encode(outputs));
  const labels = [];
  function reject(name, bytes) {
    assert.throws(() => compare(inputs, expected, bytes), /Probe mismatch at line/, name);
    labels.push(name);
  }
  const at = line => inputs.indexOf(line);
  function change(name, line, answer) {
    const index = at(line);
    assert.ok(index >= 0 && outputs[index] !== answer, name);
    reject(name, encode(outputs.with(index, answer)));
  }
  change('freeGuild', 'FOUND\t3\t2\t0\t20\t0\t0\t49999', 'OK\t0');
  change('tagBeforeName', 'FOUND\t2\t1\t0\t20\t0\t0\t50000', 'OK\t2');
  change('youngFounder', 'FOUND\t3\t2\t0\t19\t0\t0\t50000', 'OK\t0');
  change('levelBeforeGuild', 'JOIN\t0\t0\t9\t0\t0\t9\t10', 'OK\t4');
  change('guildBeforeLevel', 'ASK\t0\t9\t0\t0\t9\t10\t0\t0', 'OK\t8');
  change('fullGuild', 'JOIN\t0\t1\t10\t0\t0\t10\t10', 'OK\t0');
  change('secondGuild', 'ANSWER\t3\t1\t1\t9\t10\t1', 'OK\t0');
  change('officerRemovesOfficer', 'REMOVE\t0\t2\t1\t2', 'OK\t0');
  change('memberPromotes', 'PROMOTE\t1\t1\t1', 'OK\t0');
  change('leaderLeaves', 'LEAVE\t3\t1', 'OK\t0');
  change('higherTax', 'SETTLE\t3\t1\t21\t0', 'OK\t0');
  change('officerDisbands', 'CLOSE\t2\t1', 'OK\t0');
  reject('missingLine', encode(outputs.slice(0, -1)));
  reject('extraLine', encode([...outputs, 'OK\t0']));
  return labels;
}

async function replay() {
  const {values, positionals} = parseArgs({allowPositionals:true, options:{
    game:{type:'string'}, 'reference-only':{type:'boolean'},
  }});
  if (positionals.length !== (values['reference-only'] ? 0 : 1)) {
    throw Error('Usage: node realm/checks/guild_replay.mjs PROBE|--reference-only [--game PATH]');
  }
  const {inputs, outputs, coverage} = await corpus(values.game);
  const requests = encode(inputs), expected = encode(outputs);
  const negativeControls = controls(inputs, outputs, expected);
  const hashes = {source_sha256, input_sha256:hash(requests), output_sha256:hash(expected)};
  // Freeze both streams before invoking the independent probe.
  assert.equal(hashes.input_sha256, '20cd67b1b661065f37b144c9136152d6875488d00bc5da258db8a1099744ffa3');
  assert.equal(hashes.output_sha256, '5fb8c31b1de845276cd3414d71992abb5541506319ca57ae5d19464963a491a7');
  if (positionals.length) {
    const result = spawnSync(positionals[0], [], {env:{}, input:requests, timeout:90000, maxBuffer:1 << 24});
    if (result.error) throw result.error;
    assert.equal(result.status, 0, 'Probe failed: ' + (result.signal ?? result.status));
    assert.equal(result.stderr.length, 0, 'Unexpected probe diagnostics');
    compare(inputs, expected, result.stdout);
  }
  console.log(JSON.stringify({revision, compared:!!positionals.length, rows:inputs.length, coverage,
    negativeControls, ...hashes,
    observed:'Pinned guild and membership services, one call per case, with the tables checked after it.',
    supplied:'In-memory tables with the original defaults, the clock, the turn bank and the caches.'}));
}

if (import.meta.main) await replay();
