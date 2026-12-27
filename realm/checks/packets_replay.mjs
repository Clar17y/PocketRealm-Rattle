import assert from 'node:assert/strict';
import {compare, recordings} from './live_compare.mjs';

const recorded = recordings();

function wire([name, ...args]) {
  if (name === 'disconnect') {
    assert.deepEqual(args, ['io server disconnect']);
    return '41';
  }
  if (name === 'connect_error') return '44' + JSON.stringify({message: args[0]});
  return '42' + JSON.stringify([name, ...args]);
}

const rows = [['40', '40{}']];
let count = 0;
for (const {steps} of recorded.all) for (const {messages, requests} of steps) {
  for (const events of Object.values(messages)) {
    const packets = events.map(wire);
    count += packets.length;
    for (const packet of packets) rows.push([packet, packet]);
    if (packets.length > 1) rows.push([packets.join('\x1e'), packets.join('\x1e')]);
  }
  for (const req of requests) if (req.event) {
    const packet = wire([req.event, ...req.args]);
    rows.push([packet, packet]);
  }
}
assert.equal(count, recorded.deliveries);
for (const bad of ['', '2\x1e', '2probe3', '40{', '42[]', '42[0]', '43[]', '42/a,[]', '42["a"]\x1e!']) rows.push([bad, 'ERR']);
console.log(count, 'deliveries');
compare(rows);
