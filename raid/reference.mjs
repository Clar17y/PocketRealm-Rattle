// Reference only. All callbacks are deterministic, including repeated rounds.
import { closeSync, openSync, writeSync } from 'node:fs';
import { calculateFinalDamage } from '../ordered/raid/game.mjs';
import { game } from './game.mjs';

Math.random = () => { throw Error('Unrecorded random draw'); };

class Grid {
  constructor(name) {
    this.inputs = openSync('ordered/raid/' + name + '.in', 'w');
    this.answers = openSync('ordered/raid/' + name + '.expected', 'w');
    this.count = 0;
    this.rows = '';
    this.results = '';
  }
  add(input, result) {
    this.count++;
    this.rows += this.count + '\t' + input.join('\t') + '\n';
    this.results += this.count + '\t' + result.join('\t') + '\n';
    if (this.rows.length > 262144) this.flush();
  }
  flush() {
    if (writeSync(this.inputs, this.rows) !== this.rows.length ||
        writeSync(this.answers, this.results) !== this.results.length) throw Error('Short write');
    this.rows = this.results = '';
  }
  close() {
    this.flush();
    closeSync(this.inputs);
    closeSync(this.answers);
  }
}

const damage = new Grid('damage');
const rational = [];
for (const crit of [0, 1]) {
  let differences = 0, first = null;
  for (let raw = 1; raw <= 1024; raw++) {
    for (let defence = 0; defence <= 1024; defence++) {
      const result = calculateFinalDamage(raw, defence, Boolean(crit)).damage;
      const exact = Math.max(1, Math.floor(Math.floor(raw * (crit ? 1.5 : 1)) * 100 / (defence + 100)));
      if (result !== exact) {
        differences++;
        first ??= { raw, defence, result, exact };
      }
      damage.add([raw, defence, crit], [result]);
    }
  }
  rational.push({ crit, differences, first });
}
damage.close();

// xorshift32 defines a reproducible tape. Frequencies are design choices.
const seed = 20261222;
let state = seed;
function draw(n) {
  state ^= state << 13;
  state ^= state >>> 17;
  state ^= state << 5;
  return (state >>> 0) % n;
}

const rounds = new Grid('round');
const traces = {};
function record(row) {
  const output = game(row, true);
  traces[output[2]] = (traces[output[2]] ?? 0) + 1;
  rounds.add(row, output);
}

// Exhaust both sides of the hit and exhaustion thresholds, including exact
// kills, taunt expiry, magic ticks, and the binary64 floor discontinuity.
for (const hp of [1, 2, 10, 11, 4096])
for (const mobHp of [1, 2, 10, 11, 4096])
for (const stamina of [0, 19, 20, 21, 100])
for (const armour of [0, 400, 1024])
for (const playerRoll of [0, 499, 500, 999])
for (const mobRoll of [0, 499, 500, 999])
for (const crit of [0, 1])
for (const taunt of [0, 1, 2])
for (const dot of [0, 1, 1024]) {
  record([hp, mobHp, stamina, 50, armour, armour, 499, taunt, 65535,
    dot, dot, playerRoll, 10, crit, mobRoll, 10]);
}
const boundary = rounds.count;
const rolls = () => [draw(1000), draw(1024) + 1, draw(2), draw(1000), draw(1024) + 1];
const effect = () => draw(3) === 0 ? draw(1024) + 1 : 0;
while (rounds.count < 1_000_000) {
  record([draw(4096)+1, draw(4096)+1, draw(101), draw(51), draw(1025), draw(1025),
    draw(1_000_001), draw(4), draw(65535)+1, effect(), effect(), ...rolls()]);
}
rounds.close();

// The next row inherits the prior surviving game state. One-round effects
// expire. Each encounter ends on death, clearance or the fixed horizon.
const series = new Grid('series');
const episodes = 4096, horizon = 32;
const stops = { clear: 0, wipe: 0, both: 0, horizon: 0 };
for (let episode = 0; episode < episodes; episode++) {
  let hp = 1 + draw(4096), mobHp = 1 + draw(4096), stamina = draw(101), mana = draw(51);
  let threat = draw(1001), taunt = draw(4);
  const defence = draw(1025), armour = draw(1025);
  for (let turn = 1; turn <= horizon; turn++) {
    const row = [hp, mobHp, stamina, mana, defence, armour, threat, taunt, turn, 0, 0, ...rolls()];
    const answer = game(row, true);
    series.add(row, answer);
    [hp, mobHp, stamina, mana, threat, taunt] = answer.slice(8, 14);
    if (!hp || !mobHp || turn === horizon) {
      stops[!hp && !mobHp ? 'both' : !hp ? 'wipe' : !mobHp ? 'clear' : 'horizon']++;
      break;
    }
  }
}
series.close();
console.log(JSON.stringify({ seed, damage: damage.count, rational, rounds: rounds.count, boundary, traces,
  episodes, horizon, transitions: series.count, stops }, null, 2));
