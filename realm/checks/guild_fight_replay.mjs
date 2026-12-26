// Node 24. Fights with the damage and defence that a guild adds: in a hunt, on
// a journey, and while exploring, where only the damage counts.
// [--game PATH] [--reference-only | path/to/tactics/probe]
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {parseArgs} from 'node:util';
import {revision} from '../../inventory/pinned.mjs';
import {reference} from './tactics-reference.mjs';

const {values, positionals} = parseArgs({allowPositionals:true, options:{
  game:{type:'string'}, 'reference-only':{type:'boolean'},
}});
const compared = !values['reference-only'];
assert.ok(positionals.length <= Number(compared));
const probe = positionals[0] ?? 'bazel-bin/realm/tactics/probe/probe';
const {hunt14, ambush, boosted, beset, kit, mobs, actions} = await reference(values.game);

// What a member can have: a step of an upgrade scaled by one to ten active
// members, a project for the defences, and a specialization on top.
const steps = [0, 0.05, 0.1, 0.15], extra = [0, 0.05, 0.1, 0.15];
const shares = steps.flatMap(step => [1, 2, 3, 7, 9, 10].flatMap(active =>
  extra.map(more => step * Math.min(active * 0.1, 1) + more)));
const pick = (list, i) => list[i % list.length];

const slots = (...ids) => ids.map(id => Array.isArray(id) ? id : [id, 0, 0, 0, 50, '-']);
const below = (pool, percent, yes, no) => [no, 1, pool, percent, yes, '-'];
// Flat changes, changes in percent, armour that is ignored, leeching, spells,
// damage over time and potions all meet the bonus at a different step.
const mixed = [slots(0), slots(12, 23, 34, 0), slots(26, 26, 26, 0, 4), slots(16, 27, 10, 11, 0),
  slots(45, 39, 48, 49, 47, 36, 42), slots(35, 38, 29, 33, 34, 43), slots(below(0, 65, 6, 10), 11, 0),
  slots(13, 24, 15, 30, 44), slots(19, 32, 21, 41, 5)];
const full = Array(14).fill(2), none = Array(14).fill(0);
const kits = [await kit([]), await kit([1, 2, 3, 4]), await kit([41]), await kit([42]), await kit([43]),
  await kit([33, 14, 28, 34, 8, 16, 17, 18, 5, 26]), await kit([30, 24, 28, 36, 3, 7, 15, 23, 5, 19])];
const profiles = [[104, 0, 0, 0, 0, 0], [5, 99, 0, 0, 0, 0], [5, 0, 99, 0, 0, 0], [5, 0, 0, 99, 0, 0], [17, 21, 12, 14, 19, 20]];
const requests = [], answers = [];
const counts = {hunts:0, journeys:0, explorations:0, damage:0, defence:0, outcome:0, unchanged:0};
const executed = new Set();

const plain = r => JSON.stringify([r.words, r.next.stamina, r.next.mana]);
async function run(kind, args) {
  const seed = Math.imul(requests.length + 1, 0x9e3779b1) >>> 0;
  const test = {seed, ...args, explored:kind === 2};
  const play = kind ? beset : boosted;
  const fight = await play(test);
  requests.push(fight.request);
  answers.push(fight.reply ?? ['OK14', ...fight.words].join('\t'));
  counts[['hunts', 'journeys', 'explorations'][kind]]++;
  for (const r of fight.rounds) if (r.executed) executed.add(r.action);
  // The same fight without a guild, and with only one of the two parts.
  const {guild, explored, ...alone} = test;
  const bare = await (kind ? ambush : hunt14)(alone);
  const same = plain(fight) === plain(bare);
  if (!guild.combatDamage && (explored || !guild.defenseBoost)) assert.ok(same, fight.request);
  counts.unchanged += same;
  counts.outcome += fight.outcome !== bare.outcome;
  const damage = await play({...test, guild:{combatDamage:guild.combatDamage, defenseBoost:0}});
  const defence = await play({...test, guild:{combatDamage:0, defenseBoost:guild.defenseBoost}});
  counts.damage += plain(damage) !== plain(bare);
  counts.defence += plain(defence) !== plain(bare);
  if (explored) assert.equal(plain(defence), plain(bare));
}

