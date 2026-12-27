// Node 24. node realm/checks/pi_words.mjs [--write]
// Blowfish starts from the hexadecimal digits of pi behind the point, 18 + 4 * 256 words of 32 bits.
// Compute them with Machin's formula and compare them with the table in realm/bcrypt/src/pi.rt.
import assert from 'node:assert/strict';
import {readFileSync, writeFileSync} from 'node:fs';

const words = 18 + 4 * 256, spare = 64n, scale = 1n << (BigInt(words) * 32n + spare);
const arctan_of_one_over = n => {
  let term = scale / n, sum = 0n;
  for (let k = 1n; term > 0n; k += 2n, term /= n * n) sum += (k % 4n === 1n ? 1n : -1n) * (term / k);
  return sum;
};
const pi = 4n * (4n * arctan_of_one_over(5n) - arctan_of_one_over(239n));
const digits = ((pi - 3n * scale) >> spare).toString(16).padStart(words * 8, '0');
const list = digits.match(/.{8}/g);
assert.equal(list.length, words);
// Published in the Blowfish paper.
assert.deepEqual(list.slice(0, 4), ['243f6a88', '85a308d3', '13198a2e', '03707344']);

const lines = [];
for (let i = 0; i < words; i += 8) lines.push('    ' + list.slice(i, i + 8).map(word => `0x${word}`).join(', ') + ',');
const text = `//! The first ${words} words of pi behind the point, written by \`realm/checks/pi_words.mjs\`.

pub const PI: [u32; ${words}] = [
${lines.join('\n')}
];
`;
const file = new URL('../bcrypt/src/pi.rt', import.meta.url);
if (process.argv[2] === '--write') writeFileSync(file, text);
assert.equal(readFileSync(file, 'utf8'), text);
console.log(JSON.stringify({words, last: list.at(-1)}));
