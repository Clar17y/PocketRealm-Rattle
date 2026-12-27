// Node 24. node realm/checks/jwt_replay.mjs PROBE [COUNT]
// Compare the tokens with node:crypto, which is what the original's package `jsonwebtoken` signs with, and check that
// a token is accepted only if this key signed exactly this text and its time isn't over.
import assert from 'node:assert/strict';
import {spawnSync} from 'node:child_process';
import {createHmac, randomBytes, randomInt} from 'node:crypto';

const [probe, count = '20000'] = process.argv.slice(2);
const hex = text => Buffer.from(text).toString('hex');
const sign = (payload, key, header = '{"alg":"HS256","typ":"JWT"}') => {
  const start = `${Buffer.from(header).toString('base64url')}.${Buffer.from(payload).toString('base64url')}`;
  return `${start}.${createHmac('sha256', key).update(start).digest('base64url')}`;
};
const pick = list => list[randomInt(list.length)];
const letters = ['a', 'Z', '9', '_', '"', '\\', '\n', '\u0001', '/', 'é', '€', '😀', ' '];
const word = most => Array.from({length: randomInt(most + 1)}, () => pick(letters)).join('');
const uuid = bytes => {
  const b = Buffer.from(bytes);
  b[6] = b[6] & 15 | 64; b[8] = b[8] & 63 | 128;
  return b.toString('hex').replace(/^(.{8})(.{4})(.{4})(.{4})/, '$1-$2-$3-$4-');
};

const cases = [];
for (let i = 0; i < Number(count); i++) {
  const key = randomBytes(32 + randomInt(70)), now = randomInt(2 ** 40), lifetime = pick([900, 2592000, 1, randomInt(10 ** 6)]);
  const claims = {accountId: uuid(randomBytes(16)), playerId: word(40), username: word(32),
    seasonId: pick([null, uuid(randomBytes(16))]), role: pick(['player', 'admin', word(9)])};
  const name = pick([undefined, uuid(randomBytes(16))]);
  const payload = JSON.stringify({...claims, iat: now, exp: now + lifetime, jti: name});
  const token = sign(payload, key), back = JSON.stringify({...claims, jti: name ?? null});
  cases.push(['ISSUE', key.toString('hex'), hex(JSON.stringify({...claims, jti: name})), now, lifetime, token]);
  const ask = (text, at, answer, by = key) => cases.push(['CHECK', by.toString('hex'), hex(text), at, answer]);
  if (i === 0) {
    ask(sign(payload, key, '{"typ":"JWT","alg":"HS256"}'), now, 'null');
    ask(sign(payload.replace('"exp":', '"exp":0,"exp":'), key), now, back);
    ask(sign(payload.replace(/"exp":\d+/, '"exp":1.5'), key), 1, back);
    ask(sign(payload.replace(/"exp":\d+/, '"exp":1e100'), key), now, back);
    const long = sign(payload + ' '.repeat(76000), key);
    ask(long, now, back);
    ask('!' + long.slice(1), now, 'null');
  }
  ask(token, now + lifetime - 1, back);
  ask(token, now + lifetime, 'null');
  ask(token, now, 'null', randomBytes(32));
  // Another text, though a lenient reader might take some of these for the same token.
  const at = randomInt(token.length), other = pick([...'ABab01-_.=+/ ']);
  ask(token.slice(0, at) + other + token.slice(at + 1), now, other === token[at] ? back : 'null');
  ask(token.slice(0, at), now, 'null');
  ask(token.slice(0, at) + other + token.slice(at), now, 'null');
  // Signed with the right key, but not with these claims.
  ask(sign(pick(['', '{}', '[]', '{"exp":1e99}', payload.slice(1), payload.replace('"role"', '"rule"'), payload.replace(/"exp":\d+/, '"exp":"1"')]), key), now, 'null');
  const bytes = randomBytes(16);
  cases.push(['UUID', bytes.toString('hex'), uuid(bytes)]);
}
const run = spawnSync(probe, {input: cases.map(it => it.slice(0, -1).join('\t')).join('\n') + '\n', maxBuffer: 2 ** 30});
assert.equal(run.status, 0, String(run.stderr));
const got = run.stdout.toString().trimEnd().split('\n');
assert.equal(got.length, cases.length);
const wrong = cases.filter((it, i) => it.at(-1) !== got[i]);
for (const it of wrong.slice(0, 5)) console.error(it[0], 'differs at case', cases.indexOf(it) + 1);
const kinds = Object.groupBy(cases, it => it[0] === 'CHECK' ? it.at(-1) === 'null' ? 'refused' : 'accepted' : it[0].toLowerCase());
console.log(JSON.stringify({node: process.version, cases: cases.length, ...Object.fromEntries(Object.entries(kinds).map(([k, v]) => [k, v.length])), different: wrong.length}));
if (wrong.length) process.exit(1);
