import assert from 'node:assert/strict';
import test from 'node:test';
import {recordings} from './live_compare.mjs';

test('socket replay keeps the events beside an outside delivery', () => {
  const {all, deliveries} = recordings();
  const messages = (suite, step) => all.find(s => s.suite === suite).steps.find(s => s.name === step).messages;
  assert.deepEqual(messages('discord-link', 'ticket'), {});
  const challenge = messages('push-arena', 'challenge');
  assert.deepEqual(Object.keys(challenge).sort(), ['a', 'b', 'c', 'd']);
  assert.deepEqual(challenge.b.map(([event]) => event), ['achievement_unlocked', 'chat:message']);
  let count = 0;
  for (const {steps} of all) for (const step of steps) {
    for (const [peer, events] of Object.entries(step.messages)) {
      assert(!peer.startsWith('outside:'));
      count += events.length;
    }
  }
  assert.equal(deliveries, count);
});
