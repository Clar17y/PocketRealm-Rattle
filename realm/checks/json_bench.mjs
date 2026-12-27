// Node 24. node realm/checks/json_bench.mjs PROBE RECORDINGS [RUNS]
// RECORDINGS holds what the original answered. Every one of these answers has to be read and written back byte for byte.
// Then time the largest answers of three routes with the probe's own clock, in nanoseconds: the middle and the slowest
// of RUNS readings, and of as many writings. This measures the crate alone, no server and not the original.
import assert from 'node:assert/strict';
import {spawnSync} from 'node:child_process';
import {readFileSync, readdirSync} from 'node:fs';
import {availableParallelism, loadavg} from 'node:os';
import {join} from 'node:path';
import {gunzipSync} from 'node:zlib';

const [probe, folder, runs = '200'] = process.argv.slice(2);
const answers = new Set(), largest = new Map();
const visit = value => {
  if (!value || typeof value !== 'object') return;
  if (!value.requests || !value.responses) return Object.values(value).forEach(visit);
  value.requests.forEach(({method, url}, i) => {
    const json = value.responses[i]?.json;
    if (json === undefined) return;
    const text = JSON.stringify(json), route = `${method} ${url?.split('?')[0]}`;
    answers.add(text);
    if (text.length > (largest.get(route) ?? '').length) largest.set(route, text);
  });
};
for (const file of readdirSync(folder).filter(name => name.endsWith('.json.gz'))) {
  visit(JSON.parse(gunzipSync(readFileSync(join(folder, file)))));
}

const hex = text => Buffer.from(text).toString('hex');
const ask = lines => {
  const run = spawnSync(probe, {input: lines.join('\n') + '\n', maxBuffer: 2 ** 30});
  assert.equal(run.status, 0, String(run.stderr));
  const got = String(run.stdout).trimEnd().split('\n');
  assert.equal(got.length, lines.length);
  return got;
};

const texts = [...answers].map(hex);
const different = ask(texts.map(text => `READ\t${text}`)).filter((line, i) => line !== `OK\t${texts[i]}`).length;
console.log(JSON.stringify({answers: texts.length, bytes: texts.reduce((sum, text) => sum + text.length / 2, 0), different}));
const top = [...largest].sort(([, a], [, b]) => b.length - a.length).slice(0, 3);
ask(top.map(([, text]) => `TIME\t${runs}\t${hex(text)}`)).forEach((line, i) => {
  const [read, slowestRead, write, slowestWrite] = Buffer.from(line.slice(3), 'hex').toString().split(' ').map(Number);
  const [route, text] = top[i];
  console.log(JSON.stringify({route, bytes: Buffer.byteLength(text), read, slowestRead, write, slowestWrite}));
});
console.log(JSON.stringify({runs: +runs, load: loadavg()[0], processors: availableParallelism()}));
process.exit(different ? 1 : 0);