let n = 0;
for (const [mob] of mobs.entries()) {
  for (const [j, rotation] of mixed.entries()) {
    const i = n++;
    const guild = {combatDamage:pick(shares, i * 7 + 1), defenseBoost:pick(shares, i * 11 + 3)};
    const args = {mob, rotation, guild, gear:pick(kits, mob + j), profile:pick(profiles, mob + 3 * j),
      levels:[85, 93, 97], prefix:(mob + 3 * j) % 11, stock:i % 2 ? full : none};
    const kind = i % 3;
    if (kind) Object.assign(args, {elite:i % 2, stamina:pick([20.25, 71.5, 60], i), mana:pick([0, 33.7, 50.125], i)});
    await run(kind, args);
  }
}
// One strike for every share, so that each rounding of a small number shows.
for (const share of shares) for (const kind of [0, 1, 2]) for (const mob of [0, 37, 106]) {
  await run(kind, {mob, rotation:slots(0), guild:{combatDamage:share, defenseBoost:share}, gear:kits[1],
    profile:[5, 0, 0, 0, 0, 0], levels:[10, 1, 1], prefix:0, stock:none});
}
// Heavy and enchanted armour against strong blows and spells.
for (const [i, share] of shares.entries()) for (const [j, gear] of kits.slice(5).entries()) for (const mob of [106, 60 + i % 40]) {
  await run((i + j) % 3, {mob, rotation:slots(3, 0, 23), guild:{combatDamage:0, defenseBoost:share}, gear,
    profile:profiles[0], levels:[85, 93, 97], prefix:i % 11, stock:none});
}
// Every action with every kind of weapon.
for (const [id] of actions.entries()) for (const [j, gear] of kits.slice(0, 5).entries()) {
  await run((id + j) % 3, {mob:pick([37, 106, 60], id), rotation:slots(id, 0, 23), gear, profile:pick(profiles, id + j),
    guild:{combatDamage:pick(shares, 5 * id + j), defenseBoost:pick(shares, 3 * id + j)}, levels:[100, 100, 100],
    prefix:id % 11, stock:full, hp:100});
}
// A cleansing potion needs the aura of this opponent first.
for (const kind of [0, 1, 2]) await run(kind, {mob:106, rotation:slots(30, 9, 9), guild:{combatDamage:0.15, defenseBoost:0.15},
  gear:kits[0], profile:profiles[0], levels:[100, 100, 100], prefix:0, stock:full, stamina:60, mana:50});
assert.equal(executed.size, actions.length);
for (const [key, count] of Object.entries(counts)) assert.ok(count > 0, 'Missing ' + key);

function compare(output) {
  const lines = output.split('\n');
  assert.equal(lines.pop(), '', 'missing final LF');
  assert.equal(lines.length, answers.length, 'row count');
  for (const [i, line] of lines.entries()) {
    if (line === answers[i]) continue;
    const actual = line.split('\t'), wanted = answers[i].split('\t');
    const j = wanted.findIndex((x, k) => x !== actual[k]);
    throw Error('row ' + (i + 1) + ' field ' + j + ' expected ' + wanted[j] + ' got ' + actual[j] + ' input [' + requests[i] + ']');
  }
}
const input = requests.join('\n') + '\n', expected = answers.join('\n') + '\n';
const execute = text => execFileSync(probe, [], {input:text, encoding:'utf8', timeout:120000, env:{}, maxBuffer:64 * 1024 ** 2});
if (compared) {
  compare(execute(input));
  // Without the two shares the probe must not give the same fights.
  const silent = requests.map(row => {
    const [mode, , , ...rest] = row.split('\t');
    return [mode === 'G14' ? 'P14' : 'A14', ...rest].join('\t');
  });
  assert.throws(() => compare(execute(silent.join('\n') + '\n')), /expected/);
  assert.match(execute('G14\t0\n'), /^ERR\tmissing pool bits\n$/);
}
assert.throws(() => compare(expected.slice(expected.indexOf('\n') + 1)), /row count/);
assert.throws(() => compare(expected.replace(/^OK14\t\d+/, 'OK14\t99')), /row 1 field 1 expected/);
const hash = s => createHash('sha256').update(s).digest('hex');
console.log(JSON.stringify({revision, compared, rows:requests.length, foes:mobs.length, shares:new Set(shares).size,
  executed:executed.size, counts, input_sha256:hash(input), output_sha256:hash(expected)}));
